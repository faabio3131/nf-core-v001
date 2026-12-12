"""ERP-08: adapt the canonical Bling installation to the universal registry.

No new tenant authority, credential store, route, queue or fiscal executor.
The native manifest describes existing provider operations; resolution is
an additional fail-closed contract gate, never sufficient authorization.
"""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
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
        if scope.environment is not FiscalEnvironment.HOMOLOGATION:
            return None
        expected = self._expected
        # Derive the namespace from the canonical installation, not a new
        # product-name branch. Reject foreign scopes before the scoped read.
        host = self._installations.host_binding(expected.installation_id)
        if host is None or scope.host_namespace != host.namespace.value:
            return None
        current = self._installations.get_for_scope(scope, expected.installation_id)
        if (
            current is None or current != expected
            or current.state is not BlingInstallationState.CONNECTED
        ):
            return None
        if self._application.resolve_scope(
            host, environment=scope.environment, correlation_id=scope.correlation_id,
        ) != scope:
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
