"""Conta Azul v1 internal certification. Only synthetic catalog records."""
from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.contaazul_v1 import (
    MANIFEST,
    ReviewRequired,
    SandboxIngress,
    project,
    sandbox_registry,
)
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
)


NOW = datetime(2026, 12, 14, 12, tzinfo=UTC)
PID = "4e036aa9-09d1-41a2-a42f-ce935aeb7ed2"
PRODUCT = {
    "id": PID, "status": "ATIVO", "nome": "Teste", "codigo_sku": "SKU1",
    "fiscal": {"unidade_medida": {"descricao": "UN"}, "ncm": {"codigo": "12345678"}},
}
RAW = json.dumps(PRODUCT).encode()
META = {
    "captured_at": NOW, "observed_at": NOW, "competence": "2026-12",
    "request_id": "read-1", "product_id": PID,
}


def binding():
    return ErpInstallationBinding(
        scope=ExecutionScope(
            tenant_id="tenant-contaazul", unit_id="unit-contaazul", host_namespace="contaazul",
            environment=FiscalEnvironment.HOMOLOGATION, correlation_id="contaazul-synthetic",
        ),
        provider="contaazul", product="Conta Azul", product_version="v1",
        installation_id="installation-contaazul", external_account_id="account-contaazul",
        external_company_id="11222333000181", external_branch_id="branch-contaazul",
    )


@pytest.mark.parametrize("bad", [
    b'{"id":1,"id":2}', b'{"x":NaN}', b"[]", b"\xff", b"x" * 524289,
    *(json.dumps({**PRODUCT, **change}).encode() for change in [
        {"status": "INATIVO"}, {"id": str(uuid4())}, {"codigo_sku": ""},
        {"fiscal": {**PRODUCT["fiscal"], "ncm": {"codigo": 12345678}}},
        {"fiscal": {}},
    ]),
])
def test_reject_ambiguous_records(bad):
    with pytest.raises(ReviewRequired):
        project(binding(), bad, **META)


@pytest.fixture(params=["sqlite", "postgres"])
def database(request, tmp_path):
    if request.param == "postgres":
        dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
        if not dsn:
            pytest.skip("real PostgreSQL CI DSN is required")
        db = PostgresFiscalDatabase(dsn)
    else:
        db = SqliteFiscalDatabase(tmp_path / "contaazul-pages.sqlite3")
    db.initialize()
    try:
        yield db
    finally:
        if request.param == "postgres":
            db.close()


def test_ingress_and_replay(database):
    context = binding()
    context = replace(context, scope=replace(context.scope, tenant_id=f"ca-{uuid4().hex}"))
    scope = context.scope
    selected = ErpInstallationSelection(
        binding=context, manifest_sha256=MANIFEST,
        configuration_profile="contaazul.v1-internal-sandbox",
        configuration_reference="contaazul.synthetic", configuration_revision=1,
        enabled_operations=frozenset({"read-product"}), active=True,
    )

    class Authority:
        def resolve_active(self, scope):
            return self.selection

    authority = Authority()
    authority.selection = selected
    runtime = ErpConnectorRuntime(sandbox_registry(), authority, sandbox_enabled=True)
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"s" * 32},
        ), signing_key_id="test-key",
    )

    class SignatureAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    db = database
    ingress = ErpDurableIngress(
        runtime, db, SignatureAuthority(),
        limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
    )
    adapter = SandboxIngress(runtime, ingress, security)
    first = adapter.receive(scope, context.installation_id, RAW, **META)
    second = adapter.receive(scope, context.installation_id, RAW, **META)
    assert second.delivery_replay and second.semantic_replay
    assert first.outbox_entry_id == second.outbox_entry_id
    with db.unit_of_work() as uow:
        assert uow.inbox.get(first.semantic_entry_id) is not None
        assert uow.outbox.get(first.outbox_entry_id) is not None
    for change in [
        {"tenant_id": "other"}, {"unit_id": "other"}, {"host_namespace": "other"},
        {"environment": FiscalEnvironment.PRODUCTION},
    ]:
        with pytest.raises(ErpRegistryError):
            adapter.receive(replace(scope, **change), context.installation_id, RAW, **META)
    with pytest.raises(ErpRegistryError):
        adapter.receive(scope, "other-install", RAW, **META)
    authority.selection = replace(selected, active=False)
    with pytest.raises(ErpRegistryError):
        adapter.receive(scope, context.installation_id, RAW, **META)
