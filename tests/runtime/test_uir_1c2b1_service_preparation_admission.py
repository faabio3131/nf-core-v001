"""UIR-001 / 1C-2b-1: admission only, with durable synthetic authority."""

import json
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.compliance import (
    CapabilityReadinessError,
    CapabilityReadinessService,
    FiscalActionCapability,
    FiscalCapabilityLevel,
    JurisdictionCapabilityError,
    JurisdictionCapabilityMatrix,
    JurisdictionCapabilityRule,
    TechnicalValidationMode,
)
from kordena_fiscal.compliance.capability_declarations_v1 import CAPABILITY_DECLARATIONS
from kordena_fiscal.contract_packs import (
    FM_PRODUCT_CONTRACT_PACKS,
    DeclarativeProductFiscalContractPack,
    ProductContractPackDescriptor,
    ProductContractPackRegistry,
    ProductMutationPreflight,
    ProductMutationPreflightError,
    ProductOperationContractError,
    ProductUseCaseDescriptor,
    validate_product_mutation_preflight,
)
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.control_plane.capability import CapabilityProfileNotFoundError
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ExecutionScope,
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalAddress,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalProfile,
    FiscalUnitId,
    HostNamespace,
    HostScope,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.runtime.capability_handler import build_capability_query_handler
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.service_preparation_admission import (
    validate_service_preparation_admission,
)
from kordena_fiscal.security.s2s import (
    CallerIdentity,
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
    WorkloadAuthenticator,
    WorkloadAuthorizationError,
    WorkloadCredentialRecord,
)
from kordena_fiscal.web import create_app

NOW = datetime(2026, 12, 4, 12, tzinfo=UTC)
HML = FiscalEnvironment.HOMOLOGATION
PROD = FiscalEnvironment.PRODUCTION
NFSE = FiscalDocumentKind.NFSE
PREPARE = FiscalActionCapability.PREPARE
EXTENSION = FiscalCapability.SERVICE_PREPARE
NAMESPACE = HostNamespace("fm.uir-synthetic")
HOST = HostScope(NAMESPACE, "external-tenant", "external-unit")
GRANT = HostScopeGrant(HOST.tenant_id, HOST.unit_id)
KINDS = (
    FiscalOperationKind.MEMBERSHIP,
    FiscalOperationKind.SUBSCRIPTION,
    FiscalOperationKind.SERVICE,
    FiscalOperationKind.RECURRING_CHARGE,
    FiscalOperationKind.SAAS_BILLING,
)
ROOT = Path(__file__).resolve().parents[2]
SECRET = "synthetic-uir-preparation-" + "x" * 32


def _case(kind):
    return "billing-" + kind.value.replace("_", "-")


def _pack(extension=True):
    return DeclarativeProductFiscalContractPack(ProductContractPackDescriptor(
        pack_id="uir-synthetic",
        host_namespace=NAMESPACE.value,
        use_cases=tuple(
            ProductUseCaseDescriptor(
                use_case_id=_case(kind),
                operation_kinds=frozenset({kind}),
                document_kinds=frozenset({NFSE}),
                fiscal_actions=frozenset({PREPARE}),
            )
            for kind in KINDS
        ),
        bridge_extensions=frozenset({EXTENSION.value}) if extension else frozenset(),
    ))


def _registry(extension=True):
    return ProductContractPackRegistry((*FM_PRODUCT_CONTRACT_PACKS, _pack(extension)))


def _readiness(*actions, level=FiscalCapabilityLevel.HOMOLOGATION_READY,
               environment=HML, empty=False):
    rules = () if empty else (JurisdictionCapabilityRule(
        rule_id="synthetic-nfse-preparation",
        version=1,
        state_code="SP",
        municipality_ibge_code="3550308",
        document_kind=NFSE,
        environment=environment,
        capability_level=level,
        validation_mode=TechnicalValidationMode.STRICT_REJECTION,
        effective_from=NOW - timedelta(days=1),
        source_normative="synthetic:test-only",
        capabilities=frozenset(actions),
    ),)
    return CapabilityReadinessService(JurisdictionCapabilityMatrix(rules))


@pytest.fixture
def database(tmp_path):
    filename = tmp_path / "uir-admission.sqlite"
    db = SqliteFiscalDatabase(filename)
    db.initialize()
    with db() as uow:
        uow.control_plane.add_organization(FiscalOrganization("account", "Synthetic"))
        uow.control_plane.add_unit(FiscalUnitRegistration(
            "account", "unit", "Synthetic", frozenset({HML}),
        ))
        uow.bindings.add(FiscalAccountBinding(
            binding_id="uir-synthetic-binding",
            host_scope=HOST,
            fiscal_account_id=FiscalAccountId("account"),
            fiscal_unit_id=FiscalUnitId("unit"),
        ))
        uow.control_plane.add_profile(FiscalProfile(
            profile_id="uir-profile",
            scope=ExecutionScope("account", "unit", HML, "setup", NAMESPACE.value),
            cnpj=Cnpj("11222333000181"),
            legal_name="Synthetic Capability Company",
            tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
            state_registration=StateRegistration(state_code="SP", number="110042490114"),
            primary_cnae=CnaeCode("6202300"),
            address=FiscalAddress(
                street="Praca da Se", number="100", district="Se",
                municipality_name="Sao Paulo",
                jurisdiction=BrazilianJurisdiction("SP", "3550308"),
                postal_code="01001000",
            ),
            effective_from=NOW - timedelta(days=1),
        ))
        uow.commit()
    yield db, filename


def _contents(filename):
    with sqlite3.connect(filename) as connection:
        return tuple(connection.iterdump())


def _authenticator(capabilities=frozenset({EXTENSION, FiscalCapability.CAPABILITIES_READ}),
                   grants=(GRANT,), namespace=NAMESPACE):
    identity = CallerIdentity(
        caller_id="synthetic-uir-caller",
        host_namespace=namespace,
        capabilities=capabilities,
        scope_grants=grants,
    )
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="synthetic-uir-credential",
        caller=identity,
        secret=SECRET,
        valid_from=NOW - timedelta(hours=1),
        expires_at=NOW + timedelta(hours=1),
    )
    return WorkloadAuthenticator((credential,))


def _authorized(db, registry, *, capabilities=frozenset({EXTENSION}),
                grants=(GRANT,), environment=HML, host=HOST,
                namespace=NAMESPACE, capability=EXTENSION):
    caller = _authenticator(capabilities, grants, namespace).authenticate(
        credential_id="synthetic-uir-credential",
        presented_secret=SECRET,
        now=NOW,
    )
    return S2SAuthorizer(
        bindings=CanonicalFiscalOperationPath(FiscalApplicationService(db)),
        audit_sink=InMemorySecurityAuditSink(),
        pack_registry=registry,
    ).authorize(
        caller=caller, host_scope=host, environment=environment,
        capability=capability, correlation_id="uir-admission", now=NOW,
    )


def _admit(db, registry, readiness, authority, kind=FiscalOperationKind.SERVICE,
           key="source-command", use_case=None, instant=NOW):
    return validate_service_preparation_admission(
        authority, unit_of_work_factory=db, registry=registry, readiness=readiness,
        use_case_id=use_case or _case(kind), operation_kind=kind,
        idempotency_key=key, instant=instant,
    )


@pytest.mark.parametrize("kind", KINDS)
def test_registered_synthetic_pack_uses_same_readiness_and_no_mutation(database, kind):
    db, filename = database
    registry = _registry()
    readiness = _readiness(PREPARE)
    authority = _authorized(db, registry)
    before = _contents(filename)
    snapshot = _admit(db, registry, readiness, authority, kind)
    assert snapshot.public_capabilities == ("nfse", "prepare")
    assert snapshot.readiness is FiscalCapabilityLevel.HOMOLOGATION_READY
    with pytest.raises(CapabilityReadinessError, match="issue"):
        readiness.require_action(
            jurisdiction=snapshot.jurisdiction, document_kind=NFSE,
            environment=HML, instant=NOW, action=FiscalActionCapability.ISSUE,
        )
    assert _contents(filename) == before


@pytest.mark.parametrize("readiness, error", [
    (_readiness(empty=True), JurisdictionCapabilityError),
    (_readiness(PREPARE, level=FiscalCapabilityLevel.CONTRACT_ONLY),
     JurisdictionCapabilityError),
    (_readiness(FiscalActionCapability.ISSUE), CapabilityReadinessError),
    (_readiness(PREPARE, environment=PROD), JurisdictionCapabilityError),
])
def test_readiness_denial_leaves_durable_state_unchanged(database, readiness, error):
    db, filename = database
    registry = _registry()
    authority = _authorized(db, registry)
    before = _contents(filename)
    with pytest.raises(error):
        _admit(db, registry, readiness, authority)
    assert _contents(filename) == before


@pytest.mark.parametrize("options, extension", [
    ({"capabilities": frozenset({FiscalCapability.ISSUE})}, True),
    ({"grants": (HostScopeGrant(HOST.tenant_id),)}, True),
    ({"grants": (HostScopeGrant(),)}, True),
    ({"environment": PROD}, True),
    ({}, False),
    ({"namespace": HostNamespace("fm.unregistered")}, True),
])
def test_s2s_rejects_ungranted_extension_scope_or_environment(database, options, extension):
    db, filename = database
    before = _contents(filename)
    with pytest.raises(WorkloadAuthorizationError):
        _authorized(db, _registry(extension), **options)
    assert _contents(filename) == before


def test_preflight_rejects_mismatched_durable_scope_issuance_and_missing_key(database):
    db, filename = database
    registry = _registry()
    authority = _authorized(db, registry)
    before = _contents(filename)
    wrong_scope = replace(authority, scope=replace(authority.scope, unit_id="other"))
    for candidate in (wrong_scope, replace(authority, capability=FiscalCapability.ISSUE)):
        with pytest.raises(ProductMutationPreflightError):
            _admit(db, registry, _readiness(PREPARE), candidate)
    with pytest.raises(ProductMutationPreflightError, match="idempotency"):
        _admit(db, registry, _readiness(PREPARE), authority, key=" ")
    with pytest.raises(ProductOperationContractError):
        _admit(db, registry, _readiness(PREPARE), authority,
               FiscalOperationKind.SALE, use_case=_case(FiscalOperationKind.SERVICE))
    with pytest.raises(CapabilityProfileNotFoundError):
        _admit(db, registry, _readiness(PREPARE), authority,
               instant=NOW - timedelta(days=2))
    assert _contents(filename) == before


def _declared_preflight(pack, use_case):
    descriptor = pack.descriptor
    return ProductMutationPreflight(
        pack_id=descriptor.pack_id,
        host_namespace=descriptor.host_namespace,
        use_case_id=use_case.use_case_id,
        operation_kind=next(iter(use_case.operation_kinds)),
        document_kind=NFSE,
        fiscal_action=PREPARE,
        scope_headers={
            "X-FM-Host-Namespace": descriptor.host_namespace,
            "X-FM-Tenant-Id": "synthetic-tenant",
            "X-FM-Unit-Id": "synthetic-unit",
            "X-FM-Environment": HML.value,
            "X-Correlation-Id": "synthetic-correlation",
        },
        idempotency_key="synthetic-command",
        fiscal_binding_resolved=True,
        capability_granted=True,
        readiness_granted=True,
    )


def test_only_approved_existing_pack_use_cases_receive_prepare():
    registry = _registry()
    for pack_id, expected in (
        ("iron", {"membership-billing", "recurring-membership-billing", "fitness-service-billing"}),
        ("campaia", {"service-billing", "saas-billing"}),
    ):
        pack = registry.require(pack_id)
        assert pack.descriptor.bridge_extensions == frozenset({EXTENSION.value})
        assert {case.use_case_id for case in pack.descriptor.use_cases} == expected
        for case in pack.descriptor.use_cases:
            assert PREPARE in case.fiscal_actions
            assert FiscalOperationKind.SUBSCRIPTION not in case.operation_kinds
            validate_product_mutation_preflight(_declared_preflight(pack, case), registry=registry)
    for pack in FM_PRODUCT_CONTRACT_PACKS:
        if pack.descriptor.pack_id not in {"iron", "campaia"}:
            assert EXTENSION.value not in pack.descriptor.bridge_extensions
            assert all(PREPARE not in case.fiscal_actions for case in pack.descriptor.use_cases)


def test_prepare_preflight_refuses_truthy_non_boolean_and_undeclared_extension():
    pack = _pack()
    valid = _declared_preflight(pack, pack.descriptor.use_cases[0])
    for field in ("fiscal_binding_resolved", "capability_granted", "readiness_granted"):
        for value in (False, "true"):
            with pytest.raises(ProductMutationPreflightError):
                validate_product_mutation_preflight(
                    replace(valid, **{field: value}), registry=_registry(),
                )
    with pytest.raises(ProductMutationPreflightError):
        validate_product_mutation_preflight(valid, registry=_registry(False))
    with pytest.raises(ProductMutationPreflightError):
        validate_product_mutation_preflight(
            replace(valid, scope_headers={**valid.scope_headers, "X-FM-Environment": PROD.value}),
            registry=_registry(),
        )


@pytest.mark.parametrize("declared", [False, True])
def test_real_query_endpoint_matches_schema_and_does_not_enable_preparation_route(
    database, declared,
):
    db, filename = database
    assert CAPABILITY_DECLARATIONS == ()
    registry = _registry()
    readiness = _readiness(PREPARE, empty=not declared)
    path = CanonicalFiscalOperationPath(
        FiscalApplicationService(db),
        handlers={"queryCapabilities": build_capability_query_handler(
            db, readiness=readiness, clock=lambda: NOW,
        )},
    )
    # The HTTP boundary uses its own clock; synthetic credentials are valid at that instant.
    actual_now = datetime.now(UTC)
    caller = CallerIdentity(
        caller_id="synthetic-query", host_namespace=NAMESPACE,
        capabilities=frozenset({FiscalCapability.CAPABILITIES_READ}), scope_grants=(GRANT,),
    )
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="synthetic-query", caller=caller, secret=SECRET,
        valid_from=actual_now - timedelta(hours=1), expires_at=actual_now + timedelta(hours=1),
    )
    app = create_app(
        security=CanonicalBridgeSecurityBoundary(
            authenticator=WorkloadAuthenticator((credential,)),
            authorizer=S2SAuthorizer(
                bindings=path, audit_sink=InMemorySecurityAuditSink(), pack_registry=registry,
            ),
        ),
        executor=CanonicalBridgeRequestExecutor(path),
    )
    headers = {
        "Authorization": "Bearer " + SECRET,
        "X-FM-Workload-Credential-Id": "synthetic-query",
        "X-FM-Host-Namespace": NAMESPACE.value,
        "X-FM-Tenant-Id": HOST.tenant_id,
        "X-FM-Unit-Id": HOST.unit_id,
        "X-FM-Environment": HML.value,
        "X-Correlation-Id": "uir-query",
    }
    before = _contents(filename)
    with TestClient(app, base_url="https://nfcore.test") as client:
        response = client.post(
            "/v1/capabilities/query", headers=headers, json={"document_kind": "nfse"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["capabilities"] == (["nfse", "prepare"] if declared else [])
    assert body["readiness"] == ("HOMOLOGATION_READY" if declared else "CONTRACT_ONLY")
    for path_name, definition in (
        ("contracts/v2/schemas/bridge.schema.json", "queryCapabilitiesResponse"),
        ("contracts/v1/schemas/fm-fiscal.schema.json", "CapabilityResponse"),
    ):
        schema = json.loads((ROOT / path_name).read_text(encoding="utf-8"))
        Draft202012Validator({
            "$defs": schema["$defs"], "$ref": "#/$defs/" + definition,
        }).validate(body)
    spec = json.loads((ROOT / "contracts/v2/openapi.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "contracts/v2/manifest.json").read_text(encoding="utf-8"))
    # 1C-2b-4: exposure of the contract is not an operational grant.
    from kordena_fiscal.runtime.service_preparation_handler import build_service_preparation_handler

    route_path = "/v1/services/preparations"
    operation = spec["paths"][route_path]["post"]
    assert operation["operationId"] == "prepareServiceSource"
    assert operation["x-runtime-availability"] == "conditional"
    assert any(
        getattr(route, "path", "") == route_path
        and "POST" in (getattr(route, "methods", None) or ())
        for route in app.routes
    )
    assert manifest["prepared_issuance"]["service_preparation"]["availability"] == "conditional"
    payload = json.loads(
        (ROOT / "contracts/v2/examples/prepareServiceSource.request.json").read_text("utf-8")
    )
    payload["use_case_id"] = _case(FiscalOperationKind.MEMBERSHIP)
    mutation_headers = headers | {"Idempotency-Key": "conditional-service-preparation"}
    with TestClient(app, base_url="https://nfcore.test") as client:
        unauthenticated = client.post(
            route_path, json=payload,
            headers=mutation_headers | {"Authorization": "Bearer invalid-synthetic-secret"},
        )
        assert unauthenticated.status_code == 401
        assert unauthenticated.json()["code"] == "WORKLOAD_AUTHENTICATION_FAILED"
        unauthorized = client.post(route_path, json=payload, headers=mutation_headers)
        assert unauthorized.status_code == 403
        assert unauthorized.json()["code"] == "WORKLOAD_AUTHORIZATION_FAILED"
    assert _contents(filename) == before

    # A correctly authenticated service grant still cannot override the
    # actual empty capability matrix, even with the handler configured.
    service_credential = WorkloadCredentialRecord.from_secret(
        credential_id="synthetic-service-preparation",
        caller=replace(caller, capabilities=frozenset({EXTENSION})),
        secret=SECRET,
        valid_from=actual_now - timedelta(hours=1),
        expires_at=actual_now + timedelta(hours=1),
    )
    authenticator = WorkloadAuthenticator((service_credential,))
    default_readiness = CapabilityReadinessService(
        JurisdictionCapabilityMatrix(CAPABILITY_DECLARATIONS),
    )
    configured_path = CanonicalFiscalOperationPath(
        FiscalApplicationService(db, capability_readiness=default_readiness),
        handlers={"prepareServiceSource": build_service_preparation_handler(
            db, authenticator=authenticator, packs=registry, readiness=default_readiness,
            registry_key=bytes(range(32)), clock=lambda: actual_now, environ={},
        )},
    )
    configured_app = create_app(
        security=CanonicalBridgeSecurityBoundary(
            authenticator=authenticator,
            authorizer=S2SAuthorizer(
                bindings=configured_path, audit_sink=InMemorySecurityAuditSink(),
                pack_registry=registry,
            ),
        ),
        executor=CanonicalBridgeRequestExecutor(configured_path, pack_registry=registry),
    )
    with TestClient(configured_app, base_url="https://nfcore.test") as client:
        blocked = client.post(
            route_path, json=payload,
            headers=mutation_headers | {
                "X-FM-Workload-Credential-Id": "synthetic-service-preparation",
            },
        )
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "SERVICE_PREPARATION_SCOPE_DENIED"
    assert manifest["prepared_issuance"]["unavailable_preparation"]["status"] == "indispon\u00edvel"
    assert _contents(filename) == before
