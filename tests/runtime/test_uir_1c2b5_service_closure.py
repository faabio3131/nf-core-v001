"""1C-2b-5: neutral five-family HTTP preparation and post-ISSUE replay."""

from dataclasses import asdict, replace
from datetime import timedelta

import pytest
from test_uir_1c2b1_service_preparation_admission import (
    HOST,
    KINDS,
    NOW,
    PREPARE,
    _case,
    _readiness,
)
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY, _approve
from test_uir_1c2b3_atomic_service_preparation import _counts
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world
from test_uir_1c2b4_service_bridge_http import (
    ROUTE,
    _body,
    _client,
    _headers,
    _PendingGateway,
    _validate,
)

from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.compliance.capability_declarations_v1 import CAPABILITY_DECLARATIONS
from kordena_fiscal.gateway import AuthorizationStatus
from kordena_fiscal.runtime.governed_service_nfse import parse_service_review
from kordena_fiscal.runtime.sales_governance import GovernedRegistry


@pytest.mark.parametrize("kind", KINDS)
def test_fifth_consumer_all_five_families_over_http(atomic_world, monkeypatch, kind):
    world = atomic_world
    assert CAPABILITY_DECLARATIONS == ()
    with world["db"]() as uow:
        registry = GovernedRegistry(
            uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY,
        )
        reference = _approve(
            registry, "review", "closure-review", world["review_data"] | {
                "use_case_id": _case(kind),
            }, parse_service_review, expiry=NOW + timedelta(days=1),
        )
        uow.commit()
    payload = _body(world)
    payload["operation"]["operation_kind"] = kind.value
    payload["use_case_id"] = _case(kind)
    payload["review_ref"] = asdict(reference)
    _validate("request", payload)
    before = _counts(world)
    client, gateway = _client(world, monkeypatch, world["readiness"])
    with client:
        result = client.post(ROUTE, json=payload, headers=_headers("five-families"))
        assert result.status_code == 200, result.text
        body = result.json()
        _validate("response", body)
        assert body["status"] == "ready_to_transmit"
        assert body["environment"] == "homologation"
        assert body["transmitted"] is False
        assert body["fiscal_authorization"] == "not_inferred_from_preparation"
        assert body["provenance"]["service_review_version"] == reference.version
        assert gateway.calls == 0
        assert "52998224725" not in result.text
        persisted = _counts(world)
        assert tuple(b - a for a, b in zip(before[1:], persisted[1:], strict=True)) == (
            1, 1, 1, 1, 2,
        )
        replay = client.post(ROUTE, json=payload, headers=_headers("five-families-retry"))
        assert replay.status_code == 200, replay.text
        assert replay.json() == body | {"replay": True}
        assert _counts(world)[1:] == persisted[1:]


def test_replay_after_issue_preserves_status_and_no_transmission(atomic_world, monkeypatch):
    world = atomic_world
    client, gateway = _client(world, monkeypatch, _readiness(PREPARE, FiscalActionCapability.ISSUE))
    payload = _body(world)
    with client:
        first = client.post(ROUTE, json=payload, headers=_headers())
        assert first.status_code == 200, first.text
        doc = first.json()["document_id"]
        issue = client.post("/v1/issuances", json={"document_id": doc}, headers=_headers("issue"))
        assert issue.status_code == 202, issue.text
        assert gateway.calls == 1
        with world["db"]() as uow:
            lifecycle = uow.lifecycle.get(doc)
            assert lifecycle is not None
            status = lifecycle.state.value
        assert status != "ready_to_transmit"
        before = _counts(world)
        replay = client.post(ROUTE, json=payload, headers=_headers())
        assert replay.status_code == 200, replay.text
        _validate("response", replay.json())
        assert replay.json() == first.json() | {"status": status, "replay": True}
        assert replay.json()["transmitted"] is False
        assert replay.json()["fiscal_authorization"] == "not_inferred_from_preparation"
        assert gateway.calls == 1 and _counts(world) == before


@pytest.mark.parametrize("terminal", [AuthorizationStatus.AUTHORIZED, AuthorizationStatus.REJECTED])
def test_replay_after_terminal_simulated_issue_never_transmits(atomic_world, monkeypatch, terminal):
    world = atomic_world
    pending = _PendingGateway.authorize

    def simulated_authorize(gateway, request):
        result = pending(gateway, request)
        if terminal is AuthorizationStatus.AUTHORIZED:
            return replace(result, status=terminal, invoice_reference="synthetic-invoice-669")
        return replace(
            result, status=terminal, rejection_code="SYNTHETIC_REJECTION",
            rejection_message="Synthetic terminal provider response",
        )

    monkeypatch.setattr(_PendingGateway, "authorize", simulated_authorize)
    client, gateway = _client(world, monkeypatch, _readiness(PREPARE, FiscalActionCapability.ISSUE))
    payload = _body(world)
    with client:
        first = client.post(ROUTE, json=payload, headers=_headers())
        assert first.status_code == 200, first.text
        prepared = first.json()
        doc = prepared["document_id"]
        issue = client.post("/v1/issuances", json={"document_id": doc}, headers=_headers("issue"))
        assert issue.status_code == 202, issue.text
        assert issue.json()["status"] == terminal.value
        assert gateway.calls == 1
        with world["db"]() as uow:
            state = uow.lifecycle.get(doc)
            assert state is not None and state.state.value == terminal.value
        before = _counts(world)
        preflight_calls = gateway.preflight_calls
        for key in ("service-http-1", "terminal-replay-new-key"):
            replay = client.post(ROUTE, json=payload, headers=_headers(key))
            assert replay.status_code == 200, replay.text
            _validate("response", replay.json())
            assert replay.json() == prepared | {"status": terminal.value, "replay": True}
            assert replay.json()["transmitted"] is False
            assert replay.json()["fiscal_authorization"] == "not_inferred_from_preparation"
            assert gateway.calls == 1 and gateway.preflight_calls == preflight_calls
            assert _counts(world)[1:] == before[1:]
            if key == "service-http-1":
                assert _counts(world) == before
        with world["db"]() as uow:
            assert uow.lifecycle.get(doc) == state
