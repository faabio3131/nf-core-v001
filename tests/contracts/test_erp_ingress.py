"""ERP-06 ingress foundation: real durable SQLite UoW and scoped synthetic auth."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kordena_fiscal.application.outbox_worker import DurableFiscalOutboxWorker
from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.contingency.outbox import (
    FiscalOutboxStatus,
    FiscalRetryPolicy,
    OutboxClaimSelection,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import FiscalInboxStatus, InboxConflictError
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
)
from kordena_fiscal.integrations.erp_ingress import (
    PROCESS_OPERATION,
    ErpDurableIngress,
    ErpHistoryGrant,
    ErpIngressError,
    ErpIngressReceipt,
    ErpPageRequest,
)
from kordena_fiscal.integrations.erp_mapping import MAPPING_VERSION, ErpMappingEngine, MappingReview
from kordena_fiscal.integrations.erp_pull import ErpPullCoordinator
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
    ResolvedErpConnector,
)
from kordena_fiscal.integrations.erp_review_worker import ErpReviewHandler, build_erp_review_worker
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.runtime.erp_sandbox_ingress import build_erp_sandbox_ingress
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
    WebhookSignatureError,
)

ROOT = Path(__file__).resolve().parents[2] / "contracts" / "erp" / "v1"
MANIFESTS = json.loads((ROOT / "examples" / "connector-manifests.json").read_text())[
    "manifests"
]
FACTS = json.loads((ROOT / "examples" / "wire-fixtures.json").read_text(encoding="utf-8"))[
    "envelopes"
]
NOW = datetime(2026, 12, 1, 12, 5, tzinfo=UTC)


class _InstallationAuthority:
    def __init__(self, selection: ErpInstallationSelection) -> None:
        self.selection = selection

    def resolve_active(self, scope: ExecutionScope) -> ErpInstallationSelection:
        return self.selection


class _SecurityAuthority:
    def __init__(
        self, selection: ErpInstallationSelection, security: WebhookSecurity,
    ) -> None:
        self.selection = selection
        self.security = security
        self.enabled = True

    def verification_security(self, resolved: ResolvedErpConnector) -> WebhookSecurity | None:
        if self.enabled and resolved.selection == self.selection:
            return self.security
        return None


def _setup(tmp_path, *, quota: int = 30, database=None, unique_tenant: bool = False,
           partition=None, initialize=True):
    manifest = copy.deepcopy(MANIFESTS[0])
    if partition:
        manifest["provider"] = partition[2]
    base = manifest["operations"][0]
    manifest["operations"] = [
        {
            **base, "operation_id": mode, "delivery_mode": mode,
            "record_kinds": [
                "purchase", "historical_artifact", "fiscal_document", "batch_manifest",
            ],
        }
        for mode in ("api", "event", "batch")
    ] + [{
        "operation_id": "mirror", "capability": "fiscal_result.mirror",
        "protocol": "in_process", "delivery_mode": "event",
        "schema_ref": "nfcore.erp-facts/v1#outbound", "record_kinds": ["fiscal_result"],
    }]
    raw = canonical_erp_json(manifest)
    digest = hashlib.sha256(raw).hexdigest()
    schema_digest = hashlib.sha256(
        (ROOT / "schemas" / "erp-facts.schema.json").read_bytes(),
    ).hexdigest()
    registry = ErpConnectorRegistry(
        [(raw, digest)], approved_source_contracts={"erp-facts-v1": schema_digest},
    )
    wire = copy.deepcopy(next(x for x in FACTS if x["record"]["kind"] == "purchase"))
    if partition:
        tenant, unit, provider = partition
        wire["scope"].update(tenant_id=tenant, unit_id=unit)
        wire["source"].update(provider=provider, installation_id="installation-" + unit)
    if unique_tenant:
        wire["scope"]["tenant_id"] = f"erp06-{uuid4().hex}"
    scope = ExecutionScope(
        host_namespace=wire["scope"]["host_namespace"],
        tenant_id=wire["scope"]["tenant_id"], unit_id=wire["scope"]["unit_id"],
        environment=FiscalEnvironment.HOMOLOGATION, correlation_id=wire["correlation_id"],
    )
    source = wire["source"]
    binding = ErpInstallationBinding(
        scope=scope, provider=source["provider"], product=source["product"],
        product_version=source["product_version"], installation_id=source["installation_id"],
        external_account_id=source["external_account_id"],
        external_company_id=source["external_company_id"],
        external_branch_id=source["external_branch_id"],
    )
    selection = ErpInstallationSelection(
        binding=binding, manifest_sha256=digest,
        configuration_profile=manifest["configuration_profile"],
        configuration_reference="cfg.sync.1", configuration_revision=1,
        enabled_operations=frozenset({"api", "event", "batch", "mirror"}), active=True,
    )
    authority = _InstallationAuthority(selection)
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
    # Synthetic key only. Real provider signatures/credentials are never assumed.
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"s" * 32},
        ), signing_key_id="test-key",
    )
    auth = _SecurityAuthority(selection, security)
    db = database if database is not None else SqliteFiscalDatabase(tmp_path / "erp-sync.sqlite3")
    if initialize:
        db.initialize()
    service = ErpDurableIngress(
        runtime, db, auth,
        limiter=FixedWindowRateLimiter(max_requests=quota, window_seconds=60),
    )
    return service, runtime, authority, auth, security, db, binding, wire


def _wire(original: dict[str, Any], mode: str, identity: str = "delivery-1") -> bytes:
    value = copy.deepcopy(original)
    if mode == "api":
        value["delivery"] = {"mode": mode, "request_id": identity}
    elif mode == "event":
        value["delivery"] = {"mode": mode, "event_id": identity}
    else:
        value["delivery"] = {"mode": mode, "batch_id": identity, "sequence": 0}
    return canonical_erp_json(value)


def _receive(service, security, binding, mode, raw, *, now=NOW):
    return service.receive(
        binding.scope, binding.installation_id, mode, raw, security.sign(raw, now=now),
        now=now,
    )


def test_cross_channel_replay_is_durable_and_queues_once(tmp_path) -> None:
    service, runtime, _, auth, security, db, binding, wire = _setup(tmp_path)
    first = _receive(service, security, binding, "api", _wire(wire, "api"))
    restarted = ErpDurableIngress(
        runtime, SqliteFiscalDatabase(db.path), auth,
        limiter=FixedWindowRateLimiter(max_requests=30, window_seconds=60),
    )
    replay = _receive(
        restarted, security, binding, "api", _wire(wire, "api"),
        now=NOW + timedelta(seconds=10),
    )
    assert replay.delivery_replay and replay.semantic_replay
    assert replay.outbox_entry_id == first.outbox_entry_id
    for mode in ("event", "batch"):
        receipt = _receive(restarted, security, binding, mode, _wire(wire, mode))
        assert receipt.semantic_replay and not receipt.delivery_replay
        assert receipt.semantic_entry_id == first.semantic_entry_id
        assert receipt.outbox_entry_id == first.outbox_entry_id
        assert receipt.delivery_entry_id != first.delivery_entry_id
        with db.unit_of_work() as uow:
            assert uow.inbox.get(receipt.delivery_entry_id) is not None
    with db.unit_of_work() as uow:
        assert uow.inbox.get(first.semantic_entry_id) is not None
        entry = uow.outbox.get(first.outbox_entry_id)
        assert entry is not None and entry.payload == first.semantic_entry_id.encode("ascii")


def test_semantic_conflict_rolls_back_new_delivery(tmp_path) -> None:
    service, _, _, _, security, db, binding, wire = _setup(tmp_path)
    first = _receive(service, security, binding, "api", _wire(wire, "api"))
    changed = copy.deepcopy(wire)
    changed["record"]["facts"]["partner_external_id"] = "other-supplier"
    changed["facts_sha256"] = erp_facts_digest(changed["record"])
    raw = _wire(changed, "event")
    with pytest.raises(InboxConflictError):
        _receive(service, security, binding, "event", raw)
    # A legitimate retry of this previously rolled-back delivery succeeds.
    clean = _receive(service, security, binding, "event", _wire(wire, "event"))
    assert not clean.delivery_replay and clean.semantic_replay
    assert clean.outbox_entry_id == first.outbox_entry_id
    with db.unit_of_work() as uow:
        assert uow.inbox.get(clean.delivery_entry_id) is not None


def test_changed_delivery_identity_is_not_silently_overwritten(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    _receive(service, security, binding, "api", _wire(wire, "api"))
    changed = copy.deepcopy(wire)
    changed["source"]["source_version"] = "2"
    with pytest.raises(InboxConflictError):
        _receive(service, security, binding, "api", _wire(changed, "api"))


def test_new_version_is_distinct_even_for_same_facts(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    first = _receive(service, security, binding, "api", _wire(wire, "api"))
    changed = copy.deepcopy(wire)
    changed["source"]["source_version"] = "2"
    next_version = _receive(
        service, security, binding, "api", _wire(changed, "api", "delivery-2"),
    )
    assert not next_version.semantic_replay
    assert next_version.semantic_entry_id != first.semantic_entry_id


@pytest.mark.parametrize("change", ["wrong-signature", "stale", "future", "missing-key"])
def test_authentication_fails_closed_before_persistence(tmp_path, change: str) -> None:
    service, _, _, auth, security, db, binding, wire = _setup(tmp_path)
    raw = _wire(wire, "api")
    if change == "wrong-signature":
        signature = security.sign(raw + b" ", now=NOW)
    elif change == "stale":
        signature = security.sign(raw, now=NOW - timedelta(seconds=301))
    elif change == "future":
        signature = security.sign(raw, now=NOW + timedelta(seconds=31))
    else:
        auth.enabled = False
        signature = security.sign(raw, now=NOW)
    with pytest.raises((ErpIngressError, WebhookSignatureError)):
        service.receive(binding.scope, binding.installation_id, "api", raw, signature, now=NOW)
    auth.enabled = True
    receipt = _receive(service, security, binding, "api", raw)
    assert not receipt.semantic_replay and not receipt.delivery_replay
    with db.unit_of_work() as uow:
        assert uow.outbox.get(receipt.outbox_entry_id) is not None


@pytest.mark.parametrize("field", ["tenant_id", "unit_id", "host_namespace", "environment"])
def test_scope_cannot_be_supplied_by_external_wire(tmp_path, field: str) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    changed = copy.deepcopy(wire)
    changed["scope"][field] = "production" if field == "environment" else "other"
    with pytest.raises(ErpContractError):
        _receive(service, security, binding, "api", _wire(changed, "api"))


def test_revoked_installation_and_production_blocked(tmp_path) -> None:
    service, _, authority, _, security, _, binding, wire = _setup(tmp_path)
    raw = _wire(wire, "api")
    authority.selection = replace(authority.selection, active=False)
    with pytest.raises(ErpRegistryError):
        _receive(service, security, binding, "api", raw)
    production = replace(binding, scope=replace(
        binding.scope, environment=FiscalEnvironment.PRODUCTION,
    ))
    with pytest.raises(ErpIngressError):
        _receive(service, security, production, "api", raw)


def test_rate_limit_shared_by_installation_across_modes(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path, quota=1)
    _receive(service, security, binding, "api", _wire(wire, "api"))
    with pytest.raises(ErpIngressError, match="rate exceeded"):
        _receive(service, security, binding, "event", _wire(wire, "event"))


def test_size_limit_is_checked_before_signature(tmp_path) -> None:
    service, _, _, _, security, _, binding, _ = _setup(tmp_path)
    raw = b"x" * (MAX_ENVELOPE_BYTES + 1)
    with pytest.raises(ErpIngressError, match="size"):
        _receive(service, security, binding, "api", raw)


def _page(
    binding, wire, *, sequence=0, cursor=None, next_cursor=None,
    stream="history", records=None, operation="api",
):
    return canonical_erp_json({
        "scope": binding.scope_claims(),
        "source_identity": binding.source_claims(),
        "operation_id": operation,
        "stream": stream,
        "sequence": sequence,
        "cursor": cursor,
        "next_cursor": next_cursor,
        "records": records if records is not None else [json.loads(_wire(wire, operation))],
    })


def _receive_page(service, security, binding, raw, *, now=NOW, operation="api"):
    return service.receive_page(
        binding.scope, binding.installation_id, operation, raw,
        security.sign(raw, now=now), now=now,
    )


def _page_journey(service, security, binding, wire):
    first = _receive_page(
        service, security, binding, _page(binding, wire, next_cursor="cursor-1"),
    )
    assert not first.replay and first.next_cursor == "cursor-1"
    assert service.next_page_request(
        binding.scope, binding.installation_id, "api", "history", 1,
    ) == ErpPageRequest("history", 1, "cursor-1")
    # An independently delivered event shares the same logical review.
    event = _receive(service, security, binding, "event", _wire(wire, "event"))
    assert event.semantic_replay
    assert event.outbox_entry_id == first.records[0].outbox_entry_id
    second_wire = copy.deepcopy(wire)
    second_wire["source"]["source_version"] = "2"
    second = _receive_page(
        service, security, binding,
        _page(
            binding, wire, sequence=1, cursor="cursor-1",
            records=[json.loads(_wire(second_wire, "api", "delivery-2"))],
        ),
    )
    assert not second.replay and second.next_cursor is None
    assert service.next_page_request(
        binding.scope, binding.installation_id, "api", "history", 2,
    ) is None
    replay = _receive_page(
        service, security, binding, _page(binding, wire, next_cursor="cursor-1"),
    )
    assert replay.replay and replay.records[0].semantic_replay
    assert replay.checkpoint_id == first.checkpoint_id
    return first, second


def test_page_checkpoint_replays_and_resumes_after_restart(tmp_path) -> None:
    service, runtime, _, auth, security, db, binding, wire = _setup(tmp_path)
    first, second = _page_journey(service, security, binding, wire)
    restarted = ErpDurableIngress(
        runtime, SqliteFiscalDatabase(db.path), auth,
        limiter=FixedWindowRateLimiter(max_requests=30, window_seconds=60),
    )
    assert restarted.next_page_request(
        binding.scope, binding.installation_id, "api", "history", 1,
    ) == ErpPageRequest("history", 1, "cursor-1")
    assert restarted.next_page_request(
        binding.scope, binding.installation_id, "api", "history", 2,
    ) is None
    with db.unit_of_work() as uow:
        assert uow.inbox.get(first.checkpoint_id) is not None
        assert uow.inbox.get(second.checkpoint_id) is not None
        assert uow.outbox.get(first.records[0].outbox_entry_id) is not None


def test_page_gap_wrong_cursor_and_fork_fail_closed(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    missing = _page(binding, wire, sequence=1, cursor="cursor-1")
    with pytest.raises(ErpIngressError, match="predecessor"):
        _receive_page(service, security, binding, missing)
    _receive_page(service, security, binding, _page(binding, wire, next_cursor="cursor-1"))
    with pytest.raises(ErpIngressError, match="predecessor"):
        _receive_page(
            service, security, binding, _page(binding, wire, sequence=1, cursor="wrong"),
        )
    with pytest.raises(InboxConflictError):
        _receive_page(service, security, binding, _page(binding, wire, next_cursor="fork"))


def test_page_failure_rolls_back_every_record_and_checkpoint(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    first = json.loads(_wire(wire, "api", "page-one"))
    conflicting = copy.deepcopy(wire)
    conflicting["record"]["facts"]["partner_external_id"] = "different"
    conflicting["facts_sha256"] = erp_facts_digest(conflicting["record"])
    second = json.loads(_wire(conflicting, "api", "page-two"))
    with pytest.raises(InboxConflictError):
        _receive_page(
            service, security, binding, _page(binding, wire, records=[first, second]),
        )
    with pytest.raises(ErpIngressError, match="predecessor"):
        service.next_page_request(binding.scope, binding.installation_id, "api", "history", 1)
    receipt = _receive_page(
        service, security, binding, _page(binding, wire, records=[first]),
    )
    assert not receipt.replay
    assert not receipt.records[0].semantic_replay and not receipt.records[0].delivery_replay


def test_page_rejects_cursor_cycle(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    _receive_page(service, security, binding, _page(binding, wire, next_cursor="one"))
    _receive_page(
        service, security, binding,
        _page(binding, wire, sequence=1, cursor="one", next_cursor="two"),
    )
    with pytest.raises(ErpIngressError, match="cycle"):
        _receive_page(
            service, security, binding,
            _page(binding, wire, sequence=2, cursor="two", next_cursor="one"),
        )


@pytest.mark.parametrize("mutation", ["scope", "installation", "operation", "empty", "limits"])
def test_page_rejects_unbound_or_unbounded_packet(tmp_path, mutation: str) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path)
    packet = json.loads(_page(binding, wire))
    if mutation == "scope":
        packet["scope"]["tenant_id"] = "foreign"
    elif mutation == "installation":
        packet["source_identity"]["installation_id"] = "foreign"
    elif mutation == "operation":
        packet["operation_id"] = "event"
    elif mutation == "empty":
        packet["records"] = []
        packet["next_cursor"] = "unexpected"
    else:
        packet["records"] *= 101
    with pytest.raises(ErpIngressError):
        _receive_page(service, security, binding, canonical_erp_json(packet))


def test_pull_resumes_only_from_durable_cursor(tmp_path) -> None:
    service, runtime, _, _, security, _, binding, wire = _setup(tmp_path)

    class Transport:
        requests = []

        def transport(self, resolved):
            return self

        def fetch(self, request):
            self.requests.append(request)
            raw = _page(
                binding, wire, stream=request.stream, sequence=request.sequence,
                cursor=request.cursor,
                next_cursor="cursor-1" if request.sequence == 0 else None,
            )
            return raw, security.sign(raw, now=NOW)

    transport = Transport()
    coordinator = ErpPullCoordinator(runtime, service, transport)
    args = (binding.scope, binding.installation_id, "api", "history")
    first = coordinator.pull_next(*args, 0, now=NOW)
    assert first is not None and first.next_cursor == "cursor-1"
    second = coordinator.pull_next(*args, 1, now=NOW)
    assert second is not None and second.next_cursor is None
    assert coordinator.pull_next(*args, 2, now=NOW) is None
    assert transport.requests == [
        ErpPageRequest("history", 0, None), ErpPageRequest("history", 1, "cursor-1"),
    ]


def test_pull_cannot_substitute_signed_page_of_another_stream(tmp_path) -> None:
    service, runtime, _, _, security, _, binding, wire = _setup(tmp_path)

    class Transport:
        def transport(self, resolved):
            return self

        def fetch(self, request):
            raw = _page(binding, wire, stream="different")
            return raw, security.sign(raw, now=NOW)

    with pytest.raises(ErpIngressError, match="requested checkpoint"):
        ErpPullCoordinator(runtime, service, Transport()).pull_next(
            binding.scope, binding.installation_id, "api", "history", 0, now=NOW,
        )


def _mapped_packet(runtime, authority, binding, source, case):
    resolved = runtime.resolve_facts(binding.scope, binding.installation_id, "api")
    profile = {
        "mapping_version": MAPPING_VERSION, "mapping_id": case["mapping_id"],
        "revision": case["revision"], "provider": binding.provider, "product": binding.product,
        "product_version": binding.product_version,
        "manifest_sha256": resolved.descriptor.manifest_sha256,
        "source_contract_sha256": resolved.descriptor.source_sha256,
        "configuration_reference": authority.selection.configuration_reference,
        "configuration_revision": authority.selection.configuration_revision,
        "operation_id": "api", "record_kind": "purchase", "rules": case["rules"],
    }
    raw_profile = canonical_erp_json(profile)
    engine = ErpMappingEngine(
        runtime, mapping=raw_profile, approved_sha256=hashlib.sha256(raw_profile).hexdigest(),
    )

    class MappingAuthority:
        def mapping(self, resolved):
            return engine

    raw_source = canonical_erp_json(source)
    packet = canonical_erp_json({
        "scope": binding.scope_claims(), "source_identity": binding.source_claims(),
        "operation_id": "api", "source_b64": base64.b64encode(raw_source).decode("ascii"),
        "observed_at": "2026-12-01T12:05:00Z",
        "delivery": {"mode": "api", "request_id": "mapped-1"}, "causation_id": None,
    })
    return packet, MappingAuthority(), raw_source


def test_mapping_signed_source_is_persisted_with_provenance(tmp_path) -> None:
    service, runtime, authority, _, security, db, binding, _ = _setup(tmp_path)
    case = json.loads((ROOT / "examples" / "mapping-fixtures.json").read_text(
        encoding="utf-8",
    ))["cases"][0]
    packet, mappings, source = _mapped_packet(runtime, authority, binding, case["source"], case)
    receipt = service.receive_mapped(
        binding.scope, binding.installation_id, "api", packet,
        security.sign(packet, now=NOW), now=NOW, mappings=mappings,
    )
    assert isinstance(receipt, ErpIngressReceipt)
    with db.unit_of_work() as uow:
        entry = uow.inbox.get(receipt.delivery_entry_id)
        assert entry is not None
        evidence = json.loads(entry.payload)["mapping_evidence"]
        assert evidence["source_sha256"] == hashlib.sha256(source).hexdigest()
        assert evidence["facts_sha256"] == receipt.facts_sha256
    packet_changed = packet.replace(b"mapped-1", b"mapped-2")
    with pytest.raises(WebhookSignatureError):
        service.receive_mapped(
            binding.scope, binding.installation_id, "api", packet_changed,
            security.sign(packet, now=NOW), now=NOW, mappings=mappings,
        )


def test_mapping_review_does_not_create_valid_facts(tmp_path) -> None:
    service, runtime, authority, _, security, db, binding, _ = _setup(tmp_path)
    case = json.loads((ROOT / "examples" / "mapping-fixtures.json").read_text(
        encoding="utf-8",
    ))["cases"][0]
    source = copy.deepcopy(case["source"])
    del source["purchase"]["partner"]
    packet, mappings, _ = _mapped_packet(runtime, authority, binding, source, case)
    result = service.receive_mapped(
        binding.scope, binding.installation_id, "api", packet,
        security.sign(packet, now=NOW), now=NOW, mappings=mappings,
    )
    assert isinstance(result, MappingReview)
    assert result.reason == "missing_field"
    worker = build_erp_review_worker(db, authority, binding.scope, lambda: NOW)
    assert worker.run_once(now=NOW) == ()


def test_http_routes_disabled_by_default_and_authenticated(tmp_path) -> None:
    service, _, _, _, security, _, binding, wire = _setup(tmp_path, quota=2)

    class ScopeAuthority:
        def resolve_scope(self, installation_id, operation_id):
            return binding.scope if installation_id == binding.installation_id else None

    url = (
        f"/internal/erp-sync/v1/installations/{binding.installation_id}/operations/api/api"
    )
    disabled = FastAPI()
    disabled.include_router(build_erp_sandbox_ingress(service, ScopeAuthority(), lambda: NOW))
    assert TestClient(disabled).post(url).status_code == 404
    app = FastAPI()
    app.include_router(build_erp_sandbox_ingress(
        service, ScopeAuthority(), lambda: NOW, enabled=True,
    ))
    client = TestClient(app)
    raw = _wire(wire, "api")
    headers = {"X-NFCore-ERP-Signature": security.sign(raw, now=NOW).header_value}
    assert client.post(url, content=raw).status_code == 401
    assert client.post(url, content=raw + b" ", headers=headers).status_code == 401
    result = client.post(url, content=raw, headers=headers)
    assert result.status_code == 202
    assert result.json()["status"] == "persisted_review_required"
    assert client.post(url[:-3] + "events", content=raw, headers=headers).status_code == 422
    assert client.post(url, content=raw, headers=headers).status_code == 429
    assert client.post(
        url, content=b"x" * (MAX_ENVELOPE_BYTES + 1), headers=headers,
    ).status_code == 413


def test_review_worker_recovers_commit_before_outbox_ack(tmp_path) -> None:
    service, _, authority, _, security, db, binding, wire = _setup(tmp_path)
    receipt = _receive(service, security, binding, "api", _wire(wire, "api"))
    handler = ErpReviewHandler(db, authority, binding.scope, lambda: NOW)

    class Crash(BaseException):
        pass

    class CrashingHandler:
        def dispatch(self, entry):
            handler.dispatch(entry)
            raise Crash

    worker = DurableFiscalOutboxWorker(
        uow_factory=db, handler=CrashingHandler(),
        claim_selection=OutboxClaimSelection(binding.scope, frozenset({PROCESS_OPERATION})),
    )
    with pytest.raises(Crash):
        worker.run_once(now=NOW, lease_duration=timedelta(seconds=5))
    restarted = SqliteFiscalDatabase(db.path)
    with restarted.unit_of_work() as uow:
        entry = uow.inbox.get(receipt.semantic_entry_id)
        assert entry is not None and entry.status is FiscalInboxStatus.PROCESSED
        assert entry.version == 2
    later = NOW + timedelta(seconds=5)
    recovered = build_erp_review_worker(
        restarted, authority, binding.scope, lambda: later,
    ).run_once(now=later)
    assert len(recovered) == 1
    assert recovered[0].status is FiscalOutboxStatus.SUCCEEDED
    assert recovered[0].attempt_count == 2
    assert recovered[0].completion_reference == f"erp-review-required:{receipt.semantic_entry_id}"
    with restarted.unit_of_work() as uow:
        entry = uow.inbox.get(receipt.semantic_entry_id)
        assert entry is not None and entry.version == 2


def test_revoked_review_worker_never_approves_or_issues(tmp_path) -> None:
    service, _, authority, _, security, db, binding, wire = _setup(tmp_path)
    receipt = _receive(service, security, binding, "api", _wire(wire, "api"))
    authority.selection = replace(authority.selection, active=False)
    result = build_erp_review_worker(
        db, authority, binding.scope, lambda: NOW,
    ).run_once(now=NOW)
    assert len(result) == 1 and result[0].status is FiscalOutboxStatus.DEAD_LETTER
    with db.unit_of_work() as uow:
        entry = uow.inbox.get(receipt.semantic_entry_id)
        assert entry is not None and entry.status is FiscalInboxStatus.RECEIVED


def test_review_worker_retries_bounded_and_dead_letters(tmp_path) -> None:
    service, _, _, _, security, db, binding, wire = _setup(tmp_path)
    receipt = _receive(service, security, binding, "api", _wire(wire, "api"))

    class Unavailable:
        def resolve_active(self, scope):
            raise TimeoutError("private-provider-error")

    now = NOW
    worker = build_erp_review_worker(
        db, Unavailable(), binding.scope, lambda: now,
        retry_policy=FiscalRetryPolicy(max_attempts=2, initial_delay_seconds=3),
    )
    result = worker.run_once(now=now)[0]
    assert result.status is FiscalOutboxStatus.RETRY_WAIT
    assert "private-provider-error" not in (result.last_error or "")
    now += timedelta(seconds=3)
    result = worker.run_once(now=now)[0]
    assert result.status is FiscalOutboxStatus.DEAD_LETTER
    with db.unit_of_work() as uow:
        entry = uow.inbox.get(receipt.semantic_entry_id)
        assert entry is not None and entry.status is FiscalInboxStatus.RECEIVED


def test_page_and_review_journey_real_postgresql(tmp_path) -> None:
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    db = PostgresFiscalDatabase(dsn)
    try:
        service, _, authority, _, security, _, binding, wire = _setup(
            tmp_path, database=db, unique_tenant=True,
        )
        first, second = _page_journey(service, security, binding, wire)
        worker = build_erp_review_worker(db, authority, binding.scope, lambda: NOW)
        results = worker.run_once(now=NOW)
        assert {item.entry_id for item in results} == {
            first.records[0].outbox_entry_id, second.records[0].outbox_entry_id,
        }
        assert all(item.status is FiscalOutboxStatus.SUCCEEDED for item in results)
        assert worker.run_once(now=NOW) == ()
    finally:
        db.close()


def _history_setup(tmp_path):
    _, runtime, _, auth, security, db, binding, _ = _setup(tmp_path)
    wire = copy.deepcopy(next(x for x in FACTS if x["record"]["kind"] == "historical_artifact"))
    wire["scope"] = binding.scope_claims()
    wire["source"].update(binding.source_claims())
    facts = wire["record"]["facts"]
    archive = FiscalArchiveEntry.build(
        scope=binding.scope, document_reference="history-fixture",
        kind=FiscalArchiveKind.OTHER, content=b"synthetic EFD evidence",
        media_type="text/plain", archived_at=NOW,
        retention=RetentionPolicyMetadata("synthetic", 1),
    )
    with db.unit_of_work() as uow:
        uow.archive.append(archive)
        uow.commit()
    facts["evidence"].update({
        "sha256": archive.content_sha256, "size_bytes": len(archive.content),
    })
    wire["facts_sha256"] = erp_facts_digest(wire["record"])

    class History:
        grant = ErpHistoryGrant(
            archive.entry_id, facts["issuer_cnpj"], facts["artifact_kind"],
            wire["competence"], facts["evidence"]["reference"],
        )

        def current(self, resolved, validated):
            return self.grant

    history = History()
    service = ErpDurableIngress(
        runtime, db, auth,
        limiter=FixedWindowRateLimiter(max_requests=30, window_seconds=60),
        history=history,
    )
    return service, history, security, db, binding, wire, archive


def test_history_file_evidence_deduped_across_event_and_batch(tmp_path):
    service, _, security, db, binding, wire, archive = _history_setup(tmp_path)
    first = _receive(service, security, binding, "event", _wire(wire, "event"))
    page = _page(binding, wire, operation="batch")
    backfill = _receive_page(service, security, binding, page, operation="batch")
    assert backfill.records[0].semantic_replay
    assert first.outbox_entry_id == backfill.records[0].outbox_entry_id
    with db.unit_of_work() as uow:
        delivery = uow.inbox.get(first.delivery_entry_id)
        assert delivery is not None
        assert json.loads(delivery.payload)["historical_archive_entry_id"] == archive.entry_id
    changed = copy.deepcopy(wire)
    changed["source"]["external_id"] = "another-external-id"
    with pytest.raises(InboxConflictError):
        _receive(service, security, binding, "event", _wire(changed, "event", "delivery-2"))


@pytest.mark.parametrize("field", ["issuer_cnpj", "competence", "archive_entry_id", "reference"])
def test_history_requires_current_canonical_evidence(tmp_path, field):
    service, history, security, _, binding, wire, _ = _history_setup(tmp_path)
    history.grant = replace(history.grant, **{field: "different"})
    with pytest.raises(ErpIngressError):
        _receive(service, security, binding, "event", _wire(wire, "event"))


def test_history_refuses_digest_or_length_mismatch(tmp_path):
    service, _, security, _, binding, wire, _ = _history_setup(tmp_path)
    wire["record"]["facts"]["evidence"]["size_bytes"] += 1
    wire["facts_sha256"] = erp_facts_digest(wire["record"])
    with pytest.raises(ErpIngressError, match="bytes or scope"):
        _receive(service, security, binding, "event", _wire(wire, "event"))
