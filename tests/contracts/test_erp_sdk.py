"""ERP-07 SDK certification journeys, using the same production ports.

All provider identities and signing keys are synthetic. No network or fiscal
effect is enabled. The two persistence backends execute the same journey.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kordena_fiscal.contingency.outbox import FiscalOutboxStatus
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import InboxConflictError
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress, ErpPageRequest
from kordena_fiscal.integrations.erp_mapping import ErpMappingEngine, MappedErpFacts
from kordena_fiscal.integrations.erp_pull import ErpPullCoordinator
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpOperationDescriptor,
    ErpRegistryError,
)
from kordena_fiscal.integrations.erp_review_worker import build_erp_review_worker
from kordena_fiscal.integrations.erp_sdk import (
    build_mapping_candidate,
    build_sandbox_candidate,
    compare_connector_versions,
)
from kordena_fiscal.integrations.erp_sdk_cli import generate_candidate
from kordena_fiscal.integrations.erp_sdk_sandbox import FixturePullTransport
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.runtime.erp_sandbox_ingress import build_erp_sandbox_ingress
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "erp" / "v1"
EXAMPLES = CONTRACT / "examples"
FIXTURE = json.loads((EXAMPLES / "sdk-certification-fixtures.json").read_text(encoding="utf-8"))
SPEC = FIXTURE["connector"]
WIRE = json.loads((EXAMPLES / "wire-fixtures.json").read_text(encoding="utf-8"))
MANIFESTS = json.loads((EXAMPLES / "connector-manifests.json").read_text(encoding="utf-8"))
BLING = json.loads((ROOT / "contracts/integrations/bling-v3.json").read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 1, 12, 5, tzinfo=UTC)
MAPPING_CASE = json.loads((EXAMPLES / "mapping-fixtures.json").read_text(encoding="utf-8"))[
    "cases"
][0]


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _pins():
    return {
        "erp-facts-v1": _sha((CONTRACT / "schemas/erp-facts.schema.json").read_bytes()),
        "bling-v3-openapi": BLING["official_openapi_sha256"],
    }


def _operations():
    return tuple(
        ErpOperationDescriptor(
            row["operation_id"], row["capability"], row["protocol"],
            row["delivery_mode"], row["schema_ref"], frozenset(row["record_kinds"]),
        )
        for row in SPEC["operations"]
    )


def _candidate(version, **changes):
    args = {
        "provider": SPEC["provider"], "product": SPEC["product"],
        "product_version": version, "revision": "1.0.0",
        "configuration_profile": SPEC["configuration_profile"],
        "source_reference": SPEC["source_reference"], "source_sha256": SPEC["source_sha256"],
        "approved_source_contracts": _pins(), "operations": _operations(),
    }
    args.update(changes)
    return build_sandbox_candidate(**args)


def test_sdk_template_roundtrip_and_independent_pins():
    assert FIXTURE["fixture_version"] == "nfcore.erp-sdk-fixtures/v1"
    candidate = _candidate("1.0")
    assert candidate == _candidate("1.0")
    assert candidate.sha256 == _sha(candidate.manifest)
    registry = ErpConnectorRegistry(
        [(candidate.manifest, candidate.sha256)], approved_source_contracts=_pins(),
    )
    assert registry.require(candidate.descriptor.key) == candidate.descriptor
    with pytest.raises(ErpRegistryError):
        _candidate("1.0", source_sha256="0" * 64)
    with pytest.raises(ErpRegistryError):
        ErpConnectorRegistry(
            [(candidate.manifest + b" ", candidate.sha256)], approved_source_contracts=_pins(),
        )


def test_compatibility_is_explicit_and_conservative():
    old, new = (_candidate(version).descriptor for version in SPEC["versions"])
    assert compare_connector_versions(old, new).compatible
    assert not compare_connector_versions(old, old).compatible
    assert not compare_connector_versions(old, replace(new, source_sha256="0" * 64)).compatible
    changed_profile = replace(new, configuration_profile="other")
    assert not compare_connector_versions(old, changed_profile).compatible
    assert not compare_connector_versions(old, replace(new, engine="reference_only")).compatible
    removed = replace(new, operations=new.operations[:1])
    result = compare_connector_versions(old, removed)
    assert result.reasons == ("OPERATION_REMOVED:purchase-event",)
    changed = replace(
        new, operations=(replace(new.operations[0], delivery_mode="event"), new.operations[1]),
    )
    assert not compare_connector_versions(old, changed).compatible


def test_reference_bling_contract_is_pinned_but_not_executable():
    ref = FIXTURE["references"]["bling"]
    raw = canonical_erp_json(MANIFESTS["manifests"][ref["manifest_index"]])
    registry = ErpConnectorRegistry([(raw, _sha(raw))], approved_source_contracts=_pins())
    descriptor = registry.require(ErpConnectorKey("bling", "Bling ERP", "v3"))
    assert descriptor.engine == ref["reference_mode"]
    assert descriptor.source_sha256 == BLING["official_openapi_sha256"]
    assert descriptor.source_sha256 == ref["expected_source_sha256"]
    assert {op.operation_id for op in descriptor.operations} == {
        *BLING["operations"], "receive_order_event",
    }
    assert BLING["result"]["provider_xml_import"] is ref["provider_xml_import"] is False
    sale = next(row for row in WIRE["envelopes"] if row["record"]["kind"] == "sale")
    claims = sale["source"]
    scope = ExecutionScope(
        tenant_id=sale["scope"]["tenant_id"], unit_id=sale["scope"]["unit_id"],
        host_namespace=sale["scope"]["host_namespace"],
        environment=FiscalEnvironment.HOMOLOGATION,
        correlation_id=sale["correlation_id"],
    )
    binding = ErpInstallationBinding(
        scope, claims["provider"], claims["product"], claims["product_version"],
        claims["installation_id"], claims["external_account_id"], claims["external_company_id"],
        claims["external_branch_id"],
    )
    validated = validate_erp_ingress(canonical_erp_json(sale), binding)
    assert validated.payload()["source"]["external_id"] == str(WIRE["raw_bling_sale"]["id"])
    assert validated.payload()["record"]["facts"]["totals"]["total_minor"] == 2700
    selected = ErpInstallationSelection(
        binding, descriptor.manifest_sha256, descriptor.configuration_profile,
        "cfg.bling.ref", 1, frozenset({"fetch_order"}), True,
    )

    class Authority:
        def resolve_active(self, scope):
            return selected

    runtime = ErpConnectorRuntime(registry, Authority(), sandbox_enabled=True)
    with pytest.raises(ErpRegistryError, match="reference-only"):
        runtime.resolve_facts(scope, binding.installation_id, "fetch_order")


class _Authority:
    def __init__(self, selected):
        self.selected = selected
        self.security = WebhookSecurity(
            key_resolver=InMemoryWebhookKeyRing(
                active_key_id="sdk-synthetic", keys={"sdk-synthetic": b"k" * 32},
            ), signing_key_id="sdk-synthetic",
        )

    def resolve_active(self, scope):
        if scope.identity_partition_key != self.selected.binding.scope.identity_partition_key:
            return None
        return replace(self.selected, binding=replace(self.selected.binding, scope=scope))

    def resolve_scope(self, installation_id, operation_id):
        if installation_id == self.selected.binding.installation_id:
            return self.selected.binding.scope
        return None

    def verification_security(self, resolved):
        if resolved.selection == self.resolve_active(resolved.selection.binding.scope):
            return self.security
        return None


def _wire(binding, mode, delivery_id):
    value = copy.deepcopy(next(
        row for row in WIRE["envelopes"] if row["record"]["kind"] == "purchase"
    ))
    value["scope"] = binding.scope_claims()
    value["source"].update(binding.source_claims())
    value["correlation_id"] = binding.scope.correlation_id
    field = "request_id" if mode == "api" else "event_id"
    value["delivery"] = {"mode": mode, field: delivery_id}
    return value


def _journey(db):
    v1, v2 = (_candidate(version) for version in SPEC["versions"])
    assert compare_connector_versions(v1.descriptor, v2.descriptor).compatible
    registry = ErpConnectorRegistry(
        [(v1.manifest, v1.sha256), (v2.manifest, v2.sha256)],
        approved_source_contracts=_pins(),
    )
    scope = ExecutionScope(
        host_namespace="sdk-example", tenant_id=f"sdk-{uuid4().hex}", unit_id="unit-1",
        environment=FiscalEnvironment.HOMOLOGATION, correlation_id="sdk-journey",
    )
    binding = ErpInstallationBinding(
        scope, SPEC["provider"], SPEC["product"], "1.0",
        "sdk-install", "account", "company", "branch",
    )
    authority = _Authority(ErpInstallationSelection(
        binding, v1.sha256, SPEC["configuration_profile"], "cfg.sdk", 1,
        frozenset({"pull-purchases", "purchase-event"}), True,
    ))
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
    ingress = ErpDurableIngress(
        runtime, db, authority,
        limiter=FixedWindowRateLimiter(max_requests=30, window_seconds=60),
    )

    operation = "pull-purchases"
    resolved = runtime.resolve_facts(scope, binding.installation_id, operation)
    mapping1 = build_mapping_candidate(
        runtime, resolved, mapping_id="sdk-purchase", revision=1,
        record_kind="purchase", rules=MAPPING_CASE["rules"],
    )
    engine1 = ErpMappingEngine(runtime, mapping=mapping1.profile, approved_sha256=mapping1.sha256)
    source = canonical_erp_json(MAPPING_CASE["source"])
    mapped = engine1.map(
        scope, binding.installation_id, operation, source,
        observed_at="2026-12-01T12:05:00Z",
        delivery={"mode": "api", "request_id": "sdk-pull-v1"},
    )
    assert isinstance(mapped, MappedErpFacts)
    assert engine1.reconstruct_source(scope, binding.installation_id, operation, mapped) == source
    page = canonical_erp_json({
        "scope": binding.scope_claims(), "source_identity": binding.source_claims(),
        "operation_id": operation, "stream": "sdk-stream", "sequence": 0,
        "cursor": None, "next_cursor": None, "records": [mapped.envelope.payload()],
    })
    request = ErpPageRequest("sdk-stream", 0, None)
    transport = FixturePullTransport(
        resolved, {request: page}, authority.security, lambda: NOW,
        fail_once=frozenset({request}),
    )
    coordinator = ErpPullCoordinator(runtime, ingress, transport)
    args = (scope, binding.installation_id, operation, "sdk-stream")
    with pytest.raises(TimeoutError, match="simulated transport timeout"):
        coordinator.pull_next(*args, 0, now=NOW)
    first = coordinator.pull_next(*args, 0, now=NOW)
    assert first is not None and len(first.records) == 1
    assert not first.replay and not first.records[0].semantic_replay
    assert coordinator.pull_next(*args, 1, now=NOW) is None
    assert transport.attempts(request) == 2
    receipt = first.records[0]
    # Upgrade requires a new approved manifest and configuration revision,
    # not a change to the fiscal core or business identity.
    upgraded = replace(binding, product_version="2.0")
    authority.selected = replace(
        authority.selected, binding=upgraded, manifest_sha256=v2.sha256,
        configuration_revision=2,
    )
    old_wire = canonical_erp_json(_wire(binding, "event", "old-version"))
    with pytest.raises(ErpContractError):
        ingress.receive(
            scope, binding.installation_id, "purchase-event", old_wire,
            authority.security.sign(old_wire, now=NOW), now=NOW,
        )
    with pytest.raises(ErpContractError):
        build_mapping_candidate(
            runtime, resolved, mapping_id="sdk-stale", revision=1,
            record_kind="purchase", rules=MAPPING_CASE["rules"],
        )
    assert transport.transport(
        runtime.resolve_facts(scope, upgraded.installation_id, operation),
    ) is None
    event_operation = "purchase-event"
    resolved2 = runtime.resolve_facts(scope, upgraded.installation_id, event_operation)
    mapping2 = build_mapping_candidate(
        runtime, resolved2, mapping_id="sdk-purchase", revision=2,
        record_kind="purchase", rules=MAPPING_CASE["rules"],
    )
    assert mapping2.sha256 != mapping1.sha256
    engine2 = ErpMappingEngine(runtime, mapping=mapping2.profile, approved_sha256=mapping2.sha256)

    class Mappings:
        def mapping(self, current):
            return engine2 if current == resolved2 else None

    app = FastAPI()
    app.include_router(build_erp_sandbox_ingress(
        ingress, authority, lambda: NOW, enabled=True, mappings=Mappings(),
    ))
    prefix = "/internal/erp-sync/v1/installations/sdk-install/operations/purchase-event/"
    url = prefix + "mapped-events"
    packet = {
        "scope": upgraded.scope_claims(), "source_identity": upgraded.source_claims(),
        "operation_id": event_operation, "source_b64": base64.b64encode(source).decode("ascii"),
        "observed_at": "2026-12-01T12:05:00Z",
        "delivery": {"mode": "event", "event_id": "sdk-event-v2"}, "causation_id": None,
    }
    raw = canonical_erp_json(packet)
    headers = {"X-NFCore-ERP-Signature": authority.security.sign(raw, now=NOW).header_value}
    client = TestClient(app)
    assert client.post(url, content=raw, headers=headers).status_code == 202
    replay = client.post(url, content=raw, headers=headers)
    assert replay.status_code == 202
    assert replay.json()["semantic_entry_id"] == receipt.semantic_entry_id
    assert replay.json()["outbox_entry_id"] == receipt.outbox_entry_id
    assert replay.json()["delivery_replay"] is True
    with db.unit_of_work() as uow:
        delivered = uow.inbox.get(replay.json()["delivery_entry_id"])
        assert delivered is not None
        provenance = json.loads(delivered.payload)["mapping_evidence"]
        assert provenance["mapping_sha256"] == mapping2.sha256
        assert provenance["source_sha256"] == _sha(source)
    assert client.post(url, content=raw + b" ", headers=headers).status_code == 401
    bad_source = copy.deepcopy(MAPPING_CASE["source"])
    del bad_source["purchase"]["partner"]
    bad_packet = canonical_erp_json({
        **packet, "source_b64": base64.b64encode(canonical_erp_json(bad_source)).decode("ascii"),
        "delivery": {"mode": "event", "event_id": "sdk-invalid-source"},
    })
    bad_headers = {
        "X-NFCore-ERP-Signature": authority.security.sign(bad_packet, now=NOW).header_value,
    }
    assert client.post(url, content=bad_packet, headers=bad_headers).status_code == 422
    changed = _wire(upgraded, "event", "sdk-conflict")
    changed["record"]["facts"]["partner_external_id"] = "another-supplier"
    changed["facts_sha256"] = erp_facts_digest(changed["record"])
    conflict = canonical_erp_json(changed)
    with pytest.raises(InboxConflictError):
        ingress.receive(
            scope, binding.installation_id, "purchase-event", conflict,
            authority.security.sign(conflict, now=NOW), now=NOW,
        )
    assert authority.resolve_active(replace(scope, tenant_id="foreign")) is None
    worker = build_erp_review_worker(db, authority, scope, lambda: NOW)
    outcomes = worker.run_once(now=NOW)
    assert len(outcomes) == 1 and outcomes[0].entry_id == receipt.outbox_entry_id
    assert outcomes[0].status is FiscalOutboxStatus.SUCCEEDED
    assert worker.run_once(now=NOW) == ()
    with db.unit_of_work() as uow:
        stored = uow.inbox.get(receipt.semantic_entry_id)
        assert stored is not None
        facts = json.loads(stored.payload)["record"]["facts"]
        assert facts["totals"]["total_minor"] == FIXTURE["references"]["expected_total_minor"]
        assert facts["lines"][0]["quantity"] == FIXTURE["references"]["expected_quantity"]
    authority.selected = replace(authority.selected, active=False)
    assert client.post(url, content=raw, headers=headers).status_code == 422


def test_new_erp_and_version_upgrade_sqlite(tmp_path):
    db = SqliteFiscalDatabase(tmp_path / "erp07-sdk.sqlite3")
    db.initialize()
    _journey(db)


def test_new_erp_and_version_upgrade_postgresql():
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    db = PostgresFiscalDatabase(dsn)
    try:
        db.initialize()
        _journey(db)
    finally:
        db.close()


def test_executable_template_cli_emits_candidate_not_approval():
    template = EXAMPLES / "sdk-certification-fixtures.json"
    contract = CONTRACT / "schemas/erp-facts.schema.json"
    pin = _pins()["erp-facts-v1"]
    generated = generate_candidate(
        template.read_bytes(), contract.read_bytes(),
        approved_source_sha256=pin, version="1.0", revision="1.0.0",
    )
    assert generated == _candidate("1.0")
    args = [
        sys.executable, "-m", "kordena_fiscal.integrations.erp_sdk_cli",
        "--template", str(template), "--source-contract", str(contract),
        "--approved-source-sha256", pin, "--version", "1.0",
    ]
    result = subprocess.run(args, capture_output=True, check=False, timeout=30)
    assert result.returncode == 0
    assert result.stdout == generated.manifest
    assert generated.sha256.encode() in result.stderr
    assert b"approval=NOT_GRANTED" in result.stderr
    result = subprocess.run(
        args[:-1] + ["unlisted"], capture_output=True, check=False, timeout=30,
    )
    assert result.returncode == 2 and result.stdout == b""


@pytest.mark.parametrize("change", ["source", "pin", "duplicate", "operation", "version"])
def test_template_rejects_unreviewed_contract_and_malformed_declarations(change):
    contract = (CONTRACT / "schemas/erp-facts.schema.json").read_bytes()
    value = copy.deepcopy(FIXTURE)
    pin = _pins()["erp-facts-v1"]
    version = "1.0"
    if change == "source":
        contract += b" "
    elif change == "pin":
        value["connector"]["source_sha256"] = "0" * 64
    elif change == "operation":
        value["connector"]["operations"][0]["protocol"] = "https_json"
    elif change == "version":
        version = "unlisted"
    raw = canonical_erp_json(value)
    if change == "duplicate":
        raw = b'{"fixture_version":"duplicate",' + raw[1:]
    with pytest.raises(ErpRegistryError):
        generate_candidate(
            raw, contract, approved_source_sha256=pin, version=version, revision="1.0.0",
        )
