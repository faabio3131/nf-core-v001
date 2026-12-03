"""Exercise the authenticated authorization boundary with real and isolated packs."""

from dataclasses import replace

import pytest
from test_s2s import NOW, _authenticated, _caller, _host_scope

from kordena_fiscal.contract_packs import (
    FM_PRODUCT_CONTRACT_REGISTRY,
    SALES_CONTRACT_DESCRIPTOR,
    DeclarativeProductFiscalContractPack,
    ProductContractPackRegistry,
)
from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalBindingRegistry,
    FiscalEnvironment,
    FiscalUnitId,
)
from kordena_fiscal.security import (
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
    WorkloadAuthorizationError,
)

EXTENSIONS = (
    FiscalCapability.SALE_PREPARE, FiscalCapability.FISCAL_GOVERNANCE_READ,
    FiscalCapability.FISCAL_GOVERNANCE_PROPOSE, FiscalCapability.SALE_GOVERNED_PREPARE,
)


def check_authorization(namespace, capability, environment, *, allowed, exact=True,
                        registry=FM_PRODUCT_CONTRACT_REGISTRY):
    scope = _host_scope(namespace)
    grant = HostScopeGrant(scope.tenant_id, scope.unit_id if exact else None)
    caller = _authenticated(_caller(
        namespace=namespace, capabilities=frozenset({capability}), grants=(grant,),
    ))
    binding = FiscalAccountBinding(
        binding_id="test-binding", host_scope=scope, fiscal_account_id=FiscalAccountId("tenant"),
        fiscal_unit_id=FiscalUnitId("unit"),
    )
    audit = InMemorySecurityAuditSink()
    authorizer = S2SAuthorizer(
        bindings=FiscalBindingRegistry((binding,)), audit_sink=audit, pack_registry=registry,
    )

    def authorize():
        return authorizer.authorize(
            caller=caller, host_scope=scope, capability=capability, environment=environment,
            correlation_id="test-extension", now=NOW,
        )

    if allowed:
        request = authorize()
        assert request.scope.host_namespace == namespace
        assert request.capability is capability
        assert audit.records[-1].reason_code == "authorized"
    else:
        with pytest.raises(WorkloadAuthorizationError, match="exact homologation sales scope"):
            authorize()
        assert audit.records[-1].reason_code == "sale_prepare_scope_denied"


@pytest.mark.parametrize("capability", EXTENSIONS)
@pytest.mark.parametrize("namespace", [
    "fm.vendedor-ia", "fm.iron", "fm.kordena", "fm.campaia", "fm.novo-saas", "bling", "fm-nfcore",
])
def test_pack_authorization_matrix(namespace, capability):
    check_authorization(
        namespace, capability, FiscalEnvironment.HOMOLOGATION,
        allowed=namespace == "fm.vendedor-ia",
    )


@pytest.mark.parametrize("capability", EXTENSIONS)
@pytest.mark.parametrize(("environment", "exact"), [
    (FiscalEnvironment.PRODUCTION, True), (FiscalEnvironment.HOMOLOGATION, False),
])
def test_sales_extensions_require_exact_homologation_grant(capability, environment, exact):
    check_authorization("fm.vendedor-ia", capability, environment, exact=exact, allowed=False)


@pytest.mark.parametrize("declared", [False, True])
def test_synthetic_pack_must_declare_requested_extension(declared):
    capability = FiscalCapability.SALE_PREPARE
    descriptor = replace(
        SALES_CONTRACT_DESCRIPTOR, pack_id="synthetic", host_namespace="fm.novo-saas",
        bridge_extensions=frozenset({capability.value}) if declared else frozenset(),
    )
    registry = ProductContractPackRegistry((DeclarativeProductFiscalContractPack(descriptor),))
    check_authorization(
        descriptor.host_namespace, capability, FiscalEnvironment.HOMOLOGATION,
        registry=registry, allowed=declared,
    )
    assert not registry.host_allows_extension(descriptor.host_namespace, EXTENSIONS[1])
    assert not FM_PRODUCT_CONTRACT_REGISTRY.host_allows_extension(
        descriptor.host_namespace, capability,
    )
