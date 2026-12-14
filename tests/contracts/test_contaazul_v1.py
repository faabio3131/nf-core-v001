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
    SourceProof,
    project,
    reconcile_catalogue,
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
    "id": PID,
    "status": "ATIVO",
    "nome": "Teste",
    "codigo_sku": "SKU1",
    "fiscal": {"unidade_medida": {"descricao": "UN"}, "ncm": {"codigo": "12345678"}},
}
RAW = json.dumps(PRODUCT).encode()
META = {
    "captured_at": NOW,
    "observed_at": NOW,
    "competence": "2026-12",
    "request_id": "read-1",
    "resource_id": PID,
}


def binding():
    return ErpInstallationBinding(
        scope=ExecutionScope(
            tenant_id="tenant-contaazul",
            unit_id="unit-contaazul",
            host_namespace="contaazul",
            environment=FiscalEnvironment.HOMOLOGATION,
            correlation_id="contaazul-synthetic",
        ),
        provider="contaazul",
        product="Conta Azul",
        product_version="v1",
        installation_id="installation-contaazul",
        external_account_id="account-contaazul",
        external_company_id="11222333000181",
        external_branch_id="branch-contaazul",
    )


@pytest.mark.parametrize(
    "bad",
    [
        b'{"id":1,"id":2}',
        b'{"x":NaN}',
        b"[]",
        b"\xff",
        b"x" * 524289,
        *(
            json.dumps({**PRODUCT, **change}).encode()
            for change in [
                {"status": "INATIVO"},
                {"id": str(uuid4())},
                {"codigo_sku": ""},
                {"fiscal": {**PRODUCT["fiscal"], "ncm": {"codigo": 12345678}}},
                {"fiscal": {}},
            ]
        ),
    ],
)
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


@pytest.mark.parametrize("kind", ["product", "partner", "sale", "payment"])
def test_ingress_and_replay(database, kind):
    context = binding()
    context = replace(context, scope=replace(context.scope, tenant_id=f"ca-{uuid4().hex}"))
    raw, meta = RAW, META
    if kind != "product":
        data, proof = facts(kind)
        raw = packet(data)
        meta = {**META, "resource_id": proof.resource_id, "proof": replace(proof, binding=context)}
    scope = context.scope
    selected = ErpInstallationSelection(
        binding=context,
        manifest_sha256=MANIFEST,
        configuration_profile="contaazul.v1-internal-sandbox",
        configuration_reference="contaazul.synthetic",
        configuration_revision=1,
        enabled_operations=frozenset({"read-" + kind}),
        active=True,
    )

    class Authority:
        def resolve_active(self, scope):
            return self.selection

    authority = Authority()
    authority.selection = selected
    runtime = ErpConnectorRuntime(sandbox_registry(), authority, sandbox_enabled=True)
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key",
            keys={"test-key": b"s" * 32},
        ),
        signing_key_id="test-key",
    )

    class SignatureAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    db = database
    ingress = ErpDurableIngress(
        runtime,
        db,
        SignatureAuthority(),
        limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
    )
    adapter = SandboxIngress(runtime, ingress, security)
    first = adapter.receive(scope, context.installation_id, raw, **meta)
    second = adapter.receive(scope, context.installation_id, raw, **meta)
    assert second.delivery_replay and second.semantic_replay
    assert first.outbox_entry_id == second.outbox_entry_id
    with db.unit_of_work() as uow:
        assert uow.inbox.get(first.semantic_entry_id) is not None
        assert uow.outbox.get(first.outbox_entry_id) is not None
    for change in [
        {"tenant_id": "other"},
        {"unit_id": "other"},
        {"host_namespace": "other"},
        {"environment": FiscalEnvironment.PRODUCTION},
    ]:
        with pytest.raises(ErpRegistryError):
            adapter.receive(replace(scope, **change), context.installation_id, raw, **meta)
    with pytest.raises(ErpRegistryError):
        adapter.receive(scope, "other-install", raw, **meta)
    authority.selection = replace(selected, active=False)
    with pytest.raises(ErpRegistryError):
        adapter.receive(scope, context.installation_id, raw, **meta)


CLIENT = "f19fbcaf-1584-4017-bfc8-2ea5b706e140"
ORDER = "4b7ad73b-50cf-466d-9d7c-2331c6207e66"
EVENT = "386cefba-cd56-49b8-91ef-eac3209dee0f"
PARCEL = "450cb2f1-4445-4bf2-bded-65e30ab5eae5"
PERSON = {
    "ativo": True,
    "id": CLIENT,
    "nome": "Empresa Sintética",
    "perfis": [{"tipo_perfil": "Cliente"}],
    "documento": "11222333000181",
    "tipo_pessoa": "JURIDICA",
}
ORDER_DATA = {
    "cliente": {"uuid": CLIENT},
    "evento_financeiro": {"id": EVENT},
    "venda": {
        "id": ORDER,
        "id_cliente": CLIENT,
        "tipo_negociacao": "VENDA",
        "status": "EM_ANDAMENTO",
        "situacao": {"nome": "FATURADO"},
        "tipo_pendencia": {"nome": "NENHUMA"},
        "data_compromisso": "2026-12-14",
        "composicao_valor": {
            "valor_bruto": 21,
            "frete": 0,
            "desconto": 1,
            "seguro": 0,
            "despesas_incidentais": 0,
            "impostos": 0,
            "impostos_deduzidos": 0,
            "valor_liquido": 20,
        },
    },
}
ITEMS = {
    "itens_totais": 1,
    "itens": [
        {
            "id": "792eaeff-3654-484c-833a-6d12713ef62c",
            "id_item": PID,
            "tipo": "PRODUTO",
            "quantidade": 2,
            "valor": 10.50,
        }
    ],
}
PAY = {
    "id": PARCEL,
    "status": "QUITADO",
    "conciliado": True,
    "valor_pago": 20,
    "nao_pago": 0,
    "evento": {"id": EVENT, "tipo": "RECEITA", "referencia": {"origem": "VENDA", "id": ORDER}},
    "baixas": [
        {
            "id": "63a47071-5199-4b6d-b352-17da2def287c",
            "tipo_evento_financeiro": "RECEITA",
            "id_parcela": PARCEL,
            "data_pagamento": "2026-12-14",
            "metodo_pagamento": "PIX",
        }
    ],
}


def packet(value):
    return json.dumps(value).encode()


def facts(kind):
    if kind == "partner":
        return PERSON, SourceProof(binding(), kind, CLIENT)
    if kind == "sale":
        return ORDER_DATA, SourceProof(binding(), kind, ORDER, "BRL", packet(ITEMS), (RAW,))
    return PAY, SourceProof(
        binding(), kind, PARCEL, "BRL", order=packet(ORDER_DATA), settled_at=NOW
    )


@pytest.mark.parametrize("kind", ["partner", "sale", "payment"])
def test_business_facts(kind):
    value, proof = facts(kind)
    args = {**META, "resource_id": proof.resource_id}
    envelope = project(binding(), packet(value), proof=proof, **args)
    record = json.loads(envelope.canonical_bytes)["record"]
    assert record["kind"] == kind
    if kind == "sale":
        assert record["facts"]["totals"]["total_minor"] == 2000
    if kind == "payment":
        assert record["facts"]["order_external_id"] == ORDER
    with pytest.raises(ReviewRequired):
        project(binding(), packet(value), proof=replace(proof, resource_id=PID), **args)
    with pytest.raises(ReviewRequired):
        project(
            binding(),
            packet(value),
            proof=replace(proof, binding=replace(binding(), installation_id="other")),
            **args,
        )


@pytest.mark.parametrize(
    ("kind", "change"),
    [
        ("partner", {"ativo": False}),
        ("partner", {"perfis": []}),
        ("partner", {"tipo_pessoa": "FISICA"}),
        ("sale", {"cliente": {"uuid": PID}}),
        ("sale", {"venda": {**ORDER_DATA["venda"], "status": "CANCELADO"}}),
        ("payment", {"status": "PENDENTE"}),
        ("payment", {"conciliado": False}),
        ("payment", {"baixas": []}),
        ("payment", {"valor_pago": 21}),
        ("payment", {"evento": {}}),
    ],
)
def test_business_denials(kind, change):
    value, proof = facts(kind)
    with pytest.raises(ReviewRequired):
        project(
            binding(),
            packet({**value, **change}),
            proof=proof,
            **{**META, "resource_id": proof.resource_id},
        )


@pytest.mark.parametrize(
    "change",
    [
        {"currency": None},
        {"products": ()},
        {"items": packet({**ITEMS, "itens_totais": 2})},
        {"items": packet({**ITEMS, "itens": [{**ITEMS["itens"][0], "valor": False}]})},
    ],
)
def test_sale_evidence(change):
    value, proof = facts("sale")
    with pytest.raises(ReviewRequired):
        project(
            binding(),
            packet(value),
            proof=replace(proof, **change),
            **{**META, "resource_id": ORDER},
        )


def test_catalogue_two_scans_and_ambiguous_windows():
    first = packet({"totalItems": 2, "items": [{"id": PID}]})
    second = packet({"totalItems": 2, "items": [{"id": CLIENT}]})
    pages = first, second
    assert reconcile_catalogue(binding(), pages, pages, page_size=1) == (PID, CLIENT)
    for other in [
        (first,),
        (first, first),
        (second, first),
        (),
        (first, packet({"totalItems": 3})),
    ]:
        with pytest.raises(ReviewRequired):
            reconcile_catalogue(binding(), pages, other, page_size=1)
