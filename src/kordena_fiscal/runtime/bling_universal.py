"""ERP-08: adapt the canonical Bling installation to the universal registry.

No new tenant authority, credential store, route, queue or fiscal executor.
The native manifest describes existing provider operations; resolution is
an additional fail-closed contract gate, never sufficient authorization.
"""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.domain import (
    ExecutionScope,
    FiscalEnvironment,
    FiscalValidationError,
    HostScope,
)
from kordena_fiscal.integrations.bling_contracts import (
    BlingInstallationState,
    BlingInstallationView,
)
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
    ResolvedErpConnector,
)
from kordena_fiscal.persistence.bling_installations import BlingInstallationRepository

# Independently pinned, reviewed bytes from the versioned repository artifact.
BLING_MANIFEST_SHA256 = "69d74168f5a59149d76c0b39f456fcc3fec5b53dfb5f61131a5f699f4b2198de"
BLING_OPENAPI_SHA256 = "acadd51a045644fd8f87577f3f89cfdfaef9449c8372d93b78173f35536486bb"
BLING_KEY = ErpConnectorKey("bling", "Bling ERP", "v3")


@lru_cache(maxsize=1)
def bling_native_registry() -> ErpConnectorRegistry:
    """Build a frozen native catalog; keep ERP-03 reference fixture historical."""
    raw = files("kordena_fiscal.integrations").joinpath(
        "erp_contracts", "bling-native-v3.json",
    ).read_bytes()
    return ErpConnectorRegistry(
        [(raw, BLING_MANIFEST_SHA256)],
        approved_source_contracts={"bling-v3-openapi": BLING_OPENAPI_SHA256},
    )


def require_bling_declared_operation(operation: str) -> None:
    """Validate the pinned native contract without claiming an active grant."""
    descriptor = bling_native_registry().require(BLING_KEY)
    if descriptor.engine != "native_bling_v3":
        raise ErpRegistryError("Native Bling adapter is not declared")
    descriptor.require_operation(operation)


def require_bling_installation_binding(
    installations: BlingInstallationRepository,
    application: FiscalApplicationService,
    scope: ExecutionScope,
    expected: BlingInstallationView,
) -> HostScope:
    """Resolve the existing binding, including inactive onboarding/history."""
    if scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise ErpRegistryError("Bling fiscal environment is not supported")
    host = installations.host_binding(expected.installation_id)
    if host is None or scope.host_namespace != host.namespace.value:
        raise ErpRegistryError("Bling installation binding unavailable")
    try:
        current = installations.get_for_scope(scope, expected.installation_id)
        resolved = application.resolve_scope(
            host, environment=scope.environment, correlation_id=scope.correlation_id,
        )
    except FiscalValidationError:
        raise ErpRegistryError("Bling installation binding unavailable") from None
    if current != expected or resolved != scope:
        raise ErpRegistryError("Bling installation binding changed")
    if installations.host_binding(expected.installation_id) != host:
        raise ErpRegistryError("Bling installation binding changed")
    if installations.get_for_scope(scope, expected.installation_id) != expected:
        raise ErpRegistryError("Bling installation revision changed")
    return host


def require_bling_oauth_setup(
    installations: BlingInstallationRepository,
    application: FiscalApplicationService,
    scope: ExecutionScope,
    expected: BlingInstallationView,
) -> None:
    """Authorization-code bootstrap is not an active runtime selection."""
    require_bling_declared_operation("verify_oauth_company")
    require_bling_installation_binding(installations, application, scope, expected)


class BlingUniversalInstallationAuthority:
    """Read-only projection of the existing exact installation and host binding."""

    def __init__(
        self,
        installations: BlingInstallationRepository,
        application: FiscalApplicationService,
        expected: BlingInstallationView,
    ) -> None:
        self._installations = installations
        self._application = application
        self._expected = expected

    def resolve_active(self, scope: ExecutionScope) -> ErpInstallationSelection | None:
        current = self._expected
        if current.state is not BlingInstallationState.CONNECTED:
            return None
        try:
            host = require_bling_installation_binding(
                self._installations, self._application, scope, current,
            )
        except FiscalValidationError:
            return None
        status = self._installations.status_mapping_for_scope(scope, current.installation_id)
        operations = {"fetch_order", "verify_oauth_company", "receive_order_event"}
        if status is not None:
            operations.add("set_status")
        # A status/policy transition or pause invalidates the entire selection.
        if self._installations.get_for_scope(scope, current.installation_id) != current:
            return None
        if self._installations.host_binding(current.installation_id) != host:
            return None
        descriptor = bling_native_registry().require(BLING_KEY)
        binding = ErpInstallationBinding(
            scope=scope,
            provider=BLING_KEY.provider,
            product=BLING_KEY.product,
            product_version=BLING_KEY.product_version,
            installation_id=current.installation_id,
            # These are existing host-account/unit binding IDs, NOT claims of
            # a second provider account/physical branch or a new fiscal identity.
            external_account_id=host.tenant_id,
            external_company_id=current.company_id,
            external_branch_id=host.unit_id,
        )
        return ErpInstallationSelection(
            binding=binding,
            manifest_sha256=descriptor.manifest_sha256,
            configuration_profile=descriptor.configuration_profile,
            configuration_reference=current.installation_id,
            configuration_revision=current.revision,
            enabled_operations=frozenset(operations),
            active=True,
        )


def require_bling_operation(
    installations: BlingInstallationRepository,
    application: FiscalApplicationService,
    scope: ExecutionScope,
    expected: BlingInstallationView,
    operation: str,
) -> ResolvedErpConnector:
    """Gate existing native paths without enabling generic sandbox execution."""
    runtime = ErpConnectorRuntime(
        bling_native_registry(),
        BlingUniversalInstallationAuthority(installations, application, expected),
    )
    result = runtime.resolve(scope, expected.installation_id, operation)
    if result.descriptor.engine != "native_bling_v3" or result.descriptor.key != BLING_KEY:
        raise ErpRegistryError("Native Bling adapter is not declared")
    return result
