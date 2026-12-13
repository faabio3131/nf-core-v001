"""Synthetic Omie catalogue contract tests and existing durable ingress."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from kordena_fiscal.connectors.omie_v1_api import (
    OmieReadError,
    detail_request,
    list_request,
    parse_product_page,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.integrations.omie_v1 import (
    OMIE_KEY,
    OMIE_SANDBOX_SHA256,
    OMIE_SOURCE_SHA256,
    OmieReviewRequired,
    OmieSandboxIngress,
    omie_sandbox_registry,
    project_omie_product,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = json.loads((ROOT / "contracts/erp/v1/examples/omie-v1-fixtures.json").read_text())
NOW = datetime(2026, 12, 13, 18, tzinfo=UTC)


def binding():
    return ErpInstallationBinding(
        scope=ExecutionScope(
            tenant_id=f"omie-{uuid4().hex}", unit_id="omie-unit", host_namespace="omie",
            environment=FiscalEnvironment.HOMOLOGATION, correlation_id="omie-synthetic",
        ),
        provider="omie", product="Omie ERP", product_version="v1",
        installation_id="installation-omie", external_account_id="account-omie",
        external_company_id="11222333000181", external_branch_id="branch-omie",
    )


def raw(value):
    return json.dumps(value, separators=(",", ":")).encode()


def test_reviewed_contract_and_fixed_read_requests():
    root = ROOT / "src/kordena_fiscal/integrations/erp_contracts"
    for file, digest in (
        ("omie-v1-reviewed-subset.json", OMIE_SOURCE_SHA256),
        ("omie-v1-sandbox.json", OMIE_SANDBOX_SHA256),
    ):
        assert hashlib.sha256((root / file).read_bytes()).hexdigest() == digest
    descriptor = omie_sandbox_registry().require(OMIE_KEY)
    assert descriptor.engine == "canonical_facts_sandbox"
    assert descriptor.require_operation("read-product").protocol == "in_process"
    with pytest.raises(ErpRegistryError):
        descriptor.require_operation("write-product")
    credentials = {"app_key": "synthetic-key", "app_secret": "synthetic-material"}
    detail = json.loads(detail_request(71, **credentials))
    assert detail == {
        **credentials, "call": "ConsultarProduto", "param": [{"codigo_produto": 71}],
    }
    page = json.loads(list_request(1, 100, **credentials))
    assert page == {
        **credentials, "call": "ListarProdutos", "param": [{
            "pagina": 1, "registros_por_pagina": 100, "apenas_importado_api": "N",
            "filtrar_apenas_omiepdv": "N", "ordem_decrescente": "N",
        }],
    }
    with pytest.raises(OmieReadError):
        list_request(1, 101, **credentials)
    with pytest.raises(OmieReadError, match="credential shape") as error:
        detail_request(71, app_key="synthetic-key", app_secret="private\nmaterial")
    assert "private" not in str(error.value)


def test_product_projection_preserves_provider_id_and_provenance():
    context = binding()
    data = raw(FIXTURES["product"])
    validated = project_omie_product(
        context, data, expected_product_id=71, captured_at=NOW, observed_at=NOW,
        competence="2026-12", request_id="read-1",
    )
    payload = validated.payload()
    assert payload["source"]["external_id"] == "71"
    facts = payload["record"]["facts"]
    assert facts["description"] == "Synthetic & product"
    assert facts["sku"] == "SKU-71"
    assert facts["classification_hints"]["ncm"]["value"] == "95045000"
    assert facts["classification_hints"]["ncm"]["evidence"]["sha256"] == (
        hashlib.sha256(data).hexdigest()
    )
    assert "cfop" not in facts and "valor_unitario" not in facts


@pytest.mark.parametrize("change", [
    {"codigo_produto": 72}, {"codigo_produto": True}, {"codigo": None},
    {"ncm": "000"}, {"inativo": "S"}, {"tipoItem": "09"},
    {"faultstring": "private provider text"},
])
def test_product_invalid_facts_fail_closed(change):
    with pytest.raises(OmieReviewRequired) as error:
        project_omie_product(
            binding(), raw({**FIXTURES["product"], **change}), expected_product_id=71,
            captured_at=NOW, observed_at=NOW, competence="2026-12", request_id="read-1",
        )
    assert "private provider text" not in str(error.value)


@pytest.mark.parametrize("change", [
    {"pagina": 2}, {"registros": 0}, {"total_de_registros": 2},
    {"total_de_paginas": 2}, {"produto_servico_cadastro": []},
    {"produto_servico_cadastro": [{"codigo_produto": True}]},
])
def test_page_rejects_incomplete_or_invalid_metadata(change):
    with pytest.raises(OmieReadError):
        parse_product_page(raw({**FIXTURES["page"], **change}), page=1, limit=100)


def test_page_and_duplicate_json():
    result = parse_product_page(raw(FIXTURES["page"]), page=1, limit=100)
    assert result.ids == (71,) and result.next_page is None and result.total == 1
    with pytest.raises(OmieReadError):
        parse_product_page(b'{"pagina":1,"pagina":2}', page=1, limit=100)


@pytest.fixture(params=["sqlite", "postgres"])
def database(request, tmp_path):
    if request.param == "postgres":
        dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
        if not dsn:
            pytest.skip("real PostgreSQL CI DSN is required")
        db = PostgresFiscalDatabase(dsn)
    else:
        db = SqliteFiscalDatabase(tmp_path / "omie.sqlite3")
    db.initialize()
    try:
        yield db
    finally:
        if request.param == "postgres":
            db.close()


def test_sandbox_product_reuses_durable_ingress_and_scope(database):
    context = binding()
    scope = context.scope
    selected = ErpInstallationSelection(
        binding=context, manifest_sha256=OMIE_SANDBOX_SHA256,
        configuration_profile="omie.v1-internal-sandbox",
        configuration_reference="omie.synthetic", configuration_revision=1,
        enabled_operations=frozenset({"read-product"}), active=True,
    )

    class Authority:
        selection = selected

        def resolve_active(self, _scope):
            return self.selection

    authority = Authority()
    runtime = ErpConnectorRuntime(omie_sandbox_registry(), authority, sandbox_enabled=True)
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"m" * 32},
        ), signing_key_id="test-key",
    )

    class SignatureAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    def adapter():
        ingress = ErpDurableIngress(
            runtime, database, SignatureAuthority(),
            limiter=FixedWindowRateLimiter(max_requests=100, window_seconds=60),
        )
        return OmieSandboxIngress(runtime, ingress, security)

    data = raw(FIXTURES["product"])
    args = (scope, context.installation_id, data)
    kwargs = {
        "expected_product_id": 71, "captured_at": NOW, "observed_at": NOW,
        "competence": "2026-12", "request_id": "read-1",
    }
    first = adapter().receive_product(*args, **kwargs)
    replay = adapter().receive_product(*args, **kwargs)
    assert replay.semantic_replay and replay.delivery_replay
    assert first.outbox_entry_id == replay.outbox_entry_id
    for foreign in (
        replace(scope, tenant_id="foreign-tenant"), replace(scope, unit_id="foreign-unit"),
        replace(scope, host_namespace="foreign-host"),
        replace(scope, environment=FiscalEnvironment.PRODUCTION),
    ):
        with pytest.raises(ErpRegistryError):
            adapter().receive_product(foreign, context.installation_id, data, **kwargs)
    authority.selection = replace(selected, active=False)
    with pytest.raises(ErpRegistryError):
        adapter().receive_product(*args, **kwargs)
