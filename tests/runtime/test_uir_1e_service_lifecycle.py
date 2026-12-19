"""1E candidate: source-bound ISSUE and independent recovery through the existing Bridge."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from test_nfv1_nfse_preparation_recovery import _NfseQueryProvider
from test_uir_1c2b1_service_preparation_admission import (
    EXTENSION,
    GRANT,
    HOST,
    NOW,
    PREPARE,
    _authenticator,
    _readiness,
)
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY
from test_uir_1c2b3_atomic_service_preparation import _counts
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world
from test_uir_1c2b4_service_bridge_http import (
    ROUTE,
    _body,
    _FixedClock,
    _headers,
    _lifecycle_packs,
    _PendingGateway,
)
from test_uir_1c2b5_provenance_integrity import _keys, _ledger_snapshot

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.compliance.capability_declarations_v1 import CAPABILITY_DECLARATIONS
from kordena_fiscal.gateway import AuthorizationStatus
from kordena_fiscal.issuance import NfseGatewayClient, NfseQueryClient
from kordena_fiscal.operations import FakeFiscalOperationsGateway, FiscalOperationsClient
from kordena_fiscal.runtime.atomic_service_preparation import _provenance_seal_key
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.provider_operation_wiring import build_provider_operation_handlers
from kordena_fiscal.runtime.sales_governance import GovernedRegistry
from kordena_fiscal.runtime.service_preparation_handler import build_service_preparation_handler
from kordena_fiscal.security.s2s import (
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
)
from kordena_fiscal.web import create_app

ISSUE = FiscalActionCapability.ISSUE
RECONCILE = FiscalActionCapability.RECONCILE
CAPS = frozenset({EXTENSION, FiscalCapability.ISSUE, FiscalCapability.RECONCILE})


def _client(
    world, monkeypatch, readiness, issuance, query, *, caps=CAPS, grants=(GRANT,),
    actions=None, extension=True, namespace=HOST.namespace, packs_override=None,
):
    monkeypatch.setattr("kordena_fiscal.runtime.fiscal_runtime.datetime", _FixedClock)
    monkeypatch.setattr("kordena_fiscal.runtime.provider_issuance_handler.datetime", _FixedClock)
    auth = _authenticator(caps, grants, namespace)
    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    packs = packs_override or _lifecycle_packs(world, actions=actions, extension=extension)
    application = FiscalApplicationService(
        world["db"], capability_readiness=readiness, service_registry_key=KEY,
    )
    handlers = build_provider_operation_handlers(
        FiscalOperationsClient(FakeFiscalOperationsGateway()),
        application=application,
        prepared_nfse_gateway=NfseGatewayClient(issuance),
        prepared_nfse_query_client=NfseQueryClient(query),
        archive_retention=RetentionPolicyMetadata("uir-1e", 1),
    )
    handlers["prepareServiceSource"] = build_service_preparation_handler(
        world["db"], authenticator=auth, packs=packs, readiness=readiness,
        registry_key=KEY, clock=lambda: NOW, environ={POLICY_ENV: str(world["root"])},
    )
    path = CanonicalFiscalOperationPath(application, handlers=handlers)
    return TestClient(create_app(
        security=CanonicalBridgeSecurityBoundary(
            authenticator=auth,
            authorizer=S2SAuthorizer(
                bindings=path, audit_sink=InMemorySecurityAuditSink(),
                pack_registry=packs,
            ),
        ),
        executor=CanonicalBridgeRequestExecutor(path, pack_registry=packs),
    ), base_url="https://nfcore.test")


def _prepared(client, world):
    result = client.post(ROUTE, json=_body(world), headers=_headers())
    assert result.status_code == 200, result.text
    return {"document_id": result.json()["document_id"]}


def _issue(client, doc):
    response = client.post("/v1/issuances", json=doc, headers=_headers("issue"))
    assert response.status_code == 202, response.text
    assert response.json()["recovery_required"]


@pytest.mark.parametrize("status", [
    AuthorizationStatus.AUTHORIZED, AuthorizationStatus.REJECTED, AuthorizationStatus.PENDING,
])
def test_bound_recovery_after_recomposition_and_review_revocation(
    atomic_world, monkeypatch, status,
):
    world = atomic_world
    issuance = _PendingGateway()
    query = _NfseQueryProvider(status)
    readiness = _readiness(PREPARE, ISSUE, RECONCILE)
    assert CAPABILITY_DECLARATIONS == ()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        _issue(client, doc)
    with world["db"]() as uow:
        review = world["intent"].review
        GovernedRegistry(uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY).change(
            kind="review", external_id=review.external_id, expected=review.version,
            action="revoke", data=None, actor="synthetic-reviewer", evidence="revoked",
            expires_at=NOW + timedelta(hours=1), now=NOW, command="revoke-1e", human=True,
        )
        uow.commit()
    before = _counts(world)
    ledger = _ledger_snapshot(world)
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        result = client.post("/v1/reconciliations", json=doc, headers=_headers("reconcile"))
        assert result.status_code == 200, result.text
        body = result.json()
        assert body["query_status"] == status.value
        expected = "transmitting" if status is AuthorizationStatus.PENDING else status.value
        assert body["status"] == expected
        assert issuance.calls == query.calls == 1
        assert _counts(world)[:5] == before[:5] and _ledger_snapshot(world) == ledger
        if status is not AuthorizationStatus.PENDING:
            replay = client.post("/v1/reconciliations", json=doc, headers=_headers("new-key"))
            assert replay.status_code == 200, replay.text
            assert replay.json()["status"] == expected and replay.json()["replay"]
            assert query.calls == 1 and issuance.calls == 1


@pytest.mark.parametrize("denial", ["undeclared", "wildcard", "no-grant", "body-authority"])
def test_independent_recovery_denial_is_read_only(atomic_world, monkeypatch, denial):
    world = atomic_world
    issuance = _PendingGateway()
    query = _NfseQueryProvider(AuthorizationStatus.AUTHORIZED)
    readiness = _readiness(PREPARE, ISSUE, RECONCILE)
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        _issue(client, doc)
    before = _counts(world)
    ledger = _ledger_snapshot(world)
    caps = CAPS - {FiscalCapability.RECONCILE} if denial == "no-grant" else CAPS
    grants = (HostScopeGrant(HOST.tenant_id),) if denial == "wildcard" else (GRANT,)
    if denial == "undeclared":
        readiness = _readiness(PREPARE, ISSUE)
    if denial == "body-authority":
        doc = doc | {"authority": {"tenant": HOST.tenant_id}}
    with _client(
        world, monkeypatch, readiness, issuance, query, caps=caps, grants=grants,
    ) as client:
        result = client.post("/v1/reconciliations", json=doc, headers=_headers("denied"))
        assert result.status_code == (400 if denial == "body-authority" else 403), result.text
        if denial == "undeclared":
            assert result.json()["code"] == "SERVICE_RECONCILE_NOT_DECLARED"
    assert issuance.calls == 1 and query.calls == 0
    assert _counts(world) == before and _ledger_snapshot(world) == ledger


@pytest.mark.parametrize("operation", ["issuances", "reconciliations"])
def test_corrupted_origin_seal_denies_before_provider_io(atomic_world, monkeypatch, operation):
    world = atomic_world
    issuance = _PendingGateway()
    query = _NfseQueryProvider(AuthorizationStatus.AUTHORIZED)
    readiness = _readiness(PREPARE, ISSUE, RECONCILE)
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if operation == "reconciliations":
            _issue(client, doc)
        scope, source_key = _keys(world)
        key = _provenance_seal_key(source_key)
        with world["db"]() as uow:
            original = uow.commercial.configuration_receipt(scope, key)
            assert original is not None
            assert uow.commercial.replace_configuration_receipt(scope, key, original, {})
            uow.commit()
        before = _counts(world)
        ledger = _ledger_snapshot(world)
        result = client.post(f"/v1/{operation}", json=doc, headers=_headers("invalid-seal"))
        assert result.status_code == 503, result.text
        assert "seal" not in result.text.lower()
        assert _counts(world) == before and _ledger_snapshot(world) == ledger
        expected = int(operation == "reconciliations")
        assert issuance.calls == issuance.preflight_calls == expected and query.calls == 0
