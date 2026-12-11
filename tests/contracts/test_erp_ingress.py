"""ERP-06 ingress foundation: real durable SQLite UoW and scoped synthetic auth."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import InboxConflictError
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
)
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress, ErpIngressError
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
    ResolvedErpConnector,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase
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


def _setup(tmp_path, *, quota: int = 30):
    manifest = copy.deepcopy(MANIFESTS[0])
    base = manifest["operations"][0]
    manifest["operations"] = [
        {**base, "operation_id": mode, "delivery_mode": mode}
        for mode in ("api", "event", "batch")
    ]
    raw = canonical_erp_json(manifest)
    digest = hashlib.sha256(raw).hexdigest()
    schema_digest = hashlib.sha256(
        (ROOT / "schemas" / "erp-facts.schema.json").read_bytes(),
    ).hexdigest()
    registry = ErpConnectorRegistry(
        [(raw, digest)], approved_source_contracts={"erp-facts-v1": schema_digest},
    )
    wire = copy.deepcopy(next(x for x in FACTS if x["record"]["kind"] == "purchase"))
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
        enabled_operations=frozenset({"api", "event", "batch"}), active=True,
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
    db = SqliteFiscalDatabase(tmp_path / "erp-sync.sqlite3")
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
