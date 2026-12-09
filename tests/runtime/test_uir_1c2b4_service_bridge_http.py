"""Authenticated HTTP service preparation on SQLite and isolated real PostgreSQL."""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from test_uir_1c2b1_service_preparation_admission import (
    EXTENSION,
    HML,
    HOST,
    NOW,
    PREPARE,
    SECRET,
    _authenticator,
    _readiness,
)
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY
from test_uir_1c2b3_atomic_service_preparation import _counts
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.compliance.capability_declarations_v1 import CAPABILITY_DECLARATIONS
from kordena_fiscal.gateway import AuthorizationStatus, GatewayProviderMetadata
from kordena_fiscal.issuance.nfe_nfse import (
    NfseAuthorizationRequest,
    NfseAuthorizationResult,
    NfseGatewayClient,
)
from kordena_fiscal.runtime.capability_handler import build_capability_query_handler
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.provider_issuance_handler import build_provider_issuance_handler
from kordena_fiscal.runtime.service_preparation_handler import build_service_preparation_handler
from kordena_fiscal.security.s2s import FiscalCapability, InMemorySecurityAuditSink, S2SAuthorizer
from kordena_fiscal.web import create_app

ROUTE = "/v1/services/preparations"
SCHEMA = json.loads((Path(__file__).resolve().parents[2]
                     / "contracts/v2/schemas/service-preparation.schema.json").read_text("utf-8"))


class _FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz is not None else NOW.replace(tzinfo=None)


class _PendingGateway:
    def __init__(self):
        self.calls = 0
        self.preflight_calls = 0

    def validate_pre_dispatch(self, request):
        self.preflight_calls += 1

    def authorize(self, request: NfseAuthorizationRequest) -> NfseAuthorizationResult:
        self.calls += 1
        return NfseAuthorizationResult(
            status=AuthorizationStatus.PENDING,
            scope=request.document.scope, document_id=request.document.document_id,
            idempotency_key=request.idempotency_key,
            request_fingerprint=request.request_fingerprint,
            provider=GatewayProviderMetadata("synthetic-only", "1"),
        )


def _body(world):
    operation = world["operation"]
    intent = world["intent"]
    return {
        "contract_version": "nfcore.service-preparation/v1",
        "use_case_id": intent.use_case_id,
        "operation": {
            "operation_reference": {
                "source_type": operation.operation_reference.source_type,
                "source_id": operation.operation_reference.source_id,
            },
            "operation_kind": operation.operation_kind.value,
            "occurred_at": operation.occurred_at.isoformat(),
            "totals": {
                "gross_amount": "147.00", "discount_amount": "0.00",
                "surcharge_amount": "0.00", "net_amount": "147.00",
            },
            "payments": [], "settled_at": None, "change_amount": "0.00",
        },
        "document": {
            "document_kind": "nfse", "competence_date": intent.competence_date.isoformat(),
            "service_ref": asdict(intent.service),
            "recipient": {
                "tax_id": "52998224725", "name": "Synthetic Taker",
                "address": {
                    "street": "Praca da Se", "number": "100", "district": "Se",
                    "municipality_name": "Sao Paulo", "municipality_ibge_code": "3550308",
                    "state_code": "SP", "postal_code": "01001000", "country_code": "BR",
                },
            },
            "description": intent.description, "gross_amount": "147.00",
        },
        "review_ref": asdict(intent.review),
    }


def _headers(key="service-http-1"):
    return {
        "Authorization": "Bearer " + SECRET,
        "X-FM-Workload-Credential-Id": "synthetic-uir-credential",
        "X-FM-Host-Namespace": HOST.namespace.value,
        "X-FM-Tenant-Id": HOST.tenant_id, "X-FM-Unit-Id": HOST.unit_id,
        "X-FM-Environment": HML.value, "X-Correlation-Id": "uir-http",
        "Idempotency-Key": key,
    }


def _lifecycle_packs(world, *, actions=None, extension=True):
    # This is a synthetic explicit declaration, independent from fiscal readiness.
    from dataclasses import replace

    from kordena_fiscal.contract_packs import (
        FM_PRODUCT_CONTRACT_PACKS,
        DeclarativeProductFiscalContractPack,
        ProductContractPackRegistry,
    )

    descriptor = world["packs"].require_for_host(HOST.namespace.value).descriptor
    declared = frozenset({
        PREPARE, FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE,
    }) if actions is None else frozenset(actions)
    pack = DeclarativeProductFiscalContractPack(replace(
        descriptor,
        use_cases=tuple(replace(case, fiscal_actions=declared) for case in descriptor.use_cases),
        bridge_extensions=descriptor.bridge_extensions if extension else frozenset(),
    ))
    return ProductContractPackRegistry((*FM_PRODUCT_CONTRACT_PACKS, pack))


def _client(world, monkeypatch, readiness, *, capabilities=None, configured=True):
    monkeypatch.setattr("kordena_fiscal.runtime.fiscal_runtime.datetime", _FixedClock)
    monkeypatch.setattr("kordena_fiscal.runtime.provider_issuance_handler.datetime", _FixedClock)
    if capabilities is None:
        capabilities = frozenset({EXTENSION, FiscalCapability.ISSUE,
                                  FiscalCapability.CAPABILITIES_READ})
    auth = _authenticator(capabilities)
    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    packs = _lifecycle_packs(world)
    application = FiscalApplicationService(
        world["db"], capability_readiness=readiness, service_registry_key=KEY,
    )
    gateway = _PendingGateway()
    handlers = {
        "queryCapabilities": build_capability_query_handler(
            world["db"], readiness=readiness, clock=lambda: NOW,
        ),
        "issueFiscalDocument": build_provider_issuance_handler(
            application, resolve_prepared=application.load_prepared_document_authorization,
            gateway=NfseGatewayClient(gateway),
        ),
    }
    if configured:
        handlers["prepareServiceSource"] = build_service_preparation_handler(
            world["db"], authenticator=auth, packs=packs, readiness=readiness,
            registry_key=KEY, clock=lambda: NOW, environ={POLICY_ENV: str(world["root"])},
        )
    path = CanonicalFiscalOperationPath(application, handlers=handlers)
    app = create_app(
        security=CanonicalBridgeSecurityBoundary(
            authenticator=auth, authorizer=S2SAuthorizer(
                bindings=path, audit_sink=InMemorySecurityAuditSink(),
                pack_registry=packs,
            ),
        ),
        executor=CanonicalBridgeRequestExecutor(path, pack_registry=packs),
    )
    return TestClient(app, base_url="https://nfcore.test"), gateway


def _validate(kind, body):
    Draft202012Validator({
        "$defs": SCHEMA["$defs"], "$ref": "#/$defs/" + kind,
    }).validate(body)


def test_service_http_preparation_replay_and_no_implicit_issue(atomic_world, monkeypatch):
    world = atomic_world
    client, gateway = _client(world, monkeypatch, world["readiness"])
    payload = _body(world)
    _validate("request", payload)
    before = _counts(world)
    with client:
        first = client.post(ROUTE, json=payload, headers=_headers())
        assert first.status_code == 200, first.text
        result = first.json()
        _validate("response", result)
        assert result["status"] == "ready_to_transmit"
        assert result["transmitted"] is False and result["replay"] is False
        assert result["provenance"]["service_review_version"] == world["intent"].review.version
        assert first.headers["cache-control"] == "no-store"
        assert "52998224725" not in first.text
        persisted = _counts(world)
        assert tuple(b - a for a, b in zip(before[1:], persisted[1:], strict=True)) == (
            1, 1, 1, 1, 2,
        )
        again = client.post(ROUTE, json=payload, headers=_headers())
        assert again.status_code == 200, again.text
        assert again.json() == result | {"replay": True}
        assert _counts(world) == persisted
        another = client.post(ROUTE, json=payload, headers=_headers("other-key"))
        assert another.status_code == 200
        assert another.json() == result | {"replay": True}
        assert _counts(world)[1:] == persisted[1:]
        before_issue = _counts(world)
        issue = client.post("/v1/issuances", json={"document_id": result["document_id"]},
                            headers=_headers("issue"))
        assert issue.status_code == 403, issue.text
        assert issue.json()["code"] == "SERVICE_ISSUE_NOT_DECLARED"
        assert _counts(world) == before_issue
        assert gateway.calls == gateway.preflight_calls == 0


def test_service_http_independent_issue_can_only_dispatch_once(atomic_world, monkeypatch):
    world = atomic_world
    readiness = _readiness(PREPARE, FiscalActionCapability.ISSUE)
    client, gateway = _client(world, monkeypatch, readiness)
    with client:
        response = client.post(ROUTE, json=_body(world), headers=_headers())
        assert response.status_code == 200, response.text
        doc = {"document_id": response.json()["document_id"]}
        assert gateway.calls == 0
        issue = client.post("/v1/issuances", json=doc, headers=_headers("issue"))
        assert issue.status_code == 202, issue.text
        assert issue.json()["recovery_required"] is True
        assert gateway.calls == 1
        retry = client.post("/v1/issuances", json=doc, headers=_headers("issue-retry"))
        assert retry.status_code == 202, retry.text
        assert gateway.calls == 1


@pytest.mark.parametrize("mode", ["empty", "no_handler", "no_grant", "foreign_unit", "production"])
def test_service_http_default_denies_without_writes(atomic_world, monkeypatch, mode):
    world = atomic_world
    assert CAPABILITY_DECLARATIONS == ()
    client, gateway = _client(
        world, monkeypatch, _readiness(empty=True) if mode == "empty" else world["readiness"],
        configured=mode != "no_handler",
        capabilities=frozenset({FiscalCapability.ISSUE}) if mode == "no_grant" else None,
    )
    headers = _headers()
    if mode == "foreign_unit":
        headers["X-FM-Unit-Id"] = "foreign"
    if mode == "production":
        headers["X-FM-Environment"] = "production"
    before = _counts(world)
    with client:
        response = client.post(ROUTE, json=_body(world), headers=headers)
    assert response.status_code == (503 if mode == "no_handler" else 403), response.text
    assert _counts(world) == before and gateway.calls == 0


@pytest.mark.parametrize("mode", ["extra", "ibge", "duplicate", "pin", "conflict", "nan"])
def test_service_http_rejects_invalid_or_conflicting_facts(atomic_world, monkeypatch, mode):
    world = atomic_world
    client, gateway = _client(world, monkeypatch, world["readiness"])
    payload = _body(world)
    with client:
        if mode == "conflict":
            first = client.post(ROUTE, json=payload, headers=_headers())
            assert first.status_code == 200, first.text
            payload["document"]["recipient"]["name"] = "Different synthetic taker"
        elif mode == "pin":
            payload["review_ref"]["pin"] = "f" * 64
        elif mode == "extra":
            payload["document"]["recipient"]["tenant_id"] = "foreign"
        elif mode == "ibge":
            payload["document"]["recipient"]["address"]["municipality_name"] = "Rio de Janeiro"
        before = _counts(world)
        if mode in {"duplicate", "nan"}:
            suffix = '"use_case_id":"duplicate"' if mode == "duplicate" else '"extra":NaN'
            content = json.dumps(payload)[:-1] + "," + suffix + "}"
            response = client.post(ROUTE, content=content, headers=_headers())
        else:
            response = client.post(ROUTE, json=payload, headers=_headers())
        assert response.status_code == (409 if mode in {"pin", "conflict"} else 400), response.text
        assert _counts(world) == before
        assert gateway.calls == 0
        assert "52998224725" not in response.text
