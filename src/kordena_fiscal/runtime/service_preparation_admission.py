"""Read-only admission for generic service preparation (ADR-UIR-002, 1C-2b-1).

The caller must already have passed the canonical S2S boundary. This helper
revalidates durable binding, effective profile, pack and explicit PREPARE
readiness. It does not prepare, reserve, persist, transmit or authorize ISSUE.
The future mutation must repeat the relevant checks in its transaction.
"""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime

from kordena_fiscal.compliance import (
    CapabilityReadinessService,
    CapabilityReadinessSnapshot,
    FiscalActionCapability,
    FiscalCapabilityLevel,
)
from kordena_fiscal.contract_packs import (
    ProductContractPackRegistry,
    ProductMutationPreflight,
    ProductMutationPreflightError,
    validate_product_mutation_preflight,
)
from kordena_fiscal.control_plane.capability import (
    CapabilityControlContext,
    resolve_capability_jurisdiction,
)
from kordena_fiscal.domain import FiscalDocumentKind, FiscalEnvironment
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import AuthorizedFiscalRequest, FiscalCapability


def validate_service_preparation_admission(
    authorized: AuthorizedFiscalRequest,
    *,
    unit_of_work_factory: FiscalUnitOfWorkFactory,
    registry: ProductContractPackRegistry,
    readiness: CapabilityReadinessService,
    use_case_id: str,
    operation_kind: FiscalOperationKind,
    idempotency_key: str,
    instant: datetime,
    unit_of_work: FiscalUnitOfWork | None = None,
) -> CapabilityReadinessSnapshot:
    """Admit an exact, authenticated NFS-e preparation context, without mutation."""

    if not isinstance(authorized, AuthorizedFiscalRequest):
        raise ProductMutationPreflightError("authenticated fiscal authority is required")
    scope = authorized.scope
    host = authorized.host_scope
    identity = authorized.caller.identity
    if (
        host is None
        or identity.host_namespace != host.namespace
        or scope.host_namespace != host.namespace.value
        or scope.correlation_id != authorized.correlation_id
        or scope.environment is not FiscalEnvironment.HOMOLOGATION
        or scope.environment not in identity.environments
    ):
        raise ProductMutationPreflightError("exact homologation fiscal scope is required")
    namespace = host.namespace.value
    granted = (
        authorized.capability is FiscalCapability.SERVICE_PREPARE
        and FiscalCapability.SERVICE_PREPARE in identity.capabilities
        and registry.host_allows_extension(namespace, FiscalCapability.SERVICE_PREPARE)
        and any(
            grant.tenant_id == host.tenant_id and grant.unit_id == host.unit_id
            for grant in identity.scope_grants
        )
    )
    if not granted:
        raise ProductMutationPreflightError("service preparation capability is not granted")
    pack = registry.require_for_host(namespace)
    with (nullcontext(unit_of_work) if unit_of_work is not None else unit_of_work_factory()) as uow:
        binding = uow.bindings.resolve(host)
        resolved = binding.to_execution_scope(
            environment=scope.environment, correlation_id=scope.correlation_id,
        )
    if resolved != scope:
        raise ProductMutationPreflightError("durable fiscal binding differs from authorized scope")

    context = CapabilityControlContext(
        host_namespace=namespace, tenant_id=scope.tenant_id, unit_id=scope.unit_id,
        environment=scope.environment, document_kind=FiscalDocumentKind.NFSE, instant=instant,
    )
    jurisdiction = resolve_capability_jurisdiction(
        unit_of_work_factory, context=context, unit_of_work=unit_of_work,
    )
    snapshot = readiness.require_action(
        jurisdiction=jurisdiction, document_kind=context.document_kind,
        environment=context.environment, instant=context.instant,
        action=FiscalActionCapability.PREPARE,
    )
    validate_product_mutation_preflight(
        ProductMutationPreflight(
            pack_id=pack.descriptor.pack_id, host_namespace=namespace, use_case_id=use_case_id,
            operation_kind=operation_kind, document_kind=context.document_kind,
            fiscal_action=FiscalActionCapability.PREPARE,
            scope_headers={
                "X-FM-Host-Namespace": namespace,
                "X-FM-Tenant-Id": host.tenant_id,
                "X-FM-Unit-Id": host.unit_id,
                "X-FM-Environment": scope.environment.value,
                "X-Correlation-Id": authorized.correlation_id,
            },
            idempotency_key=idempotency_key,
            fiscal_binding_resolved=resolved == scope,
            capability_granted=granted,
            readiness_granted=(
                snapshot.readiness >= FiscalCapabilityLevel.HOMOLOGATION_READY
                and FiscalActionCapability.PREPARE in snapshot.actions
            ),
        ),
        registry=registry,
    )
    return snapshot
