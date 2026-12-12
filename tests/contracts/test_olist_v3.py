"""ERP-09 reviewed wire subset, scoped internal facts and no external calls."""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs

import pytest

from kordena_fiscal.connectors import olist_v3_api, olist_v3_oauth
from kordena_fiscal.connectors.olist_v3_api import OlistApiError, OlistV3ReadClient, parse_page
from kordena_fiscal.connectors.olist_v3_oauth import OlistOAuthClient, OlistOAuthError
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding, canonical_erp_json
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.integrations.olist_v3 import (
    OLIST_KEY,
    OLIST_SANDBOX_SHA256,
    OLIST_SOURCE_SHA256,
    OlistReviewRequired,
    OlistSandboxIngress,
    olist_sandbox_registry,
    project_olist_snapshot,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.security.s2s import FixedWindowRateLimiter, InMemoryWebhookKeyRing, WebhookSecurity

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = json.loads(
    (ROOT / "contracts/erp/v1/examples/olist-v3-fixtures.json").read_text(),
)
NOW = datetime(2026, 12, 12, 12, tzinfo=UTC)


def binding():
    return ErpInstallationBinding(
        scope=ExecutionScope(
            tenant_id="tenant-olist", unit_id="unit-olist", host_namespace="olist",
            environment=FiscalEnvironment.HOMOLOGATION, correlation_id="olist-synthetic",
        ),
        provider="olist", product="Olist ERP", product_version="v3",
        installation_id="installation-olist", external_account_id="account-olist",
        external_company_id="11222333000181", external_branch_id="branch-olist",
    )


def raw(name):
    return canonical_erp_json(FIXTURES[name])


def project(kind, source, *, context=None, products=None, request_id="read-1"):
    return project_olist_snapshot(
        context or binding(), kind, source, captured_at=NOW, observed_at=NOW,
        competence="2026-12", request_id=request_id, product_snapshots=products,
    )


def test_reviewed_extract_and_manifest_are_pinned_and_sandbox_only():
    root = ROOT / "src/kordena_fiscal/integrations/erp_contracts"
    assert hashlib.sha256(
        (root / "olist-v3-reviewed-subset.json").read_bytes(),
    ).hexdigest() == OLIST_SOURCE_SHA256
    assert hashlib.sha256(
        (root / "olist-v3-sandbox.json").read_bytes(),
    ).hexdigest() == OLIST_SANDBOX_SHA256
    contract = json.loads((root / "olist-v3-reviewed-subset.json").read_bytes())
    assert contract["raw_openapi_sha256"] is None
    assert len(contract["gaps"]) == 15
    descriptor = olist_sandbox_registry().require(OLIST_KEY)
    assert descriptor.engine == "canonical_facts_sandbox"
    for operation in FIXTURES["unavailable"]:
        with pytest.raises(ErpRegistryError):
            descriptor.require_operation(operation)


@pytest.mark.parametrize("kind", ["company", "partner", "product"])
def test_supported_facts_reuse_canonical_validator(kind):
    output = project(kind, raw(kind))
    assert output.record_kind == kind
    assert output.source_sha256 == hashlib.sha256(raw(kind)).hexdigest()


def test_sale_uses_enriched_product_and_reconciles_all_totals():
    output = project("sale", raw("order"), products={71: raw("product")})
    facts = output.payload()["record"]["facts"]
    assert facts["totals"] == {
        "items_minor": 2500, "freight_minor": 300, "discount_minor": 100,
        "other_minor": 200, "total_minor": 2900,
    }
    assert facts["lines"][0]["unit"] == "UN"
    assert facts["lines"][0]["classification_hints"]["ncm"]["evidence"]["sha256"] == (
        hashlib.sha256(raw("product")).hexdigest()
    )
    assert "cfop" not in facts["lines"][0]["classification_hints"]


@pytest.mark.parametrize("changes", [
    {"valorFrete": None}, {"valorTotalPedido": "30.00"},
    {"valorOutrasDespesas": "0.001"}, {"data": "2026-11-01"},
    {"pagamento": {"parcelas": [{"valor": "29.00"}]}},
    {"idNotaFiscal": 123}, {"intermediador": {"id": 2}},
])
def test_sale_fails_closed_on_unproven_or_inconsistent_facts(changes):
    with pytest.raises(OlistReviewRequired):
        project(
            "sale", canonical_erp_json({**FIXTURES["order"], **changes}),
            products={71: raw("product")},
        )


def test_missing_product_and_scope_fail_closed():
    with pytest.raises(OlistReviewRequired):
        project("sale", raw("order"))
    with pytest.raises(OlistReviewRequired):
        project("company", raw("company"), context=replace(
            binding(), external_company_id="12345678000195",
        ))
    with pytest.raises(OlistReviewRequired):
        project("product", raw("product"), context=replace(
            binding(), scope=replace(binding().scope, environment=FiscalEnvironment.PRODUCTION),
        ))


def test_read_client_fixed_origin_identity_and_bounded_page(monkeypatch):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200
    response.read.side_effect = [raw("company"), raw("order"), raw("page")]
    factory = Mock(return_value=connection)
    monkeypatch.setattr(olist_v3_api, "HTTPSConnection", factory)
    client = OlistV3ReadClient()
    assert client.company("synthetic-access", expected_cnpj="11222333000181") == raw("company")
    assert client.detail("order", 91, "synthetic-access") == raw("order")
    assert client.page("order", "synthetic-access", limit=1, offset=0).next_offset == 1
    assert factory.call_args.args == ("api.tiny.com.br",)
    assert [call.args[:2] for call in connection.request.call_args_list] == [
        ("GET", "/public-api/v3/info"), ("GET", "/public-api/v3/pedidos/91"),
        ("GET", "/public-api/v3/pedidos?limit=1&offset=0"),
    ]
    with pytest.raises(OlistApiError):
        client.detail("https://invalid.example", 91, "synthetic-access")
    assert connection.request.call_count == 3


@pytest.mark.parametrize("status,retryable", [(401, False), (429, True), (503, True), (302, False)])
def test_api_errors_redacted_and_no_auto_retry(monkeypatch, status, retryable):
    connection = Mock()
    connection.getresponse.return_value.status = status
    monkeypatch.setattr(olist_v3_api, "HTTPSConnection", Mock(return_value=connection))
    with pytest.raises(OlistApiError) as error:
        OlistV3ReadClient().detail("product", 71, "synthetic-access")
    assert error.value.retryable is retryable
    assert "synthetic-access" not in str(error.value)
    assert connection.request.call_count == 1


@pytest.mark.parametrize("value", [
    b'{"itens":[{"id":1}],"paginacao":{"limit":2,"offset":0,"total":3}}',
    b'{"itens":[{"id":1},{"id":1}],"paginacao":{"limit":2,"offset":0,"total":2}}',
    b'{"itens":[],"paginacao":{"limit":2,"offset":1,"total":2}}',
    b'{"itens":[],"itens":[],"paginacao":{"limit":2,"offset":0,"total":0}}',
])
def test_page_does_not_advance_over_ambiguous_data(value):
    with pytest.raises(OlistApiError):
        parse_page(value, limit=2, offset=0)


def test_oauth_fixed_form_and_redacted_token(monkeypatch):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200
    response.read.return_value = canonical_erp_json({
        "access_token": "synthetic-access", "refresh_token": "synthetic-refresh",
        "token_type": "Bearer", "expires_in": 14400, "scope": "openid",
    })
    factory = Mock(return_value=connection)
    monkeypatch.setattr(olist_v3_oauth, "HTTPSConnection", factory)
    client = OlistOAuthClient(
        client_id="synthetic-client", client_secret="synthetic-secret",
        redirect_uri="https://nfcore.test/oauth/callback",
    )
    assert "state=" + "a" * 64 in client.authorization_url("a" * 64)
    tokens = client.exchange("synthetic-code", now=NOW)
    assert "synthetic-access" not in repr(tokens)
    assert factory.call_args.args == ("accounts.tiny.com.br",)
    assert connection.request.call_args.args == (
        "POST", "/realms/tiny/protocol/openid-connect/token",
    )
    form = parse_qs(connection.request.call_args.kwargs["body"])
    assert form["grant_type"] == ["authorization_code"]
    assert form["redirect_uri"] == ["https://nfcore.test/oauth/callback"]
    client.refresh(tokens.refresh_token, now=NOW)
    assert parse_qs(connection.request.call_args.kwargs["body"])["grant_type"] == ["refresh_token"]
    connection.getresponse.side_effect = TimeoutError("synthetic-secret")
    with pytest.raises(OlistOAuthError) as error:
        client.refresh(tokens.refresh_token, now=NOW)
    assert error.value.needs_reauth and not error.value.retryable
    assert "synthetic-secret" not in str(error.value)


def test_real_durable_sandbox_ingress_reuses_inbox_outbox_and_replay(tmp_path):
    context = binding()
    scope = context.scope
    selected = ErpInstallationSelection(
        binding=context, manifest_sha256=OLIST_SANDBOX_SHA256,
        configuration_profile="olist.v3-internal-sandbox",
        configuration_reference="olist.synthetic", configuration_revision=1,
        enabled_operations=frozenset({"read-sale"}), active=True,
    )

    class Authority:
        def resolve_active(self, scope):
            return self.selection

    authority = Authority()
    authority.selection = selected
    runtime = ErpConnectorRuntime(olist_sandbox_registry(), authority, sandbox_enabled=True)
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"s" * 32},
        ), signing_key_id="test-key",
    )

    class SignatureAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    db = SqliteFiscalDatabase(tmp_path / "olist.sqlite3")
    db.initialize()

    def adapter(database):
        ingress = ErpDurableIngress(
            runtime, database, SignatureAuthority(),
            limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
        )
        return OlistSandboxIngress(runtime, ingress, security)

    kwargs = {
        "captured_at": NOW, "observed_at": NOW, "competence": "2026-12",
        "request_id": "read-1", "product_snapshots": {71: raw("product")},
    }
    first = adapter(db).receive(scope, context.installation_id, "sale", raw("order"), **kwargs)
    restarted = adapter(SqliteFiscalDatabase(db.path))
    second = restarted.receive(scope, context.installation_id, "sale", raw("order"), **kwargs)
    assert second.delivery_replay and second.semantic_replay
    assert first.outbox_entry_id == second.outbox_entry_id
    with db.unit_of_work() as uow:
        assert uow.inbox.get(first.semantic_entry_id) is not None
        assert uow.outbox.get(first.outbox_entry_id) is not None
    with pytest.raises(ErpRegistryError):
        restarted.receive(
            replace(scope, tenant_id="other-tenant"),
            context.installation_id, "sale", raw("order"), **kwargs,
        )
    authority.selection = replace(selected, active=False)
    with pytest.raises(ErpRegistryError):
        restarted.receive(scope, context.installation_id, "sale", raw("order"), **kwargs)
