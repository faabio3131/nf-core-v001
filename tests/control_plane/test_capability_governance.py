from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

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
from kordena_fiscal.control_plane import (
    AdminPrincipal,
    CapabilityControlContext,
    ControlPlaneAuthorizationError,
    ControlPlaneNotFoundError,
    ControlPlanePermission,
    DurableControlPlaneService,
    FiscalUnitRegistration,
    GovernedCapabilityReadinessService,
)
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ExecutionScope,
    FiscalAddress,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalProfile,
    FiscalValidationError,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase

NOW = datetime(2026, 9, 12, 19, 0, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


def _global_admin() -> AdminPrincipal:
    return AdminPrincipal(
        actor_id="global-admin",
        permissions=frozenset({ControlPlanePermission.ORGANIZATION_WRITE}),
        global_scope=True,
    )


def _tenant_admin(tenant_id: str = "tenant-a") -> AdminPrincipal:
    return AdminPrincipal(
        actor_id=f"admin-{tenant_id}",
        permissions=frozenset(
            {
                ControlPlanePermission.UNIT_WRITE,
                ControlPlanePermission.PROFILE_WRITE,
                ControlPlanePermission.CAPABILITY_READ,
                ControlPlanePermission.AUDIT_READ,
            }
        ),
        tenant_ids=frozenset({tenant_id}),
    )


def _database(tmp_path, name: str = "capability.sqlite3") -> SqliteFiscalDatabase:
    database = SqliteFiscalDatabase(tmp_path / name)
    assert database.initialize() == (1, 2, 3, 4, 5, 13, 14, 17, 18, 19, 22)
    return database


def _profile(
    *,
    environment: FiscalEnvironment,
    profile_id: str,
    tenant_id: str = "tenant-a",
    unit_id: str = "unit-01",
) -> FiscalProfile:
    return FiscalProfile(
        profile_id=profile_id,
        scope=ExecutionScope(
            host_namespace="fm.kordena",
            tenant_id=tenant_id,
            unit_id=unit_id,
            environment=environment,
            correlation_id=f"corr-{profile_id}",
        ),
        cnpj=Cnpj("11222333000181"),
        legal_name="Synthetic Capability Company",
        tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
        state_registration=StateRegistration(
            state_code="SP",
            number="110042490114",
        ),
        primary_cnae=CnaeCode("6202300"),
        address=FiscalAddress(
            street="Praca da Se",
            number="100",
            district="Se",
            municipality_name="Sao Paulo",
            jurisdiction=BrazilianJurisdiction(
                state_code="SP",
                municipality_ibge_code="3550308",
            ),
            postal_code="01001000",
        ),
        effective_from=NOW - timedelta(days=1),
    )


def _onboard(
    database: SqliteFiscalDatabase,
    *,
    environments: frozenset[FiscalEnvironment],
    tenant_id: str = "tenant-a",
    with_profiles: bool = True,
) -> None:
    service = DurableControlPlaneService(database, clock=_Clock())
    service.onboard_organization(
        actor=_global_admin(),
        tenant_id=tenant_id,
        legal_name=f"Synthetic {tenant_id}",
        correlation_id=f"corr-org-{tenant_id}",
    )
    service.onboard_unit(
        actor=_tenant_admin(tenant_id),
        registration=FiscalUnitRegistration(
            tenant_id=tenant_id,
            unit_id="unit-01",
            display_name="Synthetic Unit",
            enabled_environments=environments,
        ),
        correlation_id=f"corr-unit-{tenant_id}",
    )
    if with_profiles:
        for environment in environments:
            service.add_fiscal_profile(
                actor=_tenant_admin(tenant_id),
                profile=_profile(
                    environment=environment,
                    profile_id=f"profile-{environment.value}",
                    tenant_id=tenant_id,
                ),
            )


def _readiness() -> CapabilityReadinessService:
    rules = (
        JurisdictionCapabilityRule(
            rule_id="sp-nfce-hml",
            version=1,
            state_code="SP",
            municipality_ibge_code="3550308",
            document_kind=FiscalDocumentKind.NFCE,
            environment=FiscalEnvironment.HOMOLOGATION,
            capability_level=FiscalCapabilityLevel.HOMOLOGATION_READY,
            validation_mode=TechnicalValidationMode.STRICT_REJECTION,
            effective_from=NOW - timedelta(days=10),
            source_normative="synthetic certified capability rule hml",
            capabilities=frozenset(
                {
                    FiscalActionCapability.ISSUE,
                    FiscalActionCapability.QUERY,
                }
            ),
        ),
        JurisdictionCapabilityRule(
            rule_id="sp-nfce-prod-contract-only",
            version=1,
            state_code="SP",
            municipality_ibge_code="3550308",
            document_kind=FiscalDocumentKind.NFCE,
            environment=FiscalEnvironment.PRODUCTION,
            capability_level=FiscalCapabilityLevel.CONTRACT_ONLY,
            validation_mode=TechnicalValidationMode.STRICT_REJECTION,
            effective_from=NOW - timedelta(days=10),
            source_normative="synthetic production rule intentionally not approved",
            capabilities=frozenset({FiscalActionCapability.ISSUE}),
        ),
    )
    return CapabilityReadinessService(JurisdictionCapabilityMatrix(rules))


def _context(environment: FiscalEnvironment) -> CapabilityControlContext:
    return CapabilityControlContext(
        host_namespace="fm.kordena",
        tenant_id="tenant-a",
        unit_id="unit-01",
        environment=environment,
        document_kind=FiscalDocumentKind.NFCE,
        instant=NOW,
    )


def test_governed_query_delegates_to_certified_readiness_authority(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
    )
    authority = _readiness()
    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=authority,
    )

    snapshot = governed.query(
        actor=_tenant_admin(),
        context=_context(FiscalEnvironment.HOMOLOGATION),
    )
    direct = authority.query(
        jurisdiction=BrazilianJurisdiction("SP", "3550308"),
        document_kind=FiscalDocumentKind.NFCE,
        environment=FiscalEnvironment.HOMOLOGATION,
        instant=NOW,
    )

    assert snapshot == direct
    assert snapshot.readiness is FiscalCapabilityLevel.HOMOLOGATION_READY
    assert FiscalActionCapability.ISSUE in snapshot.actions


def test_governed_require_action_preserves_authority_fail_closed_semantics(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
    )
    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=_readiness(),
    )

    allowed = governed.require_action(
        actor=_tenant_admin(),
        context=_context(FiscalEnvironment.HOMOLOGATION),
        action=FiscalActionCapability.ISSUE,
    )
    assert allowed.readiness is FiscalCapabilityLevel.HOMOLOGATION_READY

    with pytest.raises(CapabilityReadinessError, match="not declared"):
        governed.require_action(
            actor=_tenant_admin(),
            context=_context(FiscalEnvironment.HOMOLOGATION),
            action=FiscalActionCapability.CANCEL,
        )


def test_control_plane_never_upgrades_production_readiness(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset(
            {FiscalEnvironment.HOMOLOGATION, FiscalEnvironment.PRODUCTION}
        ),
    )
    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=_readiness(),
    )
    context = _context(FiscalEnvironment.PRODUCTION)

    visible = governed.query(actor=_tenant_admin(), context=context)
    assert visible.readiness is FiscalCapabilityLevel.CONTRACT_ONLY

    with pytest.raises(JurisdictionCapabilityError, match="below the required"):
        governed.require_action(
            actor=_tenant_admin(),
            context=context,
            action=FiscalActionCapability.ISSUE,
        )


def test_disabled_environment_fails_before_capability_authority(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
    )
    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=_readiness(),
    )

    with pytest.raises(ControlPlaneAuthorizationError, match="environment"):
        governed.query(
            actor=_tenant_admin(),
            context=_context(FiscalEnvironment.PRODUCTION),
        )


def test_capability_query_requires_effective_profile_and_tenant_scope(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
        with_profiles=False,
    )
    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=_readiness(),
    )

    with pytest.raises(ControlPlaneNotFoundError, match="effective fiscal profile"):
        governed.query(
            actor=_tenant_admin(),
            context=_context(FiscalEnvironment.HOMOLOGATION),
        )

    outsider = _tenant_admin("tenant-b")
    with pytest.raises(ControlPlaneAuthorizationError, match="cannot access tenant"):
        governed.query(
            actor=outsider,
            context=_context(FiscalEnvironment.HOMOLOGATION),
        )


def test_capability_query_requires_explicit_read_permission(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
    )
    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=_readiness(),
    )
    actor = AdminPrincipal(
        actor_id="profile-writer-only",
        permissions=frozenset({ControlPlanePermission.PROFILE_WRITE}),
        tenant_ids=frozenset({"tenant-a"}),
    )

    with pytest.raises(ControlPlaneAuthorizationError, match="capability.read"):
        governed.query(
            actor=actor,
            context=_context(FiscalEnvironment.HOMOLOGATION),
        )


def test_capability_reads_do_not_mutate_administrative_audit_trail(tmp_path) -> None:
    database = _database(tmp_path)
    _onboard(
        database,
        environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
    )
    admin = _tenant_admin()
    durable = DurableControlPlaneService(database, clock=_Clock())
    before = durable.list_audit(actor=admin, tenant_id="tenant-a")

    governed = GovernedCapabilityReadinessService(
        unit_of_work_factory=database,
        readiness=_readiness(),
    )
    governed.query(actor=admin, context=_context(FiscalEnvironment.HOMOLOGATION))

    after = durable.list_audit(actor=admin, tenant_id="tenant-a")
    assert after == before


def test_capability_context_requires_timezone_aware_instant() -> None:
    with pytest.raises(FiscalValidationError, match="timezone-aware"):
        CapabilityControlContext(
            host_namespace="fm.kordena",
            tenant_id="tenant-a",
            unit_id="unit-01",
            environment=FiscalEnvironment.HOMOLOGATION,
            document_kind=FiscalDocumentKind.NFCE,
            instant=datetime(2026, 9, 12, 19, 0),
        )


def test_uir_empty_declarations_do_not_authorize_action() -> None:
    from kordena_fiscal.compliance.capability_declarations_v1 import CAPABILITY_DECLARATIONS
    from kordena_fiscal.compliance.jurisdiction import JurisdictionCapabilityNotDeclaredError

    assert CAPABILITY_DECLARATIONS == ()
    readiness = CapabilityReadinessService(JurisdictionCapabilityMatrix(CAPABILITY_DECLARATIONS))
    with pytest.raises(JurisdictionCapabilityNotDeclaredError):
        readiness.require_action(
            jurisdiction=BrazilianJurisdiction("SP", "3550308"),
            document_kind=FiscalDocumentKind.NFCE,
            environment=FiscalEnvironment.HOMOLOGATION,
            instant=NOW,
            action=FiscalActionCapability.QUERY,
        )


def test_uir_capability_bridge_auth_scope_and_empty_projection(tmp_path) -> None:
    import json
    from pathlib import Path

    from fastapi.testclient import TestClient
    from jsonschema import Draft202012Validator

    from kordena_fiscal.application.service import FiscalApplicationService
    from kordena_fiscal.compliance.capability_declarations_v1 import (
        CAPABILITY_DECLARATIONS,
        DECLARATION_VERSION,
    )
    from kordena_fiscal.domain import (
        FiscalAccountBinding,
        FiscalAccountId,
        FiscalUnitId,
        HostNamespace,
        HostScope,
    )
    from kordena_fiscal.runtime.capability_handler import build_capability_query_handler
    from kordena_fiscal.runtime.fiscal_runtime import (
        CanonicalBridgeRequestExecutor,
        CanonicalBridgeSecurityBoundary,
        CanonicalFiscalOperationPath,
    )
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

    database = _database(tmp_path)
    _onboard(database, environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
             with_profiles=False)
    namespace = HostNamespace("fm.kordena")
    application = FiscalApplicationService(database)
    application.register_binding(FiscalAccountBinding(
        binding_id="capability-test",
        host_scope=HostScope(namespace, "external-tenant", "external-unit"),
        fiscal_account_id=FiscalAccountId("tenant-a"),
        fiscal_unit_id=FiscalUnitId("unit-01"),
    ))
    readiness = CapabilityReadinessService(JurisdictionCapabilityMatrix(CAPABILITY_DECLARATIONS))
    path = CanonicalFiscalOperationPath(
        application,
        handlers={"queryCapabilities": build_capability_query_handler(
            database, readiness=readiness, clock=lambda: NOW,
        )},
    )
    secret = "synthetic-uir-capability-" + "x" * 32
    now = datetime.now(UTC)
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="capability-test",
        caller=CallerIdentity(
            caller_id="capability-test", host_namespace=namespace,
            capabilities=frozenset({FiscalCapability.CAPABILITIES_READ}),
            scope_grants=(HostScopeGrant("external-tenant", "external-unit"),),
        ),
        secret=secret, valid_from=now - timedelta(hours=1),
        expires_at=now + timedelta(hours=1),
    )
    security = CanonicalBridgeSecurityBoundary(
        authenticator=WorkloadAuthenticator((credential,)),
        authorizer=S2SAuthorizer(bindings=path, audit_sink=InMemorySecurityAuditSink()),
    )
    app = create_app(security=security, executor=CanonicalBridgeRequestExecutor(path))
    headers = {
        "Authorization": "Bearer " + secret,
        "X-FM-Workload-Credential-Id": "capability-test",
        "X-FM-Host-Namespace": namespace.value,
        "X-FM-Tenant-Id": "external-tenant",
        "X-FM-Unit-Id": "external-unit",
        "X-FM-Environment": "homologation",
        "X-Correlation-Id": "capability-test",
    }
    route = "/v1/capabilities/query"
    with TestClient(app, base_url="https://nfcore.test") as client:
        unauthenticated_headers = {
            name: value for name, value in headers.items()
            if name not in {"Authorization", "X-FM-Workload-Credential-Id"}
        }
        assert client.post(
            route, headers=unauthenticated_headers, json={"document_kind": "nfce"},
        ).status_code == 401
        missing = client.post(route, headers=headers, json={"document_kind": "nfce"})
        assert (missing.status_code, missing.json()["code"]) == (
            403, "CAPABILITY_PROFILE_NOT_CONFIGURED",
        )
        DurableControlPlaneService(database, clock=_Clock()).add_fiscal_profile(
            actor=_tenant_admin(),
            profile=_profile(
                environment=FiscalEnvironment.HOMOLOGATION, profile_id="synthetic-uir-profile",
            ),
        )
        for kind in ("nfe", "nfce", "nfse"):
            response = client.post(route, headers=headers, json={"document_kind": kind})
            assert response.status_code == 200, response.text
            assert response.json() == {
                "contract_version": "1.0.0",
                "readiness": "CONTRACT_ONLY",
                "capability_version": "undeclared",
                "capabilities": [],
                "correlation_id": "capability-test",
                "provenance": f"nfcore:capability-declarations:v{DECLARATION_VERSION}:undeclared",
            }
            schema = json.loads(
                (Path(__file__).resolve().parents[2] / "contracts/v2/schemas/bridge.schema.json")
                .read_text(encoding="utf-8")
            )
            Draft202012Validator({
                "$defs": schema["$defs"], "$ref": "#/$defs/queryCapabilitiesResponse",
            }).validate(response.json())
        for payload in ({}, {"document_kind": "invalid"}, {"document_kind": "nfce", "unit": "x"}):
            assert client.post(route, headers=headers, json=payload).status_code == 400
        for claim in ({"state_code": "RJ"}, {"municipality_ibge_code": "3304557"}):
            mismatch = client.post(
                route, headers=headers, json={"document_kind": "nfce", **claim},
            )
            assert (mismatch.status_code, mismatch.json()["code"]) == (
                400, "CAPABILITY_JURISDICTION_MISMATCH",
            )
        assert client.post(
            route, headers={**headers, "X-FM-Unit-Id": "other-unit"},
            json={"document_kind": "nfce"},
        ).status_code == 403
        assert client.post(
            route, headers={**headers, "X-FM-Environment": "production"},
            json={"document_kind": "nfce"},
        ).status_code == 403
