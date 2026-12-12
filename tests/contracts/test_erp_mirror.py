"""Archived fiscal result delivery: explicit capability, evidence and retry."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.contingency.outbox import FiscalOutboxStatus, FiscalRetryPolicy
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
)
from kordena_fiscal.integrations.erp_mirror import (
    PROJECTION_MEDIA_TYPE,
    ErpMirrorError,
    ErpMirrorGrant,
    ErpMirrorService,
    build_erp_mirror_worker,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.integrations.erp_sdk_sandbox import FixtureMirrorTransport
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase

ROOT = Path(__file__).resolve().parents[2] / "contracts" / "erp" / "v1"
MANIFEST = json.loads((ROOT / "examples" / "connector-manifests.json").read_text())[
    "manifests"
][0]
FIXTURE = next(
    x for x in json.loads((ROOT / "examples" / "wire-fixtures.json").read_text())["envelopes"]
    if x["record"]["kind"] == "fiscal_result"
)
NOW = datetime(2026, 12, 1, 12, 5, tzinfo=UTC)
TAX_FIELDS = frozenset({
    "cBenef", "vICMSDeson_minor", "ibs_minor", "cbs_minor", "ibs_cbs_base_minor",
    "cst_ibs_cbs", "cClassTrib",
})


class Authority:
    def __init__(self, selected):
        self.selected = selected
        self.grant = None

    def resolve_active(self, scope):
        return self.selected

    def current(self, resolved, document_id):
        return self.grant


class Transport:
    def __init__(self):
        self.values = {}
        self.publish_count = 0
        self.read_count = 0
        self.timeout_after_publish = False
        self.unavailable = False

    def transport(self, resolved, grant):
        return self

    def read_digest(self, key):
        self.read_count += 1
        if self.unavailable:
            raise TimeoutError("private destination secret")
        return self.values.get(key)

    def publish_once(self, key, payload, digest):
        assert hashlib.sha256(payload).hexdigest() == digest
        if key in self.values:
            assert self.values[key] == digest
            return
        self.publish_count += 1
        self.values[key] = digest
        if self.timeout_after_publish:
            raise TimeoutError("private destination acknowledgement lost")


def _reference(entry):
    return {
        "reference": entry.entry_id, "sha256": entry.content_sha256,
        "media_type": entry.media_type, "size_bytes": len(entry.content),
    }


def _archive(scope, doc, kind, content, media):
    return FiscalArchiveEntry.build(
        scope=scope, document_reference=doc, kind=kind, content=content,
        media_type=media, archived_at=NOW, retention=RetentionPolicyMetadata("synthetic", 1),
    )


def _setup(tmp_path, *, database=None, unique_tenant=False, mutate=None):
    manifest = copy.deepcopy(MANIFEST)
    manifest["operations"].append({
        "operation_id": "mirror", "capability": "fiscal_result.mirror",
        "protocol": "in_process", "delivery_mode": "event",
        "schema_ref": "nfcore.erp-facts/v1#outbound", "record_kinds": ["fiscal_result"],
    })
    raw_manifest = canonical_erp_json(manifest)
    digest = hashlib.sha256(raw_manifest).hexdigest()
    registry = ErpConnectorRegistry(
        [(raw_manifest, digest)],
        approved_source_contracts={
            "erp-facts-v1": hashlib.sha256(
                (ROOT / "schemas" / "erp-facts.schema.json").read_bytes(),
            ).hexdigest(),
        },
    )
    scope = ExecutionScope(
        host_namespace="synthetic-erp",
        tenant_id=f"mirror-{uuid4().hex}" if unique_tenant else "synthetic-tenant",
        unit_id="synthetic-unit", environment=FiscalEnvironment.HOMOLOGATION,
        correlation_id="correlation-1",
    )
    binding = ErpInstallationBinding(
        scope=scope, provider=manifest["provider"], product=manifest["product"],
        product_version=manifest["product_version"], installation_id="installation-1",
        external_account_id="account-1", external_company_id="company-1",
        external_branch_id="branch-1",
    )
    selection = ErpInstallationSelection(
        binding=binding, manifest_sha256=digest,
        configuration_profile=manifest["configuration_profile"],
        configuration_reference="cfg.mirror.1", configuration_revision=1,
        enabled_operations=frozenset({"mirror", "purchase-read"}), active=True,
    )
    authority = Authority(selection)
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
    db = database if database is not None else SqliteFiscalDatabase(tmp_path / "mirror.sqlite3")
    db.initialize()
    wire = copy.deepcopy(FIXTURE)
    wire["scope"] = binding.scope_claims()
    wire["source"].update(binding.source_claims())
    facts = wire["record"]["facts"]
    doc = facts["document_id"]
    xml = _archive(scope, doc, FiscalArchiveKind.AUTHORIZED_XML, b"<synthetic/>", "application/xml")
    review = _archive(scope, doc, FiscalArchiveKind.OTHER, b"synthetic review", "text/plain")
    facts["archive_reference"] = _reference(xml)
    facts["review_reference"] = _reference(review)
    for line in facts["tax_lines"]:
        line["evidence"] = _reference(xml)
    if mutate is not None:
        mutate(wire)
    wire["facts_sha256"] = erp_facts_digest(wire["record"])
    projection = _archive(
        scope, doc, FiscalArchiveKind.OTHER, canonical_erp_json(wire), PROJECTION_MEDIA_TYPE,
    )
    with db.unit_of_work() as uow:
        for entry in (xml, review, projection):
            uow.archive.append(entry)
        uow.commit()
    authority.grant = ErpMirrorGrant(
        selection, "mirror", doc, facts["result_reference"],
        projection.entry_id, xml.entry_id, TAX_FIELDS, True, review.content_sha256,
    )
    return ErpMirrorService(runtime, db, authority), runtime, authority, db, binding, doc


def _enqueue(service, binding, doc):
    return service.enqueue(
        binding.scope, binding.installation_id, "mirror", doc, now=NOW,
    )


def _journey(service, authority, db, binding, doc):
    first = _enqueue(service, binding, doc)
    replay = _enqueue(service, binding, doc)
    assert replay.replay and replay.entry.entry_id == first.entry.entry_id
    transport = Transport()
    transport.timeout_after_publish = True
    now = NOW
    worker = build_erp_mirror_worker(
        service, db, transport, binding.scope, lambda: now,
        retry_policy=FiscalRetryPolicy(max_attempts=3, initial_delay_seconds=3),
    )
    lost = worker.run_once(now=now)[0]
    assert lost.status is FiscalOutboxStatus.RETRY_WAIT
    assert transport.publish_count == 1
    assert "private" not in (lost.last_error or "")
    now += timedelta(seconds=3)
    recovered = worker.run_once(now=now)[0]
    assert recovered.status is FiscalOutboxStatus.SUCCEEDED
    assert recovered.attempt_count == 2
    assert transport.publish_count == 1
    assert transport.read_count == 2
    assert worker.run_once(now=now) == ()
    assert _enqueue(service, binding, doc).replay
    return recovered


def test_mirror_lost_ack_reconciles_without_duplicate(tmp_path):
    service, _, authority, db, binding, doc = _setup(tmp_path)
    recovered = _journey(service, authority, db, binding, doc)
    with SqliteFiscalDatabase(db.path).unit_of_work() as uow:
        assert uow.outbox.get(recovered.entry_id) == recovered


def test_mirror_conflicting_destination_never_overwrites(tmp_path):
    service, _, _, db, binding, doc = _setup(tmp_path)
    job = _enqueue(service, binding, doc).entry
    transport = Transport()
    transport.values[job.deduplication_key] = "0" * 64
    result = build_erp_mirror_worker(
        service, db, transport, binding.scope, lambda: NOW,
    ).run_once(now=NOW)[0]
    assert result.status is FiscalOutboxStatus.DEAD_LETTER
    assert transport.publish_count == 0
    assert transport.values[job.deduplication_key] == "0" * 64


@pytest.mark.parametrize("field", ["allowed_tax_fields", "allow_review_reference", "projection"])
def test_undeclared_fields_or_unapproved_projection_rejected(tmp_path, field):
    service, _, authority, _, binding, doc = _setup(tmp_path)
    if field == "allowed_tax_fields":
        authority.grant = replace(authority.grant, allowed_tax_fields=frozenset({"cBenef"}))
    elif field == "allow_review_reference":
        authority.grant = replace(authority.grant, allow_review_reference=False)
    else:
        authority.grant = replace(authority.grant, projection_entry_id="0" * 64)
    with pytest.raises(ErpMirrorError):
        _enqueue(service, binding, doc)


@pytest.mark.parametrize("field", ["size_bytes", "media_type", "reference"])
def test_mirror_checks_evidence_content_not_only_reference_hash(tmp_path, field):
    def mutate(wire):
        evidence = wire["record"]["facts"]["tax_lines"][0]["evidence"]
        evidence[field] = {
            "size_bytes": 1, "media_type": "text/plain", "reference": "foreign-reference",
        }[field]

    service, _, _, _, binding, doc = _setup(tmp_path, mutate=mutate)
    with pytest.raises(ErpMirrorError):
        _enqueue(service, binding, doc)


def test_revoked_mirror_before_dispatch_never_calls_transport(tmp_path):
    service, _, authority, db, binding, doc = _setup(tmp_path)
    _enqueue(service, binding, doc)
    authority.selected = replace(authority.selected, active=False)
    transport = Transport()
    outcome = build_erp_mirror_worker(
        service, db, transport, binding.scope, lambda: NOW,
    ).run_once(now=NOW)[0]
    assert outcome.status is FiscalOutboxStatus.DEAD_LETTER
    assert transport.publish_count == transport.read_count == 0


def test_mirror_does_not_accept_ingress_capability_or_production(tmp_path):
    service, runtime, _, _, binding, doc = _setup(tmp_path)
    with pytest.raises(ErpRegistryError):
        service.enqueue(
            binding.scope, binding.installation_id, "purchase-read", doc, now=NOW,
        )
    with pytest.raises(ErpRegistryError):
        runtime.resolve_facts(binding.scope, binding.installation_id, "mirror")
    with pytest.raises(ErpRegistryError):
        service.enqueue(
            replace(binding.scope, environment=FiscalEnvironment.PRODUCTION),
            binding.installation_id, "mirror", doc, now=NOW,
        )


def test_mirror_real_postgresql(tmp_path):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    db = PostgresFiscalDatabase(dsn)
    try:
        service, _, authority, _, binding, doc = _setup(
            tmp_path, database=db, unique_tenant=True,
        )
        _journey(service, authority, db, binding, doc)
    finally:
        db.close()


def _sdk_mirror_journey(service, runtime, authority, db, binding, doc):
    job = _enqueue(service, binding, doc).entry
    resolved = runtime.resolve_mirror(binding.scope, binding.installation_id, "mirror")
    grant = authority.grant
    with db.unit_of_work() as uow:
        projection = uow.archive.get(grant.projection_entry_id)
        assert projection is not None
        digest = projection.content_sha256
    transport = FixtureMirrorTransport(
        resolved, grant, key=job.deduplication_key, expected_digest=digest,
        lose_ack_once=True,
    )
    assert transport.transport(resolved, replace(grant, result_reference="other")) is None
    assert transport.transport(
        replace(resolved, selection=replace(resolved.selection, active=False)), grant,
    ) is None
    with pytest.raises(ErpRegistryError):
        transport.read_digest("0" * 64)
    with pytest.raises(ErpRegistryError):
        transport.publish_once(job.deduplication_key, b"unapproved", digest)
    now = NOW
    worker = build_erp_mirror_worker(
        service, db, transport, binding.scope, lambda: now,
        retry_policy=FiscalRetryPolicy(max_attempts=3, initial_delay_seconds=3),
    )
    lost = worker.run_once(now=now)[0]
    assert lost.status is FiscalOutboxStatus.RETRY_WAIT
    assert transport.publish_count == 1
    now += timedelta(seconds=3)
    confirmed = worker.run_once(now=now)[0]
    assert confirmed.status is FiscalOutboxStatus.SUCCEEDED
    assert confirmed.attempt_count == 2
    assert transport.read_digest(job.deduplication_key) == digest
    assert transport.publish_count == 1
    assert worker.run_once(now=now) == ()
    assert _enqueue(service, binding, doc).replay


def test_sdk_mirror_transport_sqlite(tmp_path):
    _sdk_mirror_journey(*_setup(tmp_path))


def test_sdk_mirror_transport_postgresql(tmp_path):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    db = PostgresFiscalDatabase(dsn)
    try:
        _sdk_mirror_journey(*_setup(tmp_path, database=db, unique_tenant=True))
    finally:
        db.close()
