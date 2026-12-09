"""R2 acceptance: first-dispatch revocation, source integrity and lifecycle fences."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi import HTTPException
from test_nfv1_nfse_preparation_recovery import _NfseQueryProvider
from test_uir_1c2b1_service_preparation_admission import GRANT, HOST, NOW, PREPARE, _readiness
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY
from test_uir_1c2b3_atomic_service_preparation import _counts
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world
from test_uir_1c2b4_service_bridge_http import _headers, _PendingGateway
from test_uir_1c2b5_provenance_integrity import _keys, _ledger_snapshot
from test_uir_1e_service_lifecycle import CAPS, ISSUE, RECONCILE, _client, _issue, _prepared

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.gateway import AuthorizationStatus
from kordena_fiscal.runtime.atomic_service_preparation import _provenance_seal_key
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalFiscalOperationPath,
    CanonicalPortalOperationExecutor,
)
from kordena_fiscal.runtime.sales_governance import GovernedRegistry
from kordena_fiscal.security.s2s import FiscalCapability, HostScopeGrant

ROUTES = ("issuances", "reconciliations")


def _fixtures():
    return (
        _PendingGateway(), _NfseQueryProvider(AuthorizationStatus.AUTHORIZED),
        _readiness(PREPARE, ISSUE, RECONCILE),
    )


def _revoke(world, kind):
    with world["db"]() as uow:
        ref = getattr(world["intent"], kind)
        GovernedRegistry(
            uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY,
        ).change(
            kind=kind, external_id=ref.external_id, expected=ref.version,
            action="revoke", data=None, actor="synthetic-reviewer", evidence="revoked",
            expires_at=NOW + timedelta(hours=1), now=NOW,
            command="r2-revoke-" + kind, human=True,
        )
        uow.commit()


@pytest.mark.parametrize("changed", ["review", "service", "provider", "profile", "policy"])
def test_first_issue_revalidates_current_authority(atomic_world, monkeypatch, changed):
    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if changed in {"review", "service"}:
            _revoke(world, changed)
        elif changed == "policy":
            (world["root"] / (world["name"] + ".sha256")).write_text(
                "0" * 64, encoding="ascii",
            )
        else:
            with world["db"]() as uow:
                if changed == "provider":
                    uow.commercial.put_provider_binding(
                        replace(world["binding"], enabled=False),
                    )
                else:
                    profile = world["profile"]
                    uow.control_plane.supersede_profile(profile, replace(
                        profile, version=profile.version + 1, effective_from=NOW,
                    ))
                uow.commit()
        before, ledger = _counts(world), _ledger_snapshot(world)
        result = client.post("/v1/issuances", json=doc, headers=_headers("blocked"))
        assert result.status_code == 409, result.text
        assert result.json()["code"] == "SERVICE_ISSUE_CONFLICT"
        assert _counts(world) == before and _ledger_snapshot(world) == ledger
        assert issuance.calls == issuance.preflight_calls == query.calls == 0


def test_revoke_during_preflight_blocks_durable_claim(atomic_world, monkeypatch):
    world = atomic_world
    issuance, query, readiness = _fixtures()

    def revoke_after_preview(request):
        issuance.preflight_calls += 1
        _revoke(world, "review")

    monkeypatch.setattr(issuance, "validate_pre_dispatch", revoke_after_preview)
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        before = _counts(world)
        result = client.post("/v1/issuances", json=doc, headers=_headers("race"))
        assert result.status_code == 409, result.text
        assert issuance.calls == 0 and issuance.preflight_calls == 1
        assert _counts(world)[1:] == before[1:]
        with world["db"]() as uow:
            assert uow.lifecycle.get(doc["document_id"]).state.value == "ready_to_transmit"


@pytest.mark.parametrize("operation", ROUTES)
@pytest.mark.parametrize("denial", [
    "wildcard", "no-grant", "body-authority", "no-extension", "no-pack-action",
    "foreign-unit", "foreign-tenant", "foreign-pack", "production",
])
def test_lifecycle_denies_scope_and_pack_before_io(atomic_world, monkeypatch, operation, denial):
    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if operation == "reconciliations":
            _issue(client, doc)
    before, ledger = _counts(world), _ledger_snapshot(world)
    expected_calls = int(operation == "reconciliations")
    capability = FiscalCapability.ISSUE if operation == "issuances" else FiscalCapability.RECONCILE
    action = ISSUE if operation == "issuances" else RECONCILE
    caps = CAPS - {capability} if denial == "no-grant" else CAPS
    grants = (HostScopeGrant(HOST.tenant_id),) if denial == "wildcard" else (GRANT,)
    actions = {PREPARE, ISSUE, RECONCILE} - {action} if denial == "no-pack-action" else None
    headers = _headers("denied-r2")
    if denial == "body-authority":
        doc = doc | {"authority": {"tenant": HOST.tenant_id}}
    if denial == "foreign-unit":
        headers["X-FM-Unit-Id"] = "foreign-unit"
    if denial == "foreign-tenant":
        headers["X-FM-Tenant-Id"] = "foreign-tenant"
    if denial == "foreign-pack":
        headers["X-FM-Host-Namespace"] = "fm.foreign-synthetic"
    if denial == "production":
        headers["X-FM-Environment"] = "production"
    with _client(
        world, monkeypatch, readiness, issuance, query, caps=caps, grants=grants,
        actions=actions, extension=denial != "no-extension",
    ) as client:
        result = client.post(f"/v1/{operation}", json=doc, headers=headers)
        assert result.status_code == (400 if denial == "body-authority" else 403), result.text
    assert issuance.calls == issuance.preflight_calls == expected_calls and query.calls == 0
    assert _counts(world) == before and _ledger_snapshot(world) == ledger


@pytest.mark.parametrize("operation", ROUTES)
@pytest.mark.parametrize("field", ["fingerprint", "binding_id", "request_fingerprint", "policy_id"])
def test_tampered_source_receipt_blocks_lifecycle(atomic_world, monkeypatch, operation, field):
    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if operation == "reconciliations":
            _issue(client, doc)
        scope, key = _keys(world)
        with world["db"]() as uow:
            receipt = uow.commercial.configuration_receipt(scope, key)
            assert receipt is not None
            assert uow.commercial.replace_configuration_receipt(
                scope, key, receipt, dict(receipt) | {field: "corrupt"},
            )
            uow.commit()
        before, ledger = _counts(world), _ledger_snapshot(world)
        result = client.post(f"/v1/{operation}", json=doc, headers=_headers("corrupt"))
        assert result.status_code == 503, result.text
        assert _counts(world) == before and _ledger_snapshot(world) == ledger
        assert issuance.calls == int(operation == "reconciliations") and query.calls == 0


@pytest.mark.parametrize("operation", ROUTES)
@pytest.mark.parametrize("missing", ["source", "source-incomplete", "seal"])
def test_missing_source_or_seal_is_not_repaired(atomic_world, monkeypatch, operation, missing):
    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if operation == "reconciliations":
            _issue(client, doc)
        scope, key = _keys(world)
        if missing == "seal":
            key = _provenance_seal_key(key)
        sql = (
            "UPDATE fm_configuration_commands SET result_json = NULL"
            if missing == "source-incomplete" else "DELETE FROM fm_configuration_commands"
        )
        with world["db"].connection() as conn:
            conn.execute(
                sql + " WHERE tenant_id = ? AND unit_id = ? AND environment = ?"
                " AND command_key = ?",
                (scope.tenant_id, scope.unit_id, scope.environment.value, key),
            )
            conn.commit()
        before, ledger = _counts(world), _ledger_snapshot(world)
        result = client.post(f"/v1/{operation}", json=doc, headers=_headers("missing"))
        assert result.status_code == 503, result.text
        assert _counts(world) == before and _ledger_snapshot(world) == ledger
        assert issuance.calls == int(operation == "reconciliations") and query.calls == 0


def test_state_conflicts_are_not_authority_outages(atomic_world, monkeypatch):
    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        before = _counts(world)
        result = client.post("/v1/reconciliations", json=doc, headers=_headers("too-early"))
        assert result.status_code == 409, result.text
        assert result.json()["code"] == "SERVICE_RECONCILE_CONFLICT"
        missing = {"document_id": "native-service-" + "0" * 40}
        for operation in ROUTES:
            result = client.post(f"/v1/{operation}", json=missing, headers=_headers("missing"))
            assert result.status_code == 409, result.text
        assert _counts(world) == before and issuance.calls == query.calls == 0


@pytest.mark.parametrize("operation_id", ["issueFiscalDocument", "reconcileFiscalOperation"])
def test_portal_cannot_accept_governed_service_reference(atomic_world, operation_id):
    world = atomic_world
    path = CanonicalFiscalOperationPath(FiscalApplicationService(world["db"]))
    executor = CanonicalPortalOperationExecutor(unit_of_work_factory=world["db"], path=path)
    before = _counts(world)
    with pytest.raises(HTTPException) as exc:
        executor.validate_prepared(
            operation_id=operation_id, scope=world["authority"].scope,
            payload={"document_id": "native-service-" + "0" * 40}, idempotency_key="portal",
        )
    assert exc.value.status_code == 403
    assert _counts(world) == before


@pytest.mark.parametrize("operation", ROUTES)
def test_concurrent_lifecycle_never_retransmits(atomic_world, monkeypatch, operation):
    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if operation == "reconciliations":
            _issue(client, doc)
        barrier = Barrier(2)
        before = _counts(world)

        def call(n):
            barrier.wait(timeout=20)
            return client.post(f"/v1/{operation}", json=doc, headers=_headers(f"race-{n}"))

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(call, (1, 2)))
        assert all(x.status_code in {200, 202, 409} for x in results), [x.text for x in results]
        assert any(x.status_code == (202 if operation == "issuances" else 200) for x in results)
        assert issuance.calls == 1
        assert query.calls == 0 if operation == "issuances" else query.calls in {1, 2}
        assert _counts(world)[:5] == before[:5]


@pytest.mark.parametrize("operation", ROUTES)
@pytest.mark.parametrize("foreign", ["tenant", "unit", "pack"])
def test_authenticated_foreign_binding_cannot_resolve_document(
    atomic_world, monkeypatch, operation, foreign,
):
    # Authenticate the *other* legitimate binding, not just spoof a header.
    from test_uir_1c2b4_service_bridge_http import _lifecycle_packs

    from kordena_fiscal.contract_packs import (
        FM_PRODUCT_CONTRACT_PACKS,
        DeclarativeProductFiscalContractPack,
        ProductContractPackRegistry,
    )
    from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
    from kordena_fiscal.domain import (
        FiscalAccountBinding,
        FiscalAccountId,
        FiscalUnitId,
        HostNamespace,
        HostScope,
    )

    world = atomic_world
    issuance, query, readiness = _fixtures()
    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        if operation == "reconciliations":
            _issue(client, doc)
    tenant = "other-account" if foreign == "tenant" else "account"
    unit = "other-unit" if foreign != "pack" else "unit"
    namespace = HostNamespace("fm.foreign-synthetic") if foreign == "pack" else HOST.namespace
    host = HostScope(namespace, "other-external-tenant", "other-external-unit")
    with world["db"]() as uow:
        if tenant != "account":
            uow.control_plane.add_organization(FiscalOrganization(tenant, "Other synthetic"))
        if unit != "unit":
            uow.control_plane.add_unit(FiscalUnitRegistration(
                tenant, unit, "Other synthetic", frozenset({world["authority"].scope.environment}),
            ))
        uow.bindings.add(FiscalAccountBinding(
            binding_id="other-synthetic-binding", host_scope=host,
            fiscal_account_id=FiscalAccountId(tenant), fiscal_unit_id=FiscalUnitId(unit),
        ))
        uow.commit()
    packs = _lifecycle_packs(world)
    if foreign == "pack":
        descriptor = packs.require_for_host(HOST.namespace.value).descriptor
        packs = ProductContractPackRegistry((
            *FM_PRODUCT_CONTRACT_PACKS,
            DeclarativeProductFiscalContractPack(replace(
                descriptor, pack_id="foreign-synthetic", host_namespace=namespace.value,
            )),
        ))
    headers = _headers("foreign-binding")
    headers.update({
        "X-FM-Host-Namespace": namespace.value,
        "X-FM-Tenant-Id": host.tenant_id,
        "X-FM-Unit-Id": host.unit_id,
    })
    before, ledger = _counts(world), _ledger_snapshot(world)
    with _client(
        world, monkeypatch, readiness, issuance, query,
        grants=(HostScopeGrant(host.tenant_id, host.unit_id),),
        namespace=namespace, packs_override=packs,
    ) as client:
        result = client.post(f"/v1/{operation}", json=doc, headers=headers)
        assert result.status_code in {403, 409}, result.text
    assert _counts(world) == before and _ledger_snapshot(world) == ledger
    assert issuance.calls == int(operation == "reconciliations") and query.calls == 0


def test_expired_review_blocks_first_dispatch(atomic_world, monkeypatch):
    from datetime import datetime

    world = atomic_world
    issuance, query, readiness = _fixtures()

    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            instant = NOW + timedelta(days=2)
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    with _client(world, monkeypatch, readiness, issuance, query) as client:
        doc = _prepared(client, world)
        before = _counts(world)
        monkeypatch.setattr("kordena_fiscal.runtime.provider_issuance_handler.datetime", Later)
        result = client.post("/v1/issuances", json=doc, headers=_headers("expired"))
        assert result.status_code == 409, result.text
        assert _counts(world) == before
        assert issuance.calls == issuance.preflight_calls == 0
