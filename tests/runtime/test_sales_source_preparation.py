"""Real Bridge HTTP, canonical sale preparation, signing and durable source replay."""

# ruff: noqa: F811 -- imported pytest fixtures are requested by name.
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from test_bling_canonical import mapping, preparation_database, signing_material  # noqa: F401
from test_native_sale import _make_sale_setup

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalEnvironment,
    FiscalUnitId,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.sales_preparation import CONTRACT, build_sales_preparation_handler
from kordena_fiscal.security.s2s import (
    CallerIdentity,
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
    WorkloadAuthenticator,
    WorkloadCredentialRecord,
)
from kordena_fiscal.web import create_app
from kordena_fiscal.xml.official_nfe_schema import OfficialNfeEnvelopeValidator

SECRET = "synthetic-" + "s" * 40
HOST = "fm.vendedor-ia"


@pytest.fixture
def sales_setup(preparation_database, mapping, signing_material, tmp_path, monkeypatch):
    db, scope, payload, policies, calls, root = _make_sale_setup(
        preparation_database, mapping, signing_material, tmp_path, monkeypatch,
        state="MG", host_namespace=HOST,
    )
    with db() as uow:
        uow.bindings.add(FiscalAccountBinding(
            binding_id="sales-bridge-binding",
            host_scope=HostScope(HostNamespace(HOST), "commercial-tenant", "commercial-unit"),
            fiscal_account_id=FiscalAccountId("tenant"),
            fiscal_unit_id=FiscalUnitId("unit"),
        ))
        uow.commit()
    body = {
        "contract_version": CONTRACT,
        "source": {
            "tenant_id": "commercial-tenant", "unit_id": "commercial-unit",
            "snapshot_id": "a" * 64, "fingerprint": "b" * 64,
            "amount_minor": 1000, "currency": "BRL",
        },
        "document_kind": "nfce", "issued_at": payload["issued_at"],
        "jurisdiction": {"state_code": "MG", "municipality_ibge_code": "3106200"},
        "policy_sha256": policies["nfce"], "recipient": None,
        "items": payload["items"],
        "payments": [{"method": "pix", "amount": "10.00"}], "change_amount": "0.00",
    }
    return db, scope, body, policies, calls, root


def _client(
    db, *, capability=FiscalCapability.SALE_PREPARE, exact=True, configured=True,
):
    now = datetime.now(UTC)
    identity = CallerIdentity(
        caller_id="synthetic-sales", host_namespace=HostNamespace(HOST),
        capabilities=frozenset({capability}),
        scope_grants=(HostScopeGrant("commercial-tenant", "commercial-unit"),)
        if exact else (HostScopeGrant(),),
        environments=frozenset(FiscalEnvironment),
    )
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="sales-fixture", caller=identity, secret=SECRET,
        valid_from=now - timedelta(days=1), expires_at=now + timedelta(days=1),
    )
    path = CanonicalFiscalOperationPath(
        FiscalApplicationService(db),
        handlers={"prepareSalesSource": build_sales_preparation_handler(db)}
        if configured else {},
    )
    security = CanonicalBridgeSecurityBoundary(
        authenticator=WorkloadAuthenticator((credential,)),
        authorizer=S2SAuthorizer(bindings=path, audit_sink=InMemorySecurityAuditSink()),
    )
    return TestClient(create_app(
        security=security, executor=CanonicalBridgeRequestExecutor(path),
    ), base_url="https://nfcore.test")


def _headers(key="synthetic-sale-1", **overrides):
    return {
        "Authorization": "Bearer " + SECRET,
        "X-FM-Workload-Credential-Id": "sales-fixture",
        "X-FM-Host-Namespace": HOST,
        "X-FM-Tenant-Id": "commercial-tenant",
        "X-FM-Unit-Id": "commercial-unit",
        "X-FM-Environment": "homologation",
        "X-Correlation-Id": "sales-fixture-correlation",
        "Idempotency-Key": key,
        **overrides,
    }


def _post(web, body, key="synthetic-sale-1", **headers):
    return web.post(
        "/v1/sales/preparations", json=body, headers=_headers(key, **headers),
    )


def test_sales_bridge_real_preparation_replay_model_conflict_and_numbering(sales_setup):
    db, scope, body, policies, calls, _root = sales_setup
    web = _client(db)
    first = _post(web, body)
    assert first.status_code == 200, first.text
    receipt = first.json()
    assert receipt == {
        "contract_version": CONTRACT, "source": body["source"],
        "document_kind": "nfce", "document_id": receipt["document_id"],
        "status": "ready_to_transmit", "replay": False,
        "environment": "homologation", "transmitted": False,
    }
    assert first.headers["X-Correlation-Id"] == "sales-fixture-correlation"
    document_id = receipt["document_id"]
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, document_id,
    )
    OfficialNfeEnvelopeValidator()(prepared.signed_xml)
    assert prepared.access_key.value[20:22] == "65"
    assert prepared.access_key.value[25:34] == "000000001"
    assert len(calls) == 1

    again = _post(
        _client(db), body, "second-http-key",
        **{"X-Correlation-Id": "another-correlation"},
    )
    assert again.status_code == 200, again.text
    assert again.json() == receipt | {"replay": True}
    assert len(calls) == 1

    changed = body | {"source": body["source"] | {"fingerprint": "c" * 64}}
    conflict = _post(web, changed, "changed-source")
    assert conflict.status_code == 409, conflict.text
    assert _post(web, body | {
        "document_kind": "nfe", "policy_sha256": policies["nfe"],
    }, "changed-model").status_code == 409
    assert len(calls) == 1

    # The distinct preparation permission cannot dispatch the prepared XML.
    denied = web.post("/v1/issuances", headers=_headers(), json={"document_id": document_id})
    assert denied.status_code == 403
    second = _post(web, body | {"source": body["source"] | {"snapshot_id": "d" * 64}}, "next")
    assert second.status_code == 200, second.text
    second_prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, second.json()["document_id"],
    )
    assert second_prepared.access_key.value[25:34] == "000000002"


def test_sales_bridge_exact_grant_scope_and_runtime_opt_in(sales_setup):
    db, _scope, body, _policies, calls, _root = sales_setup
    assert _post(_client(db, capability=FiscalCapability.ISSUE), body).status_code == 403
    assert _post(_client(db, exact=False), body).status_code == 403
    web = _client(db)
    assert _post(web, body, **{"X-FM-Environment": "production"}).status_code == 403
    assert _post(web, body, **{"X-FM-Tenant-Id": "foreign"}).status_code == 403
    assert _post(web, body | {"source": body["source"] | {"unit_id": "foreign"}}).status_code == 403
    assert _post(_client(db, configured=False), body).status_code == 503
    assert not calls


@pytest.mark.parametrize("mutation", [
    {"document_kind": "nfse"},
    {"change_amount": "1.00"},
    {"payments": [{"method": "cash", "amount": "10.00"}]},
    {"payments": [{"method": "pix", "amount": "9.00"}]},
    {"items": []},
    {"policy_sha256": "0" * 64},
    {"jurisdiction": {"state_code": "SP", "municipality_ibge_code": "3550308"}},
    {"source": {
        "tenant_id": "commercial-tenant", "unit_id": "commercial-unit",
        "snapshot_id": "a" * 64, "fingerprint": "b" * 64,
        "amount_minor": 1000, "currency": "USD",
    }},
])
def test_sales_bridge_invalid_facts_do_not_prepare(sales_setup, mutation):
    db, scope, body, _policies, calls, _root = sales_setup
    result = _post(_client(db), body | mutation)
    assert result.status_code in (400, 409), result.text
    assert calls == []
    with db() as uow:
        assert not uow.archive.list_for_scope(scope)
