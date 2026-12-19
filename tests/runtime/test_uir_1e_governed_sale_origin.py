"""Origin proof is atomic, immutable, scoped and not inferred on replay."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from test_governed_sales_http import (
    KEY,
    PREPARE,
    PROPOSE,
    RECIPIENT,
    approve,
    command,
    create_fixture_app,
    enable_module,
    human_client,
    post,
    ref,
)
from test_governed_sales_http import mapping as mapping
from test_governed_sales_http import preparation_database as preparation_database
from test_governed_sales_http import sales_setup as sales_setup
from test_governed_sales_http import signing_material as signing_material
from test_sales_source_preparation import _client, _post

from kordena_fiscal.contract_packs import FM_PRODUCT_CONTRACT_REGISTRY
from kordena_fiscal.domain import HostNamespace, HostScope
from kordena_fiscal.persistence.ports import PersistenceConflictError, PersistenceStateError
from kordena_fiscal.runtime.bridge_preparation_identity import (
    legacy_bridge_source_key,
    legacy_sales_source_id,
)
from kordena_fiscal.runtime.governed_sale_origin import (
    SaleOriginClassification,
    classify_sale_origin,
    require_current_governed_sale_review,
    require_governed_sale_origin,
)
from kordena_fiscal.runtime.sales_governance import CONTRACT
from kordena_fiscal.security.human_identity import PortalRole

TENANT, UNIT = "commercial-tenant", "commercial-unit"


def _fixture_provider(kind):
    return "sefaz-mg-homologacao-" + kind + "4"


def _approved_sale(setup, kind):
    db, scope, body, policies, calls, _ = setup
    enable_module(db)
    world = create_fixture_app(db)
    web = TestClient(world[0], base_url="https://nfcore.test")
    reviewer = human_client(world, PortalRole.ACCOUNTANT)

    def seed(record_kind, external_id, data):
        proposal = command(record_kind, external_id, data)
        draft = post(web, PROPOSE, proposal, "proposal-" + record_kind)
        assert draft.status_code == 200, draft.text
        return ref(approve(reviewer, proposal, draft.json(), "approval-" + record_kind))

    product = seed("product", "external-sku", {"product_id": "p1", "profile_version": 1})
    recipient = seed("recipient", "external-recipient", RECIPIENT)
    data = {
        "source": body["source"], "document_kind": kind, "issued_at": body["issued_at"],
        "jurisdiction": body["jurisdiction"], "policy_sha256": policies[kind],
        "recipient_ref": recipient,
        "lines": [{k: v for k, v in body["items"][0].items() if k != "product_id"}
                  | {"ref": product}],
        "payments": body["payments"], "change_amount": body["change_amount"],
    }
    review = seed("review", body["source"]["snapshot_id"], data)
    request = {"contract_version": CONTRACT, "source": body["source"], "review": review}
    result = post(web, PREPARE, request, "first-preparation")
    assert result.status_code == 200, result.text
    assert len(calls) == 1
    host = HostScope(HostNamespace(scope.host_namespace), TENANT, UNIT)
    key = legacy_bridge_source_key(
        scope, legacy_sales_source_id(host, body["source"]["snapshot_id"]),
    )
    pack = FM_PRODUCT_CONTRACT_REGISTRY.require_for_host(scope.host_namespace).descriptor
    return db, scope, web, request, result.json()["document_id"], key, pack, calls


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_governed_sale_origin_survives_replay_and_revocation(sales_setup, kind):
    db, scope, web, request, document_id, key, pack, calls = _approved_sale(sales_setup, kind)
    with db() as uow:
        before = uow.commercial.configuration_command_record(scope, key)
        origin = require_governed_sale_origin(uow, scope, document_id, TENANT, UNIT, KEY, pack)
        assert origin["review"] == request["review"]
        assert origin["document_kind"] == kind
        assert origin["source"] == request["source"]
        assert origin["binding_id"] == "sales-bridge-binding"
        assert origin["use_case_id"] == kind + "-sale"
    restarted = TestClient(create_fixture_app(db)[0], base_url="https://nfcore.test")
    replay = post(restarted, PREPARE, request, "new-http-key")
    assert replay.status_code == 200 and replay.json()["replay"]
    assert len(calls) == 1
    reviewer = human_client(create_fixture_app(db), PortalRole.ACCOUNTANT)
    from test_governed_sales_http import admin

    revoked = admin(reviewer, "change", command(
        "review", request["review"]["external_id"], None,
        action="revoke", expected=request["review"]["version"],
    ), key="revoke-origin-review")
    assert revoked.status_code == 200, revoked.text
    with db() as uow:
        assert require_governed_sale_origin(
            uow, scope, document_id, TENANT, UNIT, KEY, pack,
        ) == origin
        assert uow.commercial.configuration_command_record(scope, key) == before
    assert post(web, PREPARE, request, "after-revocation").status_code == 409


@pytest.mark.parametrize("damage", ["absent-origin", "pin", "source", "prepared-fingerprint"])
def test_governed_sale_origin_is_not_repaired_on_replay(sales_setup, damage):
    db, scope, web, request, document_id, key, pack, calls = _approved_sale(
        sales_setup, "nfce",
    )
    with db() as uow:
        original = uow.commercial.configuration_receipt(scope, key)
        assert original is not None
        changed = dict(original)
        if damage == "absent-origin":
            changed = {"document_id": document_id}
        elif damage == "pin":
            changed["origin_pin"] = "0" * 64
        else:
            data = dict(changed["governed_origin"])
            if damage == "source":
                data["source"] = request["source"] | {"fingerprint": "0" * 64}
            else:
                data["request_fingerprint"] = "0" * 64
            changed["governed_origin"] = data
        assert uow.commercial.replace_configuration_receipt(scope, key, original, changed)
        uow.commit()
    with db() as uow:
        with pytest.raises(PersistenceStateError):
            require_governed_sale_origin(uow, scope, document_id, TENANT, UNIT, KEY, pack)
    blocked = post(web, PREPARE, request, "unproven-replay")
    assert blocked.status_code == 409, blocked.text
    with db() as uow:
        assert uow.commercial.configuration_receipt(scope, key) == changed
    assert len(calls) == 1

@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_missing_receipt_does_not_reclassify_governed_sale(sales_setup, kind):
    db, scope, _web, _request, document_id, key, pack, calls = _approved_sale(sales_setup, kind)
    with db() as uow:
        assert classify_sale_origin(uow, scope, document_id) is (
            SaleOriginClassification.GOVERNANCE_REQUIRED
        )
        original = uow.commercial.configuration_receipt(scope, key)
        assert original is not None
        assert uow.commercial.replace_configuration_receipt(
            scope, key, original, {"document_id": document_id},
        )
        uow.commit()
    with db() as uow:
        assert classify_sale_origin(uow, scope, document_id) is (
            SaleOriginClassification.GOVERNANCE_REQUIRED
        )
        with pytest.raises(PersistenceStateError):
            require_governed_sale_origin(uow, scope, document_id, TENANT, UNIT, KEY, pack)
    assert len(calls) == 1


def _historical_sale(db, body, monkeypatch):
    # Simulate preparation before source identity was persisted.
    with monkeypatch.context() as historical:
        historical.setattr(
            "kordena_fiscal.runtime.raw_sale_origin.build_raw_sale_origin",
            lambda *args, **kwargs: None,
        )
        return _post(_client(db), body)


def test_historical_bridge_marker_is_not_a_governance_exemption(sales_setup, monkeypatch):
    db, scope, body, _policies, calls, _root = sales_setup
    prepared = _historical_sale(db, body, monkeypatch)
    assert prepared.status_code == 200, prepared.text
    with db() as uow:
        assert classify_sale_origin(uow, scope, prepared.json()["document_id"]) is (
            SaleOriginClassification.LEGACY_BRIDGE_UNVERIFIED
        )
    assert len(calls) == 1


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_current_review_gate_does_not_rewrite_historical_origin(sales_setup, kind):
    from test_governed_sales_http import admin

    db, scope, _web, request, document_id, key, pack, calls = _approved_sale(sales_setup, kind)
    host = HostScope(HostNamespace(scope.host_namespace), TENANT, UNIT)

    def clock():
        return datetime.now(UTC)

    with db() as uow:
        original = uow.commercial.configuration_command_record(scope, key)
        historical = require_governed_sale_origin(
            uow, scope, document_id, TENANT, UNIT, KEY, pack,
        )
        checked = require_current_governed_sale_review(
            uow, scope, document_id, host, KEY, pack, clock,
        )
        assert checked.tzinfo is not None
        assert uow.commercial.configuration_command_record(scope, key) == original
    reviewer = human_client(create_fixture_app(db), PortalRole.ACCOUNTANT)
    revoked = admin(reviewer, "change", command(
        "review", request["review"]["external_id"], None,
        action="revoke", expected=request["review"]["version"],
    ), key="revoke-before-new-claim")
    assert revoked.status_code == 200, revoked.text
    with db() as uow:
        with pytest.raises(PersistenceConflictError):
            require_current_governed_sale_review(
                uow, scope, document_id, host, KEY, pack, clock,
            )
        assert require_governed_sale_origin(
            uow, scope, document_id, TENANT, UNIT, KEY, pack,
        ) == historical
        assert uow.commercial.configuration_command_record(scope, key) == original
    assert len(calls) == 1

@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_governed_application_rejects_direct_issue_and_recovery_without_authority(
    sales_setup, kind,
):
    from kordena_fiscal.application.service import FiscalApplicationService
    from kordena_fiscal.archive import RetentionPolicyMetadata
    from kordena_fiscal.gateway import FakeFiscalGateway, FiscalGatewayClient
    from kordena_fiscal.operations import FakeFiscalOperationsGateway, FiscalOperationsClient
    from kordena_fiscal.security.s2s import WorkloadAuthorizationError

    db, scope, _web, _request, document_id, _key, _pack, calls = _approved_sale(
        sales_setup, kind,
    )
    app = FiscalApplicationService(db)
    prepared = app.load_prepared_authorization(scope, document_id)
    provider = FakeFiscalGateway()
    query = FakeFiscalOperationsGateway()
    with pytest.raises(WorkloadAuthorizationError):
        app.authorize_prepared_document(
            document_id=document_id, request=prepared,
            gateway=FiscalGatewayClient(provider), occurred_at=datetime.now(UTC),
        )
    with pytest.raises(WorkloadAuthorizationError):
        app.reconcile_prepared_authorization(
            scope=scope, document_id=document_id, client=FiscalOperationsClient(query),
            occurred_at=datetime.now(UTC), retention=RetentionPolicyMetadata("synthetic", 1),
        )
    assert provider.calls == query.query_calls == ()
    with db() as uow:
        assert uow.lifecycle.get(document_id).state.value == "ready_to_transmit"
    assert len(calls) == 1

def _sale_lifecycle_client(
    db, kind, issuance, query, *, actions, exact=True, select_sale_provider=None,
    raw_enabled=False, registry_key=KEY, pack_registry=FM_PRODUCT_CONTRACT_REGISTRY,
):
    from datetime import timedelta

    from test_governed_sales_http import HOST, SECRET

    from kordena_fiscal.application.service import FiscalApplicationService
    from kordena_fiscal.archive import RetentionPolicyMetadata
    from kordena_fiscal.compliance import (
        CapabilityReadinessService,
        FiscalCapabilityLevel,
        JurisdictionCapabilityMatrix,
        JurisdictionCapabilityRule,
        TechnicalValidationMode,
    )
    from kordena_fiscal.domain import FiscalDocumentKind, FiscalEnvironment
    from kordena_fiscal.gateway import FiscalGatewayClient
    from kordena_fiscal.operations import FiscalOperationsClient
    from kordena_fiscal.runtime.fiscal_runtime import (
        CanonicalBridgeRequestExecutor,
        CanonicalBridgeSecurityBoundary,
        CanonicalFiscalOperationPath,
    )
    from kordena_fiscal.runtime.provider_operation_wiring import build_provider_operation_handlers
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

    now = datetime.now(UTC)
    hml = FiscalEnvironment.HOMOLOGATION
    readiness = CapabilityReadinessService(JurisdictionCapabilityMatrix((
        JurisdictionCapabilityRule(
            rule_id="synthetic-sale-lifecycle", version=1, state_code="MG",
            municipality_ibge_code="3106200", document_kind=FiscalDocumentKind(kind),
            environment=hml, capability_level=FiscalCapabilityLevel.HOMOLOGATION_READY,
            validation_mode=TechnicalValidationMode.STRICT_REJECTION,
            effective_from=now - timedelta(days=1), source_normative="synthetic:test-only",
            capabilities=frozenset(actions),
        ),
    )))
    app = FiscalApplicationService(
        db, capability_readiness=readiness, service_registry_key=registry_key,
    )
    path = CanonicalFiscalOperationPath(app, handlers=build_provider_operation_handlers(
        FiscalOperationsClient(query, provider_id=_fixture_provider(kind)), application=app,
        prepared_xml_gateway=FiscalGatewayClient(issuance, provider_id=_fixture_provider(kind)),
        select_sale_provider=select_sale_provider,
        raw_sale_issue_enabled=raw_enabled,
        archive_retention=RetentionPolicyMetadata("synthetic-sale-lifecycle", 1),
    ))
    caller = CallerIdentity(
        "synthetic-sale-lifecycle", HostNamespace(HOST),
        frozenset({FiscalCapability.ISSUE, FiscalCapability.RECONCILE}),
        (HostScopeGrant(TENANT, UNIT),) if exact else (HostScopeGrant(),),
        frozenset({hml}),
    )
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="sales-fixture", caller=caller, secret=SECRET,
        valid_from=now - timedelta(minutes=1), expires_at=now + timedelta(hours=1),
    )
    return TestClient(create_app(
        security=CanonicalBridgeSecurityBoundary(
            authenticator=WorkloadAuthenticator((credential,)),
            authorizer=S2SAuthorizer(
                bindings=path, audit_sink=InMemorySecurityAuditSink(), pack_registry=pack_registry,
            ),
        ),
        executor=CanonicalBridgeRequestExecutor(path, pack_registry=pack_registry),
    ), base_url="https://nfcore.test")


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_sale_lifecycle_independent_actions_and_recovery_after_revocation(sales_setup, kind):
    from test_governed_sales_http import admin

    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, _web, request, document_id, key, _pack, _calls = _approved_sale(
        sales_setup, kind,
    )
    issue, reconcile = FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE
    issuance = FakeFiscalGateway(FakeGatewayMode.PENDING, provider_name=_fixture_provider(kind))
    query = FakeFiscalOperationsGateway(provider_name=_fixture_provider(kind))
    document = {"document_id": document_id}

    def client(*actions, exact=True):
        return _sale_lifecycle_client(db, kind, issuance, query, actions=actions, exact=exact)

    denied = post(client(reconcile), "/v1/issuances", document, "deny-issue")
    assert denied.status_code == 403, denied.text
    denied = post(client(issue, reconcile, exact=False), "/v1/issuances", document, "wildcard")
    assert denied.status_code == 403, denied.text
    denied = post(client(issue, reconcile), "/v1/reconciliations", document, "before-claim")
    assert denied.status_code == 409, denied.text
    assert issuance.calls == query.query_calls == ()
    result = post(client(issue), "/v1/issuances", document, "first-issue")
    assert result.status_code == 202, result.text
    assert result.json()["recovery_required"]
    assert len(issuance.calls) == 1 and not query.query_calls
    with db() as uow:
        origin = uow.commercial.configuration_command_record(scope, key)
    reviewer = human_client(create_fixture_app(db), PortalRole.ACCOUNTANT)
    revoked = admin(reviewer, "change", command(
        "review", request["review"]["external_id"], None, action="revoke",
        expected=request["review"]["version"],
    ), key="revoke-after-claim")
    assert revoked.status_code == 200, revoked.text
    denied = post(client(issue), "/v1/reconciliations", document, "deny-reconcile")
    assert denied.status_code == 403, denied.text
    assert not query.query_calls
    recovered = post(client(reconcile), "/v1/reconciliations", document, "recover")
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "authorized"
    replay = post(client(reconcile), "/v1/reconciliations", document, "recover-replay")
    assert replay.status_code == 200 and replay.json()["replay"]
    assert len(issuance.calls) == len(query.query_calls) == 1
    with db() as uow:
        assert uow.commercial.configuration_command_record(scope, key) == origin


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
@pytest.mark.parametrize("denial", ["revoked", "missing-proof"])
def test_first_sale_issue_denial_precedes_provider_io(sales_setup, kind, denial):
    from test_governed_sales_http import admin

    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, _web, request, document_id, key, _pack, _calls = _approved_sale(
        sales_setup, kind,
    )
    if denial == "revoked":
        reviewer = human_client(create_fixture_app(db), PortalRole.ACCOUNTANT)
        revoked = admin(reviewer, "change", command(
            "review", request["review"]["external_id"], None, action="revoke",
            expected=request["review"]["version"],
        ), key="revoke-before-issue")
        assert revoked.status_code == 200, revoked.text
    else:
        with db() as uow:
            saved = uow.commercial.configuration_receipt(scope, key)
            assert saved is not None
            assert uow.commercial.replace_configuration_receipt(
                scope, key, saved, {"document_id": document_id},
            )
            uow.commit()
    issuance, query = FakeFiscalGateway(), FakeFiscalOperationsGateway()
    web = _sale_lifecycle_client(
        db, kind, issuance, query, actions=(FiscalActionCapability.ISSUE,),
    )
    response = post(web, "/v1/issuances", {"document_id": document_id}, "denial")
    assert response.status_code == (409 if denial == "revoked" else 503), response.text
    assert issuance.calls == query.query_calls == ()
    with db() as uow:
        assert uow.lifecycle.get(document_id).state.value == "ready_to_transmit"


def test_unverified_legacy_bridge_cannot_make_first_dispatch(sales_setup, monkeypatch):
    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, body, _policies, _calls, _root = sales_setup
    prepared = _historical_sale(db, body, monkeypatch)
    assert prepared.status_code == 200, prepared.text
    document = {"document_id": prepared.json()["document_id"]}
    issuance, query = FakeFiscalGateway(), FakeFiscalOperationsGateway()
    web = _sale_lifecycle_client(
        db, "nfce", issuance, query, actions=(FiscalActionCapability.ISSUE,),
    )
    response = post(web, "/v1/issuances", document, "unverified-first-issue")
    assert response.status_code == 409, response.text
    assert issuance.calls == query.query_calls == ()
    with db() as uow:
        assert uow.lifecycle.get(document["document_id"]).state.value == "ready_to_transmit"

def _configure_sale_provider(
    db, scope, kind, *, provider_id=None, enabled=True, operation="authorize",
):
    from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation, ProviderBinding
    from kordena_fiscal.domain import BrazilianJurisdiction, FiscalDocumentKind

    with db() as uow:
        uow.commercial.put_provider_binding(ProviderBinding(
            binding_id=("manual-" if operation == "authorize" else "manual-query-") + kind,
            tenant_id=scope.tenant_id, unit_id=scope.unit_id, environment=scope.environment,
            document_kind=FiscalDocumentKind(kind),
            jurisdiction=BrazilianJurisdiction("MG", "3106200"),
            operation=ConfiguredFiscalOperation(operation),
            provider_id=provider_id or _fixture_provider(kind),
            enabled=enabled,
        ))
        uow.commit()


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
@pytest.mark.parametrize("binding", ["absent", "disabled", "different-provider"])
def test_xml_issue_requires_exact_locked_provider(sales_setup, kind, binding):
    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, _, _, document_id, _, _, _ = _approved_sale(sales_setup, kind)
    if binding == "absent":
        with db.connection() as conn:
            conn.execute(
                "DELETE FROM fm_commercial_provider_bindings "
                "WHERE tenant_id = ? AND unit_id = ? AND environment = ? "
                "AND document_kind = ? AND state_code = 'MG' "
                "AND municipality_ibge_code = '3106200' AND operation = 'authorize'",
                (scope.tenant_id, scope.unit_id, scope.environment.value, kind),
            )
            conn.commit()
    else:
        _configure_sale_provider(
            db, scope, kind, enabled=binding != "disabled",
            provider_id="different-provider" if binding == "different-provider" else None,
        )
    issue = FakeFiscalGateway(provider_name=_fixture_provider(kind))
    query = FakeFiscalOperationsGateway(provider_name=_fixture_provider(kind))
    web = _sale_lifecycle_client(db, kind, issue, query, actions=(FiscalActionCapability.ISSUE,))
    result = post(web, "/v1/issuances", {"document_id": document_id}, "provider-denied")
    assert result.status_code == 503, result.text
    assert issue.calls == query.query_calls == ()
    with db() as uow:
        assert uow.lifecycle.get(document_id).state.value == "ready_to_transmit"


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_xml_recovery_preserves_dispatch_provider_after_rotation(sales_setup, kind):
    from kordena_fiscal.application.sale_dispatch_route import ROUTE_MEDIA_TYPE
    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, _, _, document_id, _, _, _ = _approved_sale(sales_setup, kind)
    issue = FakeFiscalGateway(FakeGatewayMode.PENDING, provider_name=_fixture_provider(kind))
    query = FakeFiscalOperationsGateway(provider_name=_fixture_provider(kind))
    web = _sale_lifecycle_client(
        db, kind, issue, query,
        actions=(FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE),
    )
    body = {"document_id": document_id}
    issued = post(web, "/v1/issuances", body, "before-provider-rotation")
    assert issued.status_code == 202, issued.text
    with db() as uow:
        pins = [
            entry for entry in uow.archive.list_for_document(scope, document_id)
            if entry.media_type == ROUTE_MEDIA_TYPE
        ]
        assert len(pins) == 1
    _configure_sale_provider(db, scope, kind, provider_id="rotated-provider", enabled=False)
    recovered = post(web, "/v1/reconciliations", body, "after-provider-rotation")
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "authorized"
    replay = post(web, "/v1/issuances", body, "issue-replay-after-rotation")
    # The public ISSUE contract always returns 202, including durable replay.
    assert replay.status_code == 202, replay.text
    assert replay.json()["replay"] is True
    assert replay.json()["status"] == "authorized"
    assert replay.json()["recovery_required"] is False
    assert replay.json()["result_reference"] == recovered.json()["result_reference"]
    assert len(issue.calls) == len(query.query_calls) == 1
    with db() as uow:
        assert [
            entry for entry in uow.archive.list_for_document(scope, document_id)
            if entry.media_type == ROUTE_MEDIA_TYPE
        ] == pins

@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_xml_provider_rotation_waits_for_claim_transaction(sales_setup, kind):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    from threading import Event

    from kordena_fiscal.application.sale_dispatch_route import ROUTE_MEDIA_TYPE
    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode, FiscalGatewayClient
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, _, _, document_id, _, _, _ = _approved_sale(sales_setup, kind)
    provider = _fixture_provider(kind)
    issuance = FakeFiscalGateway(FakeGatewayMode.PENDING, provider_name=provider)
    query = FakeFiscalOperationsGateway(provider_name=provider)
    started = Event()
    writes = []

    def rotate():
        started.set()
        _configure_sale_provider(db, scope, kind, provider_id="rotated-provider")

    with ThreadPoolExecutor(max_workers=1) as pool:
        def select(_request, provider_id):
            assert provider_id == provider
            future = pool.submit(rotate)
            writes.append(future)
            assert started.wait(5)
            with pytest.raises(TimeoutError):
                future.result(timeout=0.2)
            return FiscalGatewayClient(issuance, provider_id=provider)

        web = _sale_lifecycle_client(
            db, kind, issuance, query,
            actions=(FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE),
            select_sale_provider=select,
        )
        result = post(web, "/v1/issuances", {"document_id": document_id}, "locked-claim")
        assert result.status_code == 202, result.text
        assert len(writes) == 1
        writes[0].result(timeout=10)
    assert len(issuance.calls) == 1 and not query.query_calls
    with db() as uow:
        pins = [
            entry for entry in uow.archive.list_for_document(scope, document_id)
            if entry.media_type == ROUTE_MEDIA_TYPE
        ]
        assert len(pins) == 1
        assert provider.encode() in pins[0].content


def test_explicit_raw_mode_keeps_new_sale_dispatch_and_recovery(sales_setup):
    from kordena_fiscal.application.sale_dispatch_route import ROUTE_MEDIA_TYPE
    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode
    from kordena_fiscal.operations import FakeFiscalOperationsGateway

    db, scope, body, _, calls, _ = sales_setup
    prepared = _post(_client(db), body)
    assert prepared.status_code == 200, prepared.text
    document_id = prepared.json()["document_id"]
    with db() as uow:
        assert classify_sale_origin(uow, scope, document_id) is (
            SaleOriginClassification.RAW_BRIDGE_ATTESTED
        )
    provider = _fixture_provider("nfce")
    issue = FakeFiscalGateway(FakeGatewayMode.PENDING, provider_name=provider)
    query = FakeFiscalOperationsGateway(provider_name=provider)
    actions = (FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE)
    disabled = _sale_lifecycle_client(
        db, "nfce", issue, query, actions=actions, registry_key=None,
    )
    payload = {"document_id": document_id}
    response = post(disabled, "/v1/issuances", payload, "raw-disabled")
    assert response.status_code == 403, response.text
    assert issue.calls == query.query_calls == ()
    enabled = _sale_lifecycle_client(
        db, "nfce", issue, query, actions=actions, raw_enabled=True, registry_key=None,
    )
    response = post(enabled, "/v1/issuances", payload, "raw-enabled")
    assert response.status_code == 202, response.text
    _configure_sale_provider(db, scope, "nfce", enabled=False)
    response = post(disabled, "/v1/reconciliations", payload, "raw-recover")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "authorized"
    assert len(issue.calls) == len(query.query_calls) == len(calls) == 1
    with db() as uow:
        pins = [
            entry for entry in uow.archive.list_for_document(scope, document_id)
            if entry.media_type == ROUTE_MEDIA_TYPE
        ]
        assert len(pins) == 1
        assert b"archive-sha256" in pins[0].content


def test_legacy_replay_attests_identity_only_and_allows_historical_query(sales_setup, monkeypatch):
    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.gateway import FakeFiscalGateway
    from kordena_fiscal.lifecycle import FiscalDocumentState, FiscalStateMachine
    from kordena_fiscal.operations import FakeFiscalOperationsGateway
    from kordena_fiscal.runtime.raw_sale_origin import LEGACY_IDENTITY_MEDIA_TYPE

    db, scope, body, _, calls, _ = sales_setup
    old = _historical_sale(db, body, monkeypatch)
    assert old.status_code == 200, old.text
    document_id = old.json()["document_id"]
    payload = {"document_id": document_id}
    host = HostScope(HostNamespace(scope.host_namespace), TENANT, UNIT)
    key = legacy_bridge_source_key(
        scope, legacy_sales_source_id(host, body["source"]["snapshot_id"]),
    )
    provider = _fixture_provider("nfce")
    issue = FakeFiscalGateway(provider_name=provider)
    query = FakeFiscalOperationsGateway(provider_name=provider)
    web = _sale_lifecycle_client(
        db, "nfce", issue, query,
        actions=(FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE),
        raw_enabled=True, registry_key=None,
    )
    with db() as uow:
        original = uow.commercial.configuration_command_record(scope, key)
        current = uow.lifecycle.get(document_id)
        claimed = FiscalStateMachine().transition(
            current, FiscalDocumentState.TRANSMITTING, occurred_at=datetime.now(UTC),
            reason="synthetic historical claim", correlation_id=scope.correlation_id,
        )
        uow.lifecycle.save(claimed, expected_version=current.version)
        uow.commit()
    _configure_sale_provider(db, scope, "nfce", operation="query")
    denied = post(web, "/v1/reconciliations", payload, "legacy-before-proof")
    assert denied.status_code == 503, denied.text
    assert not query.query_calls
    replay = _post(_client(db), body, "exact-historical-replay")
    assert replay.status_code == 200 and replay.json()["replay"], replay.text
    recovered = post(web, "/v1/reconciliations", payload, "legacy-after-proof")
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "authorized"
    assert len(query.query_calls) == len(calls) == 1
    assert not issue.calls
    with db() as uow:
        assert uow.commercial.configuration_command_record(scope, key) == original
        evidence = [
            entry for entry in uow.archive.list_for_document(scope, document_id)
            if entry.media_type == LEGACY_IDENTITY_MEDIA_TYPE
        ]
        assert len(evidence) == 1


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
@pytest.mark.parametrize("scenario", [
    "proof-before-rotation", "proof-after-rotation", "wrong-cnpj", "wrong-municipality",
    "changed-proof", "no-proof", "ready-only", "foreign-grant", "no-reconcile-action",
    "malformed-proof",
])
def test_legacy_recovery_independent_of_raw_preparation(sales_setup, monkeypatch, kind, scenario):
    from dataclasses import replace

    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.contract_packs import (
        DeclarativeProductFiscalContractPack,
        ProductContractPackRegistry,
    )
    from kordena_fiscal.domain import BrazilianJurisdiction, Cnpj
    from kordena_fiscal.gateway import FakeFiscalGateway
    from kordena_fiscal.lifecycle import FiscalDocumentState, FiscalStateMachine
    from kordena_fiscal.operations import FakeFiscalOperationsGateway
    from kordena_fiscal.runtime.raw_sale_origin import (
        LEGACY_IDENTITY_MEDIA_TYPE,
        LEGACY_IDENTITY_V2_MEDIA_TYPE,
    )
    from kordena_fiscal.security.s2s import FiscalCapability

    db, scope, body, policies, calls, _ = sales_setup
    body = body | {
        "document_kind": kind, "policy_sha256": policies[kind],
        "recipient": RECIPIENT if kind == "nfe" else None,
    }
    old = _historical_sale(db, body, monkeypatch)
    assert old.status_code == 200, old.text
    document_id = old.json()["document_id"]
    host = HostScope(HostNamespace(scope.host_namespace), TENANT, UNIT)
    key = legacy_bridge_source_key(
        scope, legacy_sales_source_id(host, body["source"]["snapshot_id"]),
    )
    with db() as uow:
        original = uow.commercial.configuration_command_record(scope, key)
        current = uow.lifecycle.get(document_id)
        if scenario != "ready-only":
            claimed = FiscalStateMachine().transition(
                current, FiscalDocumentState.TRANSMITTING, occurred_at=datetime.now(UTC),
                reason="synthetic historical claim", correlation_id=scope.correlation_id,
            )
            uow.lifecycle.save(claimed, expected_version=current.version)
        uow.commit()
    if scenario == "proof-before-rotation":
        replay = _post(_client(db), body, "historical-before-rotation")
        assert replay.status_code == 200 and replay.json()["replay"], replay.text
    # Synthetic fixture: rotate only the external-to-fiscal binding identity.
    # The same tenant/unit remains the owner of the historic fiscal document.
    with db.connection() as conn:
        conn.execute(
            "UPDATE fm_fiscal_bindings SET binding_id = ? WHERE host_namespace = ? "
            "AND external_tenant_id = ? AND external_unit_id = ?",
            ("rotated-sales-binding", scope.host_namespace, TENANT, UNIT),
        )
        conn.commit()
    if scenario in {"wrong-cnpj", "wrong-municipality"}:
        with db() as uow:
            now = datetime.now(UTC)
            issuer = uow.control_plane.resolve_profile(
                host_namespace=scope.host_namespace, tenant_id=scope.tenant_id,
                unit_id=scope.unit_id, environment=scope.environment, instant=now,
            )
            assert issuer is not None
            changes = (
                {"cnpj": Cnpj("11222333000181")}
                if scenario == "wrong-cnpj" else {
                    "address": replace(
                        issuer.address, jurisdiction=BrazilianJurisdiction("MG", "3170206"),
                        municipality_name="Uberlandia",
                    ),
                }
            )
            uow.control_plane.supersede_profile(issuer, replace(
                issuer, version=issuer.version + 1, effective_from=now, **changes,
            ))
            uow.commit()
    original_pack = FM_PRODUCT_CONTRACT_REGISTRY.require_for_host(scope.host_namespace).descriptor
    pack = replace(
        original_pack, version=original_pack.version + "-rotated",
        bridge_extensions=original_pack.bridge_extensions - {FiscalCapability.SALE_PREPARE.value},
    )
    registry = ProductContractPackRegistry((DeclarativeProductFiscalContractPack(pack),))
    assert FiscalCapability.SALE_PREPARE.value not in pack.bridge_extensions
    _configure_sale_provider(db, scope, kind, operation="query")
    issue = FakeFiscalGateway(provider_name=_fixture_provider(kind))
    query = FakeFiscalOperationsGateway(provider_name=_fixture_provider(kind))
    web = _sale_lifecycle_client(
        db, kind, issue, query,
        actions=(FiscalActionCapability.ISSUE,) if scenario == "no-reconcile-action" else (
            FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE,
        ),
        raw_enabled=False, registry_key=None, pack_registry=registry,
        exact=scenario != "foreign-grant",
    )
    assert post(web, "/v1/issuances", {
        "document_id": document_id, "legacy_preparation": body,
    }, "proof-not-issue").status_code == 400
    payload = {"document_id": document_id}
    if scenario not in {"proof-before-rotation", "no-proof"}:
        payload["legacy_preparation"] = (
            body | {"source": body["source"] | {"fingerprint": "e" * 64}}
            if scenario == "changed-proof" else body
        )
    if scenario == "malformed-proof":
        payload["legacy_preparation"] = body | {"jurisdiction": {
            "state_code": [], "municipality_ibge_code": "3106200",
        }}
    recovered = post(web, "/v1/reconciliations", payload, "recover-after-rotation")
    if scenario in {"proof-before-rotation", "proof-after-rotation"}:
        assert recovered.status_code == 200, recovered.text
        assert recovered.json()["status"] == "authorized"
        assert len(query.query_calls) == 1
        again = post(web, "/v1/reconciliations", {"document_id": document_id}, "repeat-recovery")
        assert again.status_code == 200 and again.json()["replay"], again.text
        assert len(query.query_calls) == 1
    else:
        expected = (
            403 if scenario in {"no-reconcile-action", "foreign-grant"} else
            503 if scenario == "no-proof" else
            400 if scenario == "malformed-proof" else 409
        )
        assert recovered.status_code == expected, recovered.text
        assert not query.query_calls
    assert not issue.calls and len(calls) == 1
    with db() as uow:
        assert uow.commercial.configuration_command_record(scope, key) == original
        entries = [
            entry for entry in uow.archive.list_for_document(scope, document_id)
            if entry.media_type in {LEGACY_IDENTITY_MEDIA_TYPE, LEGACY_IDENTITY_V2_MEDIA_TYPE}
        ]
        if scenario == "proof-before-rotation":
            assert len(entries) == 1 and entries[0].media_type == LEGACY_IDENTITY_MEDIA_TYPE
        elif scenario == "proof-after-rotation":
            assert len(entries) == 1 and entries[0].media_type == LEGACY_IDENTITY_V2_MEDIA_TYPE
        else:
            assert entries == []
        state = uow.lifecycle.get(document_id).state
        if scenario in {"proof-before-rotation", "proof-after-rotation"}:
            assert state is FiscalDocumentState.AUTHORIZED
        elif scenario == "ready-only":
            assert state is FiscalDocumentState.READY_TO_TRANSMIT
        else:
            assert state is FiscalDocumentState.TRANSMITTING


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_attested_raw_recovery_after_raw_grant_revocation(sales_setup, kind):
    from dataclasses import replace

    from kordena_fiscal.compliance import FiscalActionCapability
    from kordena_fiscal.contract_packs import (
        DeclarativeProductFiscalContractPack,
        ProductContractPackRegistry,
    )
    from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode
    from kordena_fiscal.operations import FakeFiscalOperationsGateway
    from kordena_fiscal.security.s2s import FiscalCapability

    db, scope, body, policies, calls, _ = sales_setup
    body = body | {
        "document_kind": kind, "policy_sha256": policies[kind],
        "recipient": RECIPIENT if kind == "nfe" else None,
    }
    prepared = _post(_client(db), body)
    assert prepared.status_code == 200, prepared.text
    document_id = prepared.json()["document_id"]
    payload = {"document_id": document_id}
    provider = _fixture_provider(kind)
    issue = FakeFiscalGateway(FakeGatewayMode.PENDING, provider_name=provider)
    query = FakeFiscalOperationsGateway(provider_name=provider)
    actions = (FiscalActionCapability.ISSUE, FiscalActionCapability.RECONCILE)
    enabled = _sale_lifecycle_client(
        db, kind, issue, query, actions=actions, raw_enabled=True, registry_key=None,
    )
    sent = post(enabled, "/v1/issuances", payload, "raw-before-revocation")
    assert sent.status_code == 202, sent.text
    old = FM_PRODUCT_CONTRACT_REGISTRY.require_for_host(scope.host_namespace).descriptor
    pack = replace(
        old, version=old.version + "-revoked",
        bridge_extensions=old.bridge_extensions - {FiscalCapability.SALE_PREPARE.value},
    )
    registry = ProductContractPackRegistry((DeclarativeProductFiscalContractPack(pack),))
    with db.connection() as conn:
        conn.execute(
            "UPDATE fm_fiscal_bindings SET binding_id = ? WHERE host_namespace = ? "
            "AND external_tenant_id = ? AND external_unit_id = ?",
            ("rotated-raw-binding", scope.host_namespace, TENANT, UNIT),
        )
        conn.commit()
    _configure_sale_provider(db, scope, kind, enabled=False)
    disabled = _sale_lifecycle_client(
        db, kind, issue, query, actions=actions, raw_enabled=False, registry_key=None,
        pack_registry=registry,
    )
    denied = post(disabled, "/v1/issuances", payload, "raw-after-revocation")
    assert denied.status_code == 403, denied.text
    recovered = post(disabled, "/v1/reconciliations", payload, "raw-reconcile-revoked")
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "authorized"
    assert len(issue.calls) == len(query.query_calls) == len(calls) == 1
