"""HTTP journeys with real pack declarations and reusable human review."""

import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from test_uir_1c2b1_service_preparation_admission import (
    HOST,
    KINDS,
    NFSE,
    NOW,
    PREPARE,
    _authenticator,
    _case,
    _pack,
    _readiness,
)
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY, SERVICE
from test_uir_1c2b3_atomic_service_preparation import _counts
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world
from test_uir_1c2b4_service_bridge_http import ROUTE, _body, _headers, _validate
from test_uir_1c2b4_service_bridge_http import _FixedClock as FixedClock

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.compliance.capability_declarations_v1 import CAPABILITY_DECLARATIONS
from kordena_fiscal.contract_packs import (
    FM_PRODUCT_CONTRACT_PACKS,
    DeclarativeProductFiscalContractPack,
    ProductContractPackRegistry,
)
from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalUnitId,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.runtime.bridge_preparation_identity import legacy_bridge_command_key
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.governed_sales_bridge import build_governed_handlers
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.native_sale_policy import sale_policy_key
from kordena_fiscal.runtime.sales_governance import CONTRACT, GovernedRegistry
from kordena_fiscal.runtime.service_preparation_handler import build_service_preparation_handler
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
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
)
from kordena_fiscal.web import create_app
from kordena_fiscal.web.fiscal_registry import create_fiscal_registry_router
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE

PROPOSE = "/v1/fiscal-registry/records/proposals"
CHANGE = "/v1/portal/fiscal-registry/change"
CASES = (
    ("fm.iron", "membership-billing", FiscalOperationKind.MEMBERSHIP),
    ("fm.iron", "recurring-membership-billing", FiscalOperationKind.RECURRING_CHARGE),
    ("fm.iron", "fitness-service-billing", FiscalOperationKind.SERVICE),
    ("fm.campaia", "service-billing", FiscalOperationKind.SERVICE),
    ("fm.campaia", "saas-billing", FiscalOperationKind.SAAS_BILLING),
    (HOST.namespace.value, _case(FiscalOperationKind.SERVICE), FiscalOperationKind.SERVICE),
)


def _provision(world, namespace):
    host = HostScope(HostNamespace(namespace), HOST.tenant_id, HOST.unit_id)
    scope = replace(world["authority"].scope, host_namespace=namespace)
    if host == HOST:
        return host, scope, "uir-synthetic-binding", world["review_data"]
    binding_id = "closure-" + namespace.replace(".", "-")
    profile = replace(world["profile"], profile_id=binding_id + "-profile", scope=scope)
    with world["db"]() as uow:
        uow.bindings.add(FiscalAccountBinding(
            binding_id=binding_id, host_scope=host,
            fiscal_account_id=FiscalAccountId(scope.tenant_id),
            fiscal_unit_id=FiscalUnitId(scope.unit_id),
        ))
        uow.control_plane.add_profile(profile)
        uow.commit()
    policy = deepcopy(world["policy"])
    policy["host_namespace"] = namespace
    policy["policy_id"] = binding_id + "-policy"
    policy["rules"][0]["selector"]["issuer_profile_id"] = profile.profile_id
    raw = json.dumps(policy, sort_keys=True).encode()
    digest = hashlib.sha256(raw).hexdigest()
    name = sale_policy_key(scope, NFSE)
    (world["root"] / (name + ".json")).write_bytes(raw)
    (world["root"] / (name + ".sha256")).write_text(digest, encoding="ascii")
    return host, scope, binding_id, world["review_data"] | {
        "issuer_profile_id": profile.profile_id,
        "policy_id": policy["policy_id"], "policy_sha256": digest,
    }


def _web(world, host, monkeypatch, *, clock=lambda: NOW):
    class ReviewClock(FixedClock):
        @classmethod
        def now(cls, tz=None):
            instant = clock()
            return instant.astimezone(tz) if tz is not None else instant.replace(tzinfo=None)

    for module in (
        "kordena_fiscal.runtime.fiscal_runtime",
        "kordena_fiscal.runtime.governed_sales_bridge",
        "kordena_fiscal.web.fiscal_registry",
    ):
        monkeypatch.setattr(module + ".datetime", ReviewClock)
    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    # Only a test-only descriptor grants S2S proposal, not Iron/CampaIA.
    pack = _pack()
    pack = DeclarativeProductFiscalContractPack(replace(
        pack.descriptor, bridge_extensions=pack.descriptor.bridge_extensions | {
            FiscalCapability.FISCAL_GOVERNANCE_PROPOSE.value,
        },
    ))
    registry = ProductContractPackRegistry((*FM_PRODUCT_CONTRACT_PACKS, pack))
    auth = _authenticator(frozenset({
        FiscalCapability.SERVICE_PREPARE, FiscalCapability.FISCAL_GOVERNANCE_PROPOSE,
    }), grants=(HostScopeGrant(host.tenant_id, host.unit_id),), namespace=host.namespace)
    readiness = _readiness(PREPARE)
    app_service = FiscalApplicationService(world["db"], capability_readiness=readiness)
    handlers = build_governed_handlers(world["db"], KEY, pack_registry=registry)
    handlers["prepareServiceSource"] = build_service_preparation_handler(
        world["db"], authenticator=auth, packs=registry, readiness=readiness,
        registry_key=KEY, clock=clock, environ={POLICY_ENV: str(world["root"])},
    )
    path = CanonicalFiscalOperationPath(app_service, handlers=handlers)
    hasher = ScryptPasswordHasher()
    password = hasher.hash("synthetic-fixture-password")
    accounts = tuple(HumanAccount(
        account_id="closure-" + role.value, email=role.value + "@example.test",
        password_hash=password, tenant_id="account", role=role, unit_ids=frozenset({"unit"}),
    ) for role in (PortalRole.OWNER, PortalRole.ACCOUNTANT))
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository(accounts),
        sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
    )
    store = InMemoryHumanMfaStore()
    mfa = HumanMfaService(store=store, encryption_key=KEY)
    app = create_app(
        security=CanonicalBridgeSecurityBoundary(
            authenticator=auth, authorizer=S2SAuthorizer(
                bindings=path, audit_sink=InMemorySecurityAuditSink(), pack_registry=registry,
            ),
        ),
        executor=CanonicalBridgeRequestExecutor(path, pack_registry=registry),
        human_identity=identity, human_mfa=mfa,
        fiscal_registry_router=create_fiscal_registry_router(
            world["db"], identity, mfa, KEY, pack_registry=registry,
        ),
    )

    def human(role, stepped=True):
        account = next(a for a in accounts if a.role is role)
        session = identity.issue_session(account, now=NOW)
        authenticated = identity.authenticate_session(session_token=session.session_token, now=NOW)
        if stepped:
            # Synthetic prior successful challenge, never a bypass in the router.
            store.record_step_up(authenticated.session_id, account.account_id, NOW)
        web = TestClient(app, base_url="https://nfcore.test")
        web.cookies.set(SESSION_COOKIE, session.session_token)
        web.cookies.set(CSRF_COOKIE, session.csrf_token)
        return web

    return TestClient(app, base_url="https://nfcore.test"), human


def _command(kind, external_id, data, *, action="propose", expected=0):
    return {
        "contract_version": CONTRACT, "kind": kind, "external_id": external_id,
        "expected_version": expected, "action": action, "data": data,
        "evidence": None if action == "propose" else "closure-review",
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    }


def _admin(web, binding, command, key):
    return web.post(CHANGE, json={
        "unit_id": "unit", "binding_id": binding, "request": command,
    }, headers={CSRF_HEADER: web.cookies[CSRF_COOKIE], "Idempotency-Key": key})


def _host_headers(host, key):
    return _headers(key) | {"X-FM-Host-Namespace": host.namespace.value}


def _approved(web, human, host, binding, proposal):
    name = proposal["external_id"]
    owner = human(PortalRole.OWNER)
    accountant = human(PortalRole.ACCOUNTANT)
    draft = web.post(PROPOSE, json=proposal, headers=_host_headers(host, "s2s-" + name))
    if host != HOST:
        assert draft.status_code == 403, draft.text
        draft = _admin(owner, binding, proposal, "owner-" + name)
    assert draft.status_code == 200, draft.text
    decision = _command(
        proposal["kind"], name, None, action="approve", expected=draft.json()["version"],
    )
    decision["expires_at"] = proposal["expires_at"]
    forged = web.post(PROPOSE, json=decision, headers=_host_headers(host, "forged-" + name))
    assert forged.status_code == 403, forged.text
    assert _admin(owner, binding, decision, "owner-approve-" + name).status_code == 403
    assert _admin(
        human(PortalRole.ACCOUNTANT, stepped=False), binding, decision, "no-mfa-" + name,
    ).status_code == 403
    approved = _admin(accountant, binding, decision, "reviewer-" + name)
    assert approved.status_code == 200, approved.text
    return {k: approved.json()[k] for k in ("external_id", "version", "pin")}


@pytest.mark.parametrize(("namespace", "use_case", "kind"), CASES)
def test_pack_review_multiple_takers_and_revocation(
    atomic_world, monkeypatch, namespace, use_case, kind,
):
    world = atomic_world
    assert CAPABILITY_DECLARATIONS == ()
    host, _scope, binding, review_data = _provision(world, namespace)
    web, human = _web(world, host, monkeypatch)
    service = _approved(
        web, human, host, binding, _command("service", "closure-service", SERVICE),
    )
    review = _approved(web, human, host, binding, _command(
        "review", "closure-review", review_data | {"service_ref": service, "use_case_id": use_case},
    ))
    payload = _body(world)
    payload["operation"]["operation_kind"] = kind.value
    payload["use_case_id"] = use_case
    payload["document"]["service_ref"] = service
    payload["review_ref"] = review
    before = _counts(world)
    results = []
    for index, tax_id in enumerate(("52998224725", "12345678909")):
        body = deepcopy(payload)
        body["operation"]["operation_reference"]["source_id"] = "closure-charge-" + str(index)
        body["document"]["recipient"]["tax_id"] = tax_id
        body["document"]["recipient"]["name"] = "Synthetic Person " + str(index)
        result = web.post(ROUTE, json=body, headers=_host_headers(host, "charge-" + str(index)))
        assert result.status_code == 200, result.text
        _validate("response", result.json())
        assert tax_id not in result.text
        assert result.json()["provenance"]["service_review_version"] == review["version"]
        results.append(result.json())
    assert len({item["document_id"] for item in results}) == 2
    persisted = _counts(world)
    assert tuple(b - a for a, b in zip(before[2:5], persisted[2:5], strict=True)) == (2, 2, 2)
    for other in KINDS:
        if other == kind:
            continue
        invalid = deepcopy(payload)
        invalid["operation"]["operation_kind"] = other.value
        result = web.post(ROUTE, json=invalid, headers=_host_headers(host, "wrong-" + other.value))
        assert result.status_code == 403, result.text
    assert _counts(world) == persisted
    revoked = _admin(human(PortalRole.ACCOUNTANT), binding, _command(
        "review", "closure-review", None, action="revoke", expected=review["version"],
    ), "revoke")
    assert revoked.status_code == 200, revoked.text
    before = _counts(world)
    for index in range(2):
        body = deepcopy(payload)
        body["operation"]["operation_reference"]["source_id"] = "revoked-charge-" + str(index)
        result = web.post(ROUTE, json=body, headers=_host_headers(host, "revoked-" + str(index)))
        assert result.status_code == 409, result.text
        assert result.json()["code"] == "SERVICE_REVIEW_REQUIRED"
    assert _counts(world) == before


@pytest.mark.parametrize("namespace", ["fm.vendedor-ia", "fm.kordena"])
def test_pack_without_service_extension_is_denied(atomic_world, monkeypatch, namespace):
    world = atomic_world
    host, _scope, _binding, _review_data = _provision(world, namespace)
    web, _human = _web(world, host, monkeypatch)
    before = _counts(world)
    result = web.post(ROUTE, json=_body(world), headers=_host_headers(host, "denied"))
    assert result.status_code == 403, result.text
    assert _counts(world) == before


def test_same_unit_cross_host_legacy_command_collision_is_fail_closed(atomic_world, monkeypatch):
    world = atomic_world
    host, scope, binding, review_data = _provision(world, "fm.iron")
    first_web, _ = _web(world, HOST, monkeypatch)
    other_web, human = _web(world, host, monkeypatch)
    service = _approved(
        other_web, human, host, binding, _command("service", "collision-service", SERVICE),
    )
    use_case = "fitness-service-billing"
    review = _approved(other_web, human, host, binding, _command(
        "review", "collision-review",
        review_data | {"service_ref": service, "use_case_id": use_case},
    ))
    payload = _body(world)
    first_scope = world["authority"].scope
    assert first_scope.identity_partition_key != scope.identity_partition_key
    assert (first_scope.tenant_id, first_scope.unit_id) == (scope.tenant_id, scope.unit_id)
    first = first_web.post(ROUTE, json=payload, headers=_host_headers(HOST, "shared-key"))
    assert first.status_code == 200, first.text
    legacy_key = legacy_bridge_command_key("shared-key")
    with world["db"]() as uow:
        receipt = deepcopy(uow.commercial.configuration_receipt(first_scope, legacy_key))
        assert receipt is not None and receipt["document_id"] == first.json()["document_id"]
    other = deepcopy(payload)
    other["use_case_id"] = use_case
    other["document"]["service_ref"] = service
    other["review_ref"] = review
    before = _counts(world)
    denied = other_web.post(ROUTE, json=other, headers=_host_headers(host, "shared-key"))
    assert denied.status_code == 409, denied.text
    assert _counts(world) == before
    with world["db"]() as uow:
        assert uow.commercial.configuration_receipt(first_scope, legacy_key) == receipt
    second = other_web.post(ROUTE, json=other, headers=_host_headers(host, "distinct-key"))
    assert second.status_code == 200, second.text
    assert second.json()["document_id"] != first.json()["document_id"]
    with world["db"]() as uow:
        assert uow.commercial.configuration_receipt(first_scope, legacy_key) == receipt


@pytest.mark.parametrize(("namespace", "use_case", "kind"), CASES)
def test_expired_review_blocks_two_new_charges_over_http(
    atomic_world, monkeypatch, namespace, use_case, kind,
):
    world = atomic_world
    host, scope, binding, review_data = _provision(world, namespace)
    now = NOW
    web, human = _web(world, host, monkeypatch, clock=lambda: now)
    service = _approved(
        web, human, host, binding, _command("service", "expiry-service", SERVICE),
    )
    expires = NOW + timedelta(minutes=5)
    proposal = _command(
        "review", "expiry-review", review_data | {"service_ref": service, "use_case_id": use_case},
    )
    proposal["expires_at"] = expires.isoformat()
    review = _approved(web, human, host, binding, proposal)
    payload = _body(world)
    payload["operation"]["operation_kind"] = kind.value
    payload["use_case_id"] = use_case
    payload["document"]["service_ref"] = service
    payload["review_ref"] = review
    # Positive control on exactly the same valid review and authenticated host.
    valid = web.post(ROUTE, json=payload, headers=_host_headers(host, "before-expiry"))
    assert valid.status_code == 200, valid.text
    _validate("response", valid.json())
    # Only the review expires, not the credential or the service record.
    now = expires + timedelta(seconds=1)
    with world["db"]() as uow:
        registry = GovernedRegistry(uow, scope, host.tenant_id, host.unit_id, KEY)
        record, _ = registry.current("review", review["external_id"])
        assert record["state"] == "approved" and record["expires_at"] == expires.isoformat()
        assert registry.approved(
            "service", service["external_id"], service["version"], service["pin"], now=now,
        )
    before = _counts(world)
    for index, tax_id in enumerate(("52998224725", "12345678909")):
        body = deepcopy(payload)
        body["operation"]["operation_reference"]["source_id"] = "expired-charge-" + str(index)
        body["document"]["recipient"]["tax_id"] = tax_id
        body["document"]["recipient"]["name"] = "Synthetic Expired Taker " + str(index)
        _validate("request", body)
        result = web.post(ROUTE, json=body, headers=_host_headers(host, "expired-" + str(index)))
        assert result.status_code == 409, result.text
        assert result.json()["code"] == "SERVICE_REVIEW_REQUIRED"
        assert tax_id not in result.text
        assert _counts(world) == before
