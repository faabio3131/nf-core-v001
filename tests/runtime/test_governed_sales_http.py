"""HTTP integration against real scoped persistence, review and signed preparation."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from test_bling_canonical import mapping as _mapping
from test_bling_canonical import preparation_database as _preparation_database
from test_bling_canonical import signing_material as _signing_material
from test_sales_source_preparation import HOST, SECRET, _headers
from test_sales_source_preparation import sales_setup as _sales_setup

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.control_plane.commercial import (
    ConfiguredFiscalOperation,
    ProviderBinding,
    UnitModuleBinding,
)
from kordena_fiscal.domain import FiscalDocumentKind, FiscalEnvironment, HostNamespace
from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode, FiscalGatewayClient
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.operations import FakeFiscalOperationsGateway, FiscalOperationsClient
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.governed_sales_bridge import build_governed_handlers
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.native_sale_policy import sale_policy_key
from kordena_fiscal.runtime.provider_operation_wiring import build_provider_operation_handlers
from kordena_fiscal.runtime.sales_governance import CONTRACT, MODULE_ID
from kordena_fiscal.runtime.sales_preparation import build_sales_preparation_handler
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    HumanIdentityService,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.security.human_mfa import HumanMfaService, InMemoryHumanMfaStore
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
from kordena_fiscal.web.fiscal_registry import create_fiscal_registry_router
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE
from kordena_fiscal.xml.official_nfe_schema import OfficialNfeEnvelopeValidator

mapping = _mapping
preparation_database = _preparation_database
signing_material = _signing_material
sales_setup = _sales_setup

KEY = bytes(range(32))
QUERY = "/v1/fiscal-registry/records/query"
PROPOSE = "/v1/fiscal-registry/records/proposals"
PREPARE = "/v1/sales/governed-preparations"
ADMIN = "/v1/portal/fiscal-registry/"
RECIPIENT = {
    "document": "52998224725", "name": "Synthetic Person", "street": "Rua Sintetica",
    "number": "1", "district": "Centro", "municipality_name": "Belo Horizonte",
    "municipality_ibge_code": "3106200", "state": "MG", "postal_code": "30140071",
    "ie_indicator": 9, "final_consumer": True,
}
SERVICE = {
    "state_code": "MG", "municipality_ibge_code": "3106200",
    "municipal_service_code": "0101", "description": "Synthetic service",
    "source_normative": "urn:synthetic:service", "rule_version": 1, "iss_withheld": False,
}


def command(kind, external_id, data, *, action="propose", expected=0, expiry=None):
    return {
        "contract_version": CONTRACT, "kind": kind, "external_id": external_id,
        "expected_version": expected, "action": action, "data": data,
        "evidence": None if action == "propose" else "synthetic-review",
        "expires_at": expiry or (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    }


def ref(receipt):
    return {k: receipt[k] for k in ("external_id", "version", "pin")}


def request_query(kind, external_id, **fields):
    return {"contract_version": CONTRACT, "kind": kind, "external_id": external_id, **fields}


def create_fixture_app(db, *, caps=None, exact=True, secret=SECRET, provider_handlers=None):
    now = datetime.now(UTC)
    capabilities = caps if caps is not None else frozenset({
        FiscalCapability.FISCAL_GOVERNANCE_READ, FiscalCapability.FISCAL_GOVERNANCE_PROPOSE,
        FiscalCapability.SALE_GOVERNED_PREPARE, FiscalCapability.SALE_PREPARE,
    })
    caller = CallerIdentity(
        "synthetic-governed-sales", HostNamespace(HOST), capabilities,
        (HostScopeGrant("commercial-tenant", "commercial-unit"),) if exact
        else (HostScopeGrant(),), frozenset(FiscalEnvironment),
    )
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="sales-fixture", caller=caller, secret=secret,
        valid_from=now - timedelta(minutes=1), expires_at=now + timedelta(hours=2),
    )
    path = CanonicalFiscalOperationPath(
        FiscalApplicationService(db), handlers=(
            build_governed_handlers(db, KEY) | (provider_handlers or {})
        ),
    )
    security = CanonicalBridgeSecurityBoundary(
        authenticator=WorkloadAuthenticator((credential,)),
        authorizer=S2SAuthorizer(bindings=path, audit_sink=InMemorySecurityAuditSink()),
    )
    hasher = ScryptPasswordHasher()
    accounts = tuple(HumanAccount(
        account_id="synthetic-" + role.value, email=role.value + "@example.test",
        password_hash=hasher.hash("synthetic-fixture-password"),
        tenant_id="tenant", role=role, unit_ids=frozenset({"unit"}),
    ) for role in (PortalRole.OWNER, PortalRole.ACCOUNTANT, PortalRole.OPERATOR))
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository(accounts),
        sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
    )
    store = InMemoryHumanMfaStore()
    mfa = HumanMfaService(store=store, encryption_key=KEY)
    app = create_app(
        security=security, executor=CanonicalBridgeRequestExecutor(path),
        human_identity=identity, human_mfa=mfa,
        fiscal_registry_router=create_fiscal_registry_router(db, identity, mfa, KEY),
    )
    return app, identity, store, accounts


def human_client(world, role, *, stepped=True):
    app, identity, store, accounts = world
    account = next(a for a in accounts if a.role is role)
    now = datetime.now(UTC)
    # A synthetic test identity/session from the real identity service. The
    # MFA store represents a prior successful synthetic challenge; no workload
    # ever receives this authority and no production auth path is patched.
    issued = identity.issue_session(account, now=now)
    auth = identity.authenticate_session(session_token=issued.session_token, now=now)
    if stepped:
        store.record_step_up(auth.session_id, account.account_id, now)
    web = TestClient(app, base_url="https://nfcore.test")
    web.cookies.set(SESSION_COOKIE, issued.session_token)
    web.cookies.set(CSRF_COOKIE, issued.csrf_token)
    return web


def admin(web, operation, body, *, key="synthetic-admin", binding="sales-bridge-binding"):
    return web.post(ADMIN + operation, json={
        "unit_id": "unit", "binding_id": binding, "request": body,
    }, headers={CSRF_HEADER: web.cookies[CSRF_COOKIE], "Idempotency-Key": key})


def post(web, path, body, key="synthetic-proposal", **headers):
    return web.post(path, json=body, headers=_headers(key, **headers))


def enable_module(db):
    with db() as uow:
        uow.commercial.put_module_binding(UnitModuleBinding(
            "tenant", "unit", FiscalEnvironment.HOMOLOGATION, MODULE_ID,
        ))
        uow.commit()


def approve(web, proposal, draft, key):
    decision = command(
        proposal["kind"], proposal["external_id"], None, action="approve",
        expected=draft["version"], expiry=proposal["expires_at"],
    )
    result = admin(web, "change", decision, key=key)
    assert result.status_code == 200, result.text
    return result.json()


def test_governed_registry_http_and_signed_preparation(sales_setup):
    db, scope, body, policies, calls, _root = sales_setup
    world = create_fixture_app(db)
    web = TestClient(world[0], base_url="https://nfcore.test")
    reviewer = human_client(world, PortalRole.ACCOUNTANT)
    owner = human_client(world, PortalRole.OWNER)
    product = command("product", "external-sku", {"product_id": "p1", "profile_version": 1})
    assert post(web, PROPOSE, product).status_code == 403
    enable_module(db)

    first = post(web, PROPOSE, product, "product")
    assert first.status_code == 200, first.text
    draft = first.json()
    assert draft["state"] == "draft" and "data" not in draft and "actor" not in draft
    assert post(web, PROPOSE, product, "product").json() == draft
    assert post(web, PROPOSE, product, "duplicate-product").status_code == 409
    assert post(web, PROPOSE, product | {
        "action": "approve", "data": None, "expected_version": 1,
        "evidence": "fake-approval",
    }, "forged").status_code == 403
    assert admin(owner, "change", command(
        "product", "external-sku", None, action="approve", expected=1,
        expiry=product["expires_at"],
    )).status_code == 403
    product_approved = approve(reviewer, product, draft, "approve-product")

    recipient = command("recipient", "external-recipient", RECIPIENT)
    created = post(web, PROPOSE, recipient, "recipient")
    assert created.status_code == 200, created.text
    assert RECIPIENT["document"] not in created.text
    assert post(web, PROPOSE, recipient | {
        "external_id": "invalid-recipient", "data": RECIPIENT | {"document": "00000000000"},
    }, "invalid-recipient").status_code == 400
    recipient_approved = approve(reviewer, recipient, created.json(), "approve-recipient")
    assert admin(reviewer, "query", request_query(
        "recipient", "external-recipient",
    )).json()["data"] == RECIPIENT
    assert RECIPIENT["document"] not in post(
        web, QUERY, request_query("recipient", "external-recipient"),
    ).text

    service = command("service", "external-service", SERVICE)
    service_draft = post(web, PROPOSE, service, "service")
    assert service_draft.status_code == 200, service_draft.text
    service_approved = approve(reviewer, service, service_draft.json(), "approve-service")
    assert service_approved["state"] == "approved"

    queried = post(web, QUERY, request_query("policy", "nfce"))
    assert queried.status_code == 200 and queried.json()["policy_sha256"] == policies["nfce"]
    review = command("review", body["source"]["snapshot_id"], {
        "source": body["source"], "document_kind": "nfce", "issued_at": body["issued_at"],
        "jurisdiction": body["jurisdiction"], "policy_sha256": policies["nfce"],
        "recipient_ref": ref(recipient_approved),
        "lines": [{k: v for k, v in body["items"][0].items() if k != "product_id"}
                  | {"ref": ref(product_approved)}],
        "payments": body["payments"], "change_amount": "0.00",
    })
    changed = review | {
        "data": review["data"] | {"payments": [{"method": "pix", "amount": "9.00"}]},
    }
    assert post(web, PROPOSE, changed, "invalid-amount").status_code == 400
    draft_review = post(web, PROPOSE, review, "review")
    assert draft_review.status_code == 200, draft_review.text
    request = {
        "contract_version": CONTRACT, "source": body["source"], "review": ref(draft_review.json()),
    }
    assert post(web, PREPARE, request, "not-approved").status_code == 409
    approved = approve(reviewer, review, draft_review.json(), "approve-review")
    request["review"] = ref(approved)
    assert post(web, PREPARE, request | {
        "source": body["source"] | {"fingerprint": "c" * 64},
    }, "wrong-fingerprint").status_code == 409
    assert post(web, PREPARE, request | {
        "review": request["review"] | {"pin": "0" * 64},
    }, "invented-pin").status_code == 409
    first_preparation = post(web, PREPARE, request, "prepare")
    assert first_preparation.status_code == 200, first_preparation.text
    receipt = first_preparation.json()
    assert receipt["transmitted"] is False and receipt["status"] == "ready_to_transmit"
    assert receipt["review"] == request["review"]
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, receipt["document_id"],
    )
    OfficialNfeEnvelopeValidator()(prepared.signed_xml)
    assert len(calls) == 1
    # New application and HTTP client, same persistent database, exact replay.
    restarted = TestClient(create_fixture_app(db)[0], base_url="https://nfcore.test")
    assert post(restarted, PREPARE, request, "retry").json() == receipt | {"replay": True}
    assert len(calls) == 1
    assert post(web, "/v1/sales/preparations", body, "legacy-bypass").status_code == 503
    assert post(web, "/v1/issuances", {"document_id": receipt["document_id"]}).status_code == 403

    revoked = admin(reviewer, "change", command(
        "product", "external-sku", None, action="revoke", expected=2,
        expiry=product["expires_at"],
    ), key="revoke-product")
    assert revoked.status_code == 200, revoked.text
    assert post(web, PREPARE, request, "after-revocation").status_code == 409
    assert len(calls) == 1


def test_governed_registry_http_exact_grants_human_and_native(sales_setup):
    db, _scope, _body, _policies, _calls, _root = sales_setup
    enable_module(db)
    world = create_fixture_app(db)
    web = TestClient(world[0], base_url="https://nfcore.test")
    query = request_query("policy", "nfce")
    assert post(web, QUERY, query, **{"X-FM-Unit-Id": "foreign"}).status_code == 403
    assert post(web, QUERY, query, **{"X-FM-Environment": "production"}).status_code == 403
    wildcard = TestClient(create_fixture_app(db, exact=False)[0], base_url="https://nfcore.test")
    assert post(wildcard, QUERY, query).status_code == 403
    limited = TestClient(create_fixture_app(db, caps=frozenset({
        FiscalCapability.FISCAL_GOVERNANCE_READ,
    }))[0], base_url="https://nfcore.test")
    assert post(limited, PROPOSE, command("service", "a", SERVICE)).status_code == 403
    assert web.post(PROPOSE, headers=_headers(), content='["personal-data"]',
                    ).status_code == 400
    assert web.post(PROPOSE, headers=_headers(),
                    content='{"duplicate":1,"duplicate":2}').status_code == 400

    owner = human_client(world, PortalRole.OWNER)
    reviewer = human_client(world, PortalRole.ACCOUNTANT)
    operator = human_client(world, PortalRole.OPERATOR)
    native = command("service", "native-service", SERVICE)
    assert admin(operator, "change", native, binding=None).status_code == 403
    assert admin(human_client(world, PortalRole.OWNER, stepped=False),
                 "change", native, binding=None).status_code == 403
    assert owner.post(ADMIN + "change", json={
        "unit_id": "unit", "binding_id": None, "request": native,
    }).status_code == 403
    draft = admin(owner, "change", native, key="native-propose", binding=None)
    assert draft.status_code == 200, draft.text
    decision = command("service", "native-service", None, action="approve", expected=1,
                       expiry=native["expires_at"])
    approved = admin(reviewer, "change", decision, key="native-approve", binding=None)
    assert approved.status_code == 200, approved.text
    assert approved.json()["binding_id"] == "native-account"
    assert post(web, QUERY, request_query("service", "native-service")).status_code == 400
    assert admin(reviewer, "query", request_query("service", "native-service", version=1),
                 binding=None).json()["state"] == "draft"


def test_service_review_policy_and_opt_in_nfse_preparation(sales_setup, monkeypatch, tmp_path):
    monkeypatch.delenv("NFCORE_GOVERNED_NFSE_PREPARATION_ENABLED", raising=False)
    db, scope, body, _policies, calls, _root = sales_setup
    enable_module(db)
    service = SERVICE | {"national_taxation_code": "010101"}
    now = datetime.now(UTC)
    with db() as uow:
        issuer = uow.control_plane.resolve_profile(
            host_namespace=HOST, tenant_id=scope.tenant_id, unit_id=scope.unit_id,
            environment=scope.environment, instant=now,
        )
    assert issuer is not None
    policy = {
        "schema_version": 1, "policy_id": "synthetic-services", "version": 1,
        "host_namespace": HOST, "tenant_id": scope.tenant_id, "unit_id": scope.unit_id,
        "environment": "homologation", "document_kind": "nfse",
        "rules": [{
            "rule_id": "synthetic-service", "selector": {
                "issuer_profile_id": issuer.profile_id, "issuer_profile_version": issuer.version,
                "issuer_cnpj": issuer.cnpj.value, "issuer_tax_regime": int(issuer.tax_regime),
                "issuer_municipality_ibge": "3106200", "service_state_code": "MG",
                "service_municipality_ibge": "3106200", "national_taxation_code": "010101",
                "municipal_service_code": service["municipal_service_code"], "taker_country": "BR",
                "iss_withheld": False, "nbs_code": None, "municipal_taxation_detail": None,
                "source_normative": service["source_normative"], "rule_version": 1,
            }, "treatment": {
                "iss_taxation_code": "1", "special_regime_code": "0",
                "normative_reference": "urn:synthetic:service-policy", "rule_version": 1,
                "effective_from": (now - timedelta(days=2)).date().isoformat(),
                "effective_to": (now + timedelta(days=2)).date().isoformat(),
                "simples_assessment_code": None, "result_country_code": None,
                "immunity_type_code": None, "iss_rate": "2.00",
            },
        }],
    }
    folder = tmp_path / "service-policies"
    folder.mkdir()
    name = sale_policy_key(scope, FiscalDocumentKind.NFSE)
    raw = json.dumps(policy).encode()
    pin = hashlib.sha256(raw).hexdigest()
    (folder / (name + ".json")).write_bytes(raw)
    (folder / (name + ".sha256")).write_text(pin)
    monkeypatch.setenv(POLICY_ENV, str(folder))
    world = create_fixture_app(db)
    web = TestClient(world[0], base_url="https://nfcore.test")
    reviewer = human_client(world, PortalRole.ACCOUNTANT)
    assert post(web, QUERY, request_query("policy", "nfse")).json()["policy_sha256"] == pin

    def seed(kind, external_id, data):
        proposal = command(kind, external_id, data)
        response = post(web, PROPOSE, proposal, "proposal-" + kind)
        assert response.status_code == 200, response.text
        return ref(approve(reviewer, proposal, response.json(), "approval-" + kind))

    taker = seed("recipient", "service-taker", RECIPIENT)
    service_ref = seed("service", "catalog-service", service)
    source = body["source"] | {"snapshot_id": "e" * 64}
    review = command("review", source["snapshot_id"], {
        "source": source, "document_kind": "nfse", "issued_at": body["issued_at"],
        "jurisdiction": body["jurisdiction"], "policy_sha256": pin, "recipient_ref": taker,
        "lines": [{"ref": service_ref, "gross_amount": "10.00"}],
        "payments": [], "change_amount": "0.00",
    })
    draft = post(web, PROPOSE, review, "service-review")
    assert draft.status_code == 200, draft.text
    approved = approve(reviewer, review, draft.json(), "approve-service-review")
    prepared = post(web, PREPARE, {
        "contract_version": CONTRACT, "source": source, "review": ref(approved),
    }, "no-nfse")
    assert prepared.status_code == 409 and "SERVICE_CLASSIFICATION_ONLY" in prepared.text
    assert not calls
    monkeypatch.setenv("NFCORE_GOVERNED_NFSE_PREPARATION_ENABLED", "true")
    request = {"contract_version": CONTRACT, "source": source, "review": ref(approved)}
    assert post(web, PREPARE, request, "service-prepare").status_code == 409
    with db() as uow:
        uow.commercial.put_provider_binding(ProviderBinding(
            binding_id="synthetic-national-service", tenant_id=scope.tenant_id,
            unit_id=scope.unit_id, environment=scope.environment,
            document_kind=FiscalDocumentKind.NFSE, jurisdiction=issuer.address.jurisdiction,
            operation=ConfiguredFiscalOperation.AUTHORIZE,
            provider_id=NACIONAL_HOMOLOGATION_PROVIDER_ID,
        ))
        uow.commit()
    response = post(web, PREPARE, request, "service-prepare")
    assert response.status_code == 200, response.text
    receipt = response.json()
    assert receipt == {
        "contract_version": CONTRACT, "source": source, "review": ref(approved),
        "document_kind": "nfse", "document_id": receipt["document_id"],
        "status": "ready_to_transmit", "replay": False,
        "environment": "homologation", "transmitted": False,
    }
    persisted = FiscalApplicationService(db).load_prepared_nfse_authorization(
        scope, receipt["document_id"],
    )
    assert persisted.document.dps_number == 1
    assert str(persisted.document.services[0].iss_amount.amount) == "0.20"
    assert persisted.document.national_tax_treatment.policy_sha256 == pin
    restarted = TestClient(create_fixture_app(db)[0], base_url="https://nfcore.test")
    assert post(restarted, PREPARE, request, "service-retry").json() == receipt | {"replay": True}
    assert post(web, PREPARE, request | {
        "source": source | {"fingerprint": "f" * 64},
    }, "changed-service").status_code == 409
    assert post(web, "/v1/issuances", {"document_id": receipt["document_id"]}).status_code == 403
    # The historic merchandise adapter, even if directly invoked in this test,
    # shares the source reservation. It cannot create a second fiscal model.
    with pytest.raises(HTTPException) as conflict:
        build_sales_preparation_handler(db)(
            scope, body | {"source": source}, "second-model",
        )
    assert conflict.value.status_code == 409
    revoked = admin(reviewer, "change", command(
        "service", "catalog-service", None, action="revoke", expected=2,
        expiry=review["expires_at"],
    ), key="revoke-service")
    assert revoked.status_code == 200, revoked.text
    assert post(web, PREPARE, request, "revoked-service").status_code == 409
    assert not calls


def test_governed_sales_dispatch_and_recovery_preserve_origin(sales_setup, monkeypatch):
    """Synthetic provider only: authenticated HTTP through durable issue/recovery."""
    db, scope, body, policies, _calls, _root = sales_setup
    monkeypatch.delenv("NFCORE_GOVERNED_SALES_ISSUANCE_ENABLED", raising=False)
    monkeypatch.delenv("NFCORE_GOVERNED_SALES_RECONCILIATION_ENABLED", raising=False)
    enable_module(db)
    world = create_fixture_app(db)
    web = TestClient(world[0], base_url="https://nfcore.test")
    reviewer = human_client(world, PortalRole.ACCOUNTANT)
    product = command("product", "lifecycle-product", {"product_id": "p1", "profile_version": 1})
    proposal = post(web, PROPOSE, product, "lifecycle-product")
    assert proposal.status_code == 200, proposal.text
    product_ref = ref(approve(reviewer, product, proposal.json(), "lifecycle-product-approval"))

    def prepared(snapshot, suffix):
        source = body["source"] | {"snapshot_id": snapshot}
        review = command("review", snapshot, {
            "source": source, "document_kind": "nfce", "issued_at": body["issued_at"],
            "jurisdiction": body["jurisdiction"], "policy_sha256": policies["nfce"],
            "recipient_ref": None,
            "lines": [{k: v for k, v in body["items"][0].items() if k != "product_id"}
                      | {"ref": product_ref}],
            "payments": body["payments"], "change_amount": "0.00",
        })
        draft = post(web, PROPOSE, review, "lifecycle-review-" + suffix)
        assert draft.status_code == 200, draft.text
        approved = approve(reviewer, review, draft.json(), "lifecycle-approval-" + suffix)
        request = {"contract_version": CONTRACT, "source": source, "review": ref(approved)}
        result = post(web, PREPARE, request, "lifecycle-prepare-" + suffix)
        assert result.status_code == 200, result.text
        return result.json()["document_id"]

    first = prepared("1" * 64, "first")
    second = prepared("2" * 64, "second")
    gateway = FakeFiscalGateway(FakeGatewayMode.PENDING)
    operations = FakeFiscalOperationsGateway()
    app = FiscalApplicationService(db)
    handlers = build_provider_operation_handlers(
        FiscalOperationsClient(operations), application=app,
        prepared_xml_gateway=FiscalGatewayClient(gateway),
        archive_retention=RetentionPolicyMetadata("nfcore-fiscal-archive", 1),
        sales_governance_key=KEY,
    )
    caps = frozenset({FiscalCapability.ISSUE, FiscalCapability.RECONCILE})
    issuer = TestClient(create_fixture_app(
        db, caps=caps, provider_handlers=handlers,
    )[0], base_url="https://nfcore.test")
    issue = "/v1/issuances"
    recovery = "/v1/reconciliations"
    request = {"document_id": first}
    assert post(issuer, issue, request, "disabled-issue").status_code == 400
    assert post(issuer, recovery, request, "disabled-recovery").status_code == 400
    assert not gateway.calls and not operations.query_calls

    monkeypatch.setenv("NFCORE_GOVERNED_SALES_ISSUANCE_ENABLED", "true")
    monkeypatch.setenv("NFCORE_GOVERNED_SALES_RECONCILIATION_ENABLED", "true")
    wildcard = TestClient(create_fixture_app(
        db, caps=caps, exact=False, provider_handlers=handlers,
    )[0], base_url="https://nfcore.test")
    assert post(wildcard, issue, request).status_code == 403
    assert post(issuer, issue, request, **{"X-FM-Environment": "production"}).status_code == 403
    assert post(issuer, issue, request | {"source": body["source"]}).status_code == 400
    assert post(issuer, issue, {
        "document_id": "native-sale-" + "0" * 40,
    }).status_code == 409
    assert not gateway.calls
    pending = post(issuer, issue, request, "first-dispatch")
    assert pending.status_code == 202, pending.text
    assert pending.json()["status"] == "transmitting"
    assert pending.json()["recovery_required"] is True
    repeat = post(issuer, issue, request, "new-http-key")
    assert repeat.status_code == 202, repeat.text
    assert repeat.json()["replay"] is True
    assert len(gateway.calls) == 1

    revoked = admin(reviewer, "change", command(
        "product", "lifecycle-product", None, action="revoke", expected=2,
        expiry=product["expires_at"],
    ), key="lifecycle-product-revoked")
    assert revoked.status_code == 200, revoked.text
    assert post(issuer, issue, {"document_id": second}, "revoked").status_code == 409
    assert len(gateway.calls) == 1
    # The existing in-flight operation can be recovered even after revocation.
    monkeypatch.delenv("NFCORE_GOVERNED_SALES_ISSUANCE_ENABLED")
    resolved = post(issuer, recovery, request, "recover-first")
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "authorized"
    assert resolved.json()["recovery_required"] is False
    replay = post(issuer, recovery, request, "recover-replay")
    assert replay.status_code == 200, replay.text
    assert replay.json()["replay"] is True
    assert len(operations.query_calls) == 1
    assert len(gateway.calls) == 1
    with db() as uow:
        uow.lifecycle.assert_scope(first, scope)
        assert uow.lifecycle.get(first).state.value == "authorized"
        assert uow.lifecycle.get(second).state.value == "ready_to_transmit"
