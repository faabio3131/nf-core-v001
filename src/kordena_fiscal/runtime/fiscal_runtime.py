"""Canonical fiscal ingress adapters for the FM NFCORE runtime.

Bridge and Portal translate their trusted authority into one application execution path.
No provider, secret, production grant, or synthetic fiscal result is created here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status

from kordena_fiscal.application.service import (
    GOVERNED_SERVICE_DOCUMENT_PREFIX,
    NATIVE_SALE_DOCUMENT_PREFIX,
    FiscalApplicationService,
)
from kordena_fiscal.compliance import CapabilityReadinessError
from kordena_fiscal.compliance.jurisdiction import (
    JurisdictionCapabilityAmbiguityError,
    JurisdictionCapabilityError,
)
from kordena_fiscal.contract_packs import FM_PRODUCT_CONTRACT_REGISTRY, ProductContractPackRegistry
from kordena_fiscal.domain import (
    ElectronicInvoiceModel,
    ExecutionScope,
    FiscalEnvironment,
    FiscalValidationError,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.operations import InutilizationRequest
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.human_identity import AuthenticatedHuman
from kordena_fiscal.security.s2s import (
    AuthorizedFiscalRequest,
    FiscalCapability,
    S2SAuthorizer,
    WorkloadAuthenticationError,
    WorkloadAuthenticator,
    WorkloadAuthorizationError,
    WorkloadRateLimitError,
)
from kordena_fiscal.tenant_access import bind_tenant, system_access
from kordena_fiscal.web.app import (
    AuthorizedBridgeContext,
    BridgeExecutionResult,
    BridgeHttpContext,
    HttpContractError,
)

FiscalOperationHandler = Callable[
    [ExecutionScope, Mapping[str, Any], str | None],
    Mapping[str, Any],
]


@dataclass(frozen=True, slots=True)
class PreflightFiscalOperationHandler:
    execute: FiscalOperationHandler
    preflight: Callable[[ExecutionScope, Mapping[str, Any], str | None], None]

    def __call__(
        self, scope: ExecutionScope, payload: Mapping[str, Any], key: str | None
    ) -> Mapping[str, Any]:
        return self.execute(scope, payload, key)


_CAPABILITY_BY_OPERATION: dict[str, FiscalCapability] = {
    "queryArchiveReference": FiscalCapability.ARCHIVE_READ,
    "cancelFiscalDocument": FiscalCapability.CANCEL,
    "cancelExtremaNfse": FiscalCapability.CANCEL,
    "cancelCajamarNfse": FiscalCapability.CANCEL,
    "cancelOsascoNfse": FiscalCapability.CANCEL,
    "cancelBarueriNfse": FiscalCapability.CANCEL,
    "cancelJundiaiNfse": FiscalCapability.CANCEL,
    "cancelGuarulhosNfse": FiscalCapability.CANCEL,
    "substituteJundiaiNfse": FiscalCapability.CANCEL,
    "substituteGuarulhosNfse": FiscalCapability.CANCEL,
    "cancelSantanaNfse": FiscalCapability.CANCEL,
    "cancelNationalNfse": FiscalCapability.CANCEL,
    "substituteSantanaNfse": FiscalCapability.CANCEL,
    "inspectCajamarNfseCancellation": FiscalCapability.RECONCILE,
    "reconcileNationalNfseCancellation": FiscalCapability.RECONCILE,
    "reconcileSantanaNfseCancellation": FiscalCapability.RECONCILE,
    "reconcileSantanaNfseSubstitution": FiscalCapability.RECONCILE,
    "reconcileJundiaiNfseCancellation": FiscalCapability.RECONCILE,
    "reconcileGuarulhosNfseCancellation": FiscalCapability.RECONCILE,
    "substituteBarueriNfse": FiscalCapability.CANCEL,
    "reconcileBarueriNfseCancellation": FiscalCapability.RECONCILE,
    "substituteOsascoNfse": FiscalCapability.CANCEL,
    "substituteExtremaNfse": FiscalCapability.CANCEL,
    "reviewCajamarSubstitution": FiscalCapability.CANCEL,
    "queryCapabilities": FiscalCapability.CAPABILITIES_READ,
    "inutilizeFiscalRange": FiscalCapability.INUTILIZE,
    "issueFiscalDocument": FiscalCapability.ISSUE,
    "prepareSalesSource": FiscalCapability.SALE_PREPARE,
    "prepareServiceSource": FiscalCapability.SERVICE_PREPARE,
    "readGovernedFiscalRecord": FiscalCapability.FISCAL_GOVERNANCE_READ,
    "proposeGovernedFiscalRecord": FiscalCapability.FISCAL_GOVERNANCE_PROPOSE,
    "prepareGovernedSalesSource": FiscalCapability.SALE_GOVERNED_PREPARE,
    "queryFiscalDocument": FiscalCapability.QUERY,
    "reconcileFiscalOperation": FiscalCapability.RECONCILE,
    "prepareIronA1Delegation": FiscalCapability.CERTIFICATE_DELEGATE,
    "readIronA1Status": FiscalCapability.CERTIFICATE_STATUS_READ,
    "withdrawIronA1": FiscalCapability.CERTIFICATE_WITHDRAW,
}

_GOVERNED_BRIDGE_OPERATIONS = frozenset({
    "readGovernedFiscalRecord", "proposeGovernedFiscalRecord", "prepareGovernedSalesSource",
})


_BRIDGE_STATUS_BY_OPERATION: dict[str, int] = {
    "queryArchiveReference": 200,
    "cancelFiscalDocument": 202,
    "cancelExtremaNfse": 202,
    "cancelCajamarNfse": 202,
    "cancelOsascoNfse": 202,
    "cancelBarueriNfse": 202,
    "cancelJundiaiNfse": 202,
    "cancelGuarulhosNfse": 202,
    "substituteJundiaiNfse": 202,
    "substituteGuarulhosNfse": 202,
    "cancelSantanaNfse": 202,
    "cancelNationalNfse": 202,
    "substituteSantanaNfse": 202,
    "inspectCajamarNfseCancellation": 200,
    "reconcileNationalNfseCancellation": 200,
    "reconcileSantanaNfseCancellation": 200,
    "reconcileSantanaNfseSubstitution": 200,
    "reconcileJundiaiNfseCancellation": 200,
    "reconcileGuarulhosNfseCancellation": 200,
    "substituteBarueriNfse": 202,
    "reconcileBarueriNfseCancellation": 200,
    "substituteOsascoNfse": 202,
    "substituteExtremaNfse": 202,
    "reviewCajamarSubstitution": 200,
    "queryCapabilities": 200,
    "inutilizeFiscalRange": 202,
    "issueFiscalDocument": 202,
    "prepareSalesSource": 200,
    "prepareServiceSource": 200,
    "readGovernedFiscalRecord": 200,
    "proposeGovernedFiscalRecord": 200,
    "prepareGovernedSalesSource": 200,
    "queryFiscalDocument": 200,
    "reconcileFiscalOperation": 200,
}


class FiscalRuntimeUnavailableError(RuntimeError):
    """Raised when a canonical operation has no real execution dependency configured."""


class CanonicalFiscalOperationPath:
    """Single runtime dispatcher shared by Bridge and Portal ingress adapters.

    The dispatcher owns no fiscal business rule. It delegates durable scope resolution to
    ``FiscalApplicationService`` and delegates individual operations only to explicitly
    injected handlers. Missing handlers remain fail-closed rather than fabricating a
    synthetic provider/runtime result.
    """

    def __init__(
        self,
        application: FiscalApplicationService,
        *,
        handlers: Mapping[str, FiscalOperationHandler] | None = None,
    ) -> None:
        self._application = application
        supplied = dict(handlers or {})
        unknown = set(supplied) - set(_CAPABILITY_BY_OPERATION)
        if unknown:
            raise FiscalValidationError(
                "unsupported canonical fiscal operation handler: " + ", ".join(sorted(unknown))
            )
        self._handlers = supplied

    @property
    def configured_operations(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))

    def execution_scope(
        self,
        host_scope: HostScope,
        *,
        environment: FiscalEnvironment,
        correlation_id: str,
    ) -> ExecutionScope:
        return self._application.resolve_scope(
            host_scope,
            environment=environment,
            correlation_id=correlation_id,
        )

    def validate_prepared(
        self,
        *,
        operation_id: str,
        scope: ExecutionScope,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> None:
        """Read-only opt-in validation before a Portal intent is persisted."""
        handler = self._handlers.get(operation_id)
        if handler is None:
            raise FiscalRuntimeUnavailableError("canonical fiscal operation is not configured")
        preflight = getattr(handler, "preflight", None)
        if callable(preflight):
            preflight(scope, payload, idempotency_key)

    def execute(
        self,
        *,
        operation_id: str,
        scope: ExecutionScope,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> Mapping[str, Any]:
        if operation_id not in _CAPABILITY_BY_OPERATION:
            raise FiscalValidationError("unsupported canonical fiscal operation")
        handler = self._handlers.get(operation_id)
        if handler is None:
            raise FiscalRuntimeUnavailableError(
                f"canonical fiscal operation is not configured: {operation_id}"
            )
        result = handler(scope, payload, idempotency_key)
        if not isinstance(result, Mapping):
            raise FiscalValidationError("fiscal operation handler must return a mapping")
        return result


class CanonicalBridgeSecurityBoundary:
    """Authenticate workload identity and bind untrusted host headers to fiscal scope."""

    def __init__(
        self,
        *,
        authenticator: WorkloadAuthenticator,
        authorizer: S2SAuthorizer,
    ) -> None:
        self._authenticator = authenticator
        self._authorizer = authorizer

    def authorize(
        self,
        *,
        operation_id: str,
        context: BridgeHttpContext,
    ) -> AuthorizedBridgeContext:
        # Substitution is a high-impact human-approved two-document workflow.
        # Workload CANCEL scope alone must never confer ISSUE authority.
        if operation_id in {
            "substituteExtremaNfse", "cancelCajamarNfse",
            "reviewCajamarSubstitution", "cancelOsascoNfse",
            "substituteOsascoNfse",
            "cancelBarueriNfse", "substituteBarueriNfse",
            "cancelJundiaiNfse", "substituteJundiaiNfse",
            "cancelGuarulhosNfse", "substituteGuarulhosNfse",
            "cancelSantanaNfse", "substituteSantanaNfse",
            "cancelNationalNfse",
        }:
            raise HttpContractError(
                403, "HUMAN_SUBSTITUTION_REQUIRED",
                "NFS-e replacement requires authorized human fiscal review",
                context.correlation_id,
            )
        capability = _CAPABILITY_BY_OPERATION.get(operation_id)
        if capability is None:
            raise HttpContractError(
                404,
                "UNKNOWN_FISCAL_OPERATION",
                "Fiscal operation is not supported by the canonical runtime",
                context.correlation_id,
            )
        try:
            host_scope = HostScope(
                namespace=HostNamespace(context.host_namespace),
                tenant_id=context.tenant_id,
                unit_id=context.unit_id,
            )
            environment = FiscalEnvironment(context.environment)
        except (FiscalValidationError, ValueError) as exc:
            raise HttpContractError(
                400,
                "INVALID_FISCAL_SCOPE",
                "Fiscal host scope is invalid",
                context.correlation_id,
            ) from exc

        now = datetime.now(UTC)
        try:
            caller = self._authenticator.authenticate(
                credential_id=context.credential_id,
                presented_secret=context.presented_secret,
                now=now,
            )
        except WorkloadAuthenticationError as exc:
            raise HttpContractError(
                401,
                "WORKLOAD_AUTHENTICATION_FAILED",
                "Workload credential is not usable",
                context.correlation_id,
            ) from exc

        try:
            # The host tenant becomes the fiscal tenant only through the exact
            # binding: resolve it as a named system path, then act as that tenant.
            with system_access("binding_resolution"):
                authorized = self._authorizer.authorize(
                    caller=caller,
                    host_scope=host_scope,
                    environment=environment,
                    capability=capability,
                    correlation_id=context.correlation_id,
                    causation_id=context.causation_id,
                    now=now,
                )
        except WorkloadRateLimitError as exc:
            raise HttpContractError(
                429,
                "WORKLOAD_RATE_LIMITED",
                "Workload rate limit exceeded",
                context.correlation_id,
            ) from exc
        except WorkloadAuthorizationError as exc:
            raise HttpContractError(
                403,
                "WORKLOAD_AUTHORIZATION_FAILED",
                "Workload is not authorized for requested fiscal scope",
                context.correlation_id,
            ) from exc
        except FiscalValidationError as exc:
            raise HttpContractError(
                403,
                "FISCAL_BINDING_REQUIRED",
                "Exact fiscal binding is not available for requested scope",
                context.correlation_id,
            ) from exc

        bind_tenant(authorized.scope.tenant_id)
        return AuthorizedBridgeContext(
            authority=authorized,
            correlation_id=authorized.correlation_id,
        )


class CanonicalBridgeRequestExecutor:
    """Translate an authorized Bridge request into the shared canonical path."""

    def __init__(
        self, path: CanonicalFiscalOperationPath, *,
        pack_registry: ProductContractPackRegistry = FM_PRODUCT_CONTRACT_REGISTRY,
    ) -> None:
        self._path = path
        self._pack_registry = pack_registry

    def execute(
        self,
        *,
        operation_id: str,
        authorized: AuthorizedBridgeContext,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> BridgeExecutionResult:
        authority = authorized.authority
        if not isinstance(authority, AuthorizedFiscalRequest):
            raise HttpContractError(
                403,
                "INVALID_FISCAL_AUTHORITY",
                "Bridge authority is not a canonical authorized fiscal request",
                authorized.correlation_id,
            )
        if operation_id in {"issueFiscalDocument", "reconcileFiscalOperation"} and (
            {"operation", "document", "contract_version"} & payload.keys()
        ):
            raise HttpContractError(
                400, "CONTRACT_MIGRATION_REQUIRED",
                "Use preparação + document_id; ver contracts/v2.",
                authorized.correlation_id,
            )
        if operation_id == "prepareSalesSource":
            source = payload.get("source")
            host_scope = authority.host_scope
            if (
                authority.capability is not FiscalCapability.SALE_PREPARE
                or host_scope is None
                or not self._pack_registry.host_allows_extension(
                    authority.scope.host_namespace, authority.capability,
                )
                or authority.scope.environment is not FiscalEnvironment.HOMOLOGATION
                or not isinstance(source, dict)
                or source.get("tenant_id") != host_scope.tenant_id
                or source.get("unit_id") != host_scope.unit_id
            ):
                raise HttpContractError(
                    403, "SALES_PREPARATION_SCOPE_DENIED",
                    "Source scope must match authorized host tenant and unit",
                    authorized.correlation_id,
                )
        document_id = payload.get("document_id")
        sale_lifecycle = (
            operation_id in {"issueFiscalDocument", "reconcileFiscalOperation"}
            and isinstance(document_id, str)
            and document_id.startswith(NATIVE_SALE_DOCUMENT_PREFIX)
        )
        governed_lifecycle = (
            operation_id in {"issueFiscalDocument", "reconcileFiscalOperation"}
            and isinstance(document_id, str)
            and document_id.startswith(GOVERNED_SERVICE_DOCUMENT_PREFIX)
        ) or sale_lifecycle
        lifecycle_family = "SALE" if sale_lifecycle else "SERVICE"
        governed_issue = governed_lifecycle and operation_id == "issueFiscalDocument"
        if "legacy_preparation" in payload and not (
            sale_lifecycle and operation_id == "reconcileFiscalOperation"
        ):
            raise HttpContractError(
                400, "INVALID_FISCAL_REQUEST", "Historical preparation is recovery-only",
                authorized.correlation_id,
            )
        if governed_lifecycle:
            if set(payload) != {"document_id"} and not (
                sale_lifecycle and operation_id == "reconcileFiscalOperation"
                and set(payload) == {"document_id", "legacy_preparation"}
                and isinstance(payload["legacy_preparation"], Mapping)
            ):
                raise HttpContractError(
                    400, "INVALID_FISCAL_REQUEST", "Only document_id is accepted",
                    authorized.correlation_id,
                )
            host = authority.host_scope
            if (
                host is None
                or authority.capability is not _CAPABILITY_BY_OPERATION[operation_id]
                or authority.scope.environment is not FiscalEnvironment.HOMOLOGATION
                or not (
                    (
                        operation_id == "reconcileFiscalOperation"
                        or any(
                            self._pack_registry.host_allows_extension(
                                authority.scope.host_namespace, capability,
                            )
                            for capability in (
                                FiscalCapability.SALE_PREPARE,
                                FiscalCapability.SALE_GOVERNED_PREPARE,
                            )
                        )
                    ) if sale_lifecycle else self._pack_registry.host_allows_extension(
                        authority.scope.host_namespace, FiscalCapability.SERVICE_PREPARE,
                    )
                )
                or not any(
                    grant.tenant_id == host.tenant_id and grant.unit_id == host.unit_id
                    for grant in authority.caller.identity.scope_grants
                )
            ):
                raise HttpContractError(
                    403, f"{lifecycle_family}_LIFECYCLE_SCOPE_DENIED",
                    "Exact authenticated lifecycle scope required",
                    authorized.correlation_id,
                )
            # Only this trusted executor constructs the pack declaration envelope.
            pack = self._pack_registry.require_for_host(host.namespace.value).descriptor
            payload = {"request": dict(payload), "authority": authority, "pack": pack}
        if operation_id == "prepareServiceSource":
            if (
                authority.host_scope is None
                or authority.capability is not FiscalCapability.SERVICE_PREPARE
                or authority.scope.environment is not FiscalEnvironment.HOMOLOGATION
                or not self._pack_registry.host_allows_extension(
                    authority.scope.host_namespace, authority.capability,
                )
            ):
                raise HttpContractError(
                    403, "SERVICE_PREPARATION_SCOPE_DENIED",
                    "Exact authenticated service preparation scope required",
                    authorized.correlation_id,
                )
            payload = {"request": dict(payload), "authority": authority}
        if operation_id in _GOVERNED_BRIDGE_OPERATIONS:
            host_scope = authority.host_scope
            if (
                host_scope is None
                or authority.capability is not _CAPABILITY_BY_OPERATION[operation_id]
                or not self._pack_registry.host_allows_extension(
                    authority.scope.host_namespace, authority.capability,
                )
                or authority.scope.environment is not FiscalEnvironment.HOMOLOGATION
            ):
                raise HttpContractError(
                    403, "FISCAL_GOVERNANCE_SCOPE_DENIED", "Exact sales scope required",
                    authorized.correlation_id,
                )
            # Never accept an actor or external authority from the body.
            payload = {
                "request": dict(payload),
                "actor": "workload:" + authority.caller.identity.caller_id,
                "tenant": host_scope.tenant_id,
                "unit": host_scope.unit_id,
            }
        try:
            body = self._path.execute(
                operation_id=operation_id,
                scope=authority.scope,
                payload=payload,
                idempotency_key=idempotency_key,
            )
        except FiscalRuntimeUnavailableError as exc:
            raise HttpContractError(
                503,
                "FISCAL_RUNTIME_NOT_READY",
                "Canonical fiscal execution dependency is not configured",
                authorized.correlation_id,
            ) from exc
        except WorkloadAuthorizationError as exc:
            if not governed_lifecycle:
                raise
            raise HttpContractError(
                403, f"{lifecycle_family}_LIFECYCLE_SCOPE_DENIED", "Lifecycle scope denied",
                authorized.correlation_id,
            ) from exc
        except JurisdictionCapabilityAmbiguityError as exc:
            if not governed_lifecycle:
                raise
            raise HttpContractError(
                503, "CAPABILITY_AUTHORITY_UNAVAILABLE", "Capability authority unavailable",
                authorized.correlation_id,
            ) from exc
        except (CapabilityReadinessError, JurisdictionCapabilityError) as exc:
            if not governed_lifecycle:
                raise
            action = "ISSUE" if governed_issue else "RECONCILE"
            raise HttpContractError(
                403, f"{lifecycle_family}_{action}_NOT_DECLARED",
                f"Independent {action} declaration required", authorized.correlation_id,
            ) from exc
        except PersistenceConflictError as exc:
            if not governed_lifecycle:
                raise
            action = "ISSUE" if governed_issue else "RECONCILE"
            # Missing and foreign documents intentionally have the same response.
            raise HttpContractError(
                409, f"{lifecycle_family}_{action}_CONFLICT", "Fiscal lifecycle conflict",
                authorized.correlation_id,
            ) from exc
        except PersistenceStateError as exc:
            if not governed_lifecycle:
                raise
            action = "ISSUE" if governed_issue else "RECONCILE"
            raise HttpContractError(
                503, f"{lifecycle_family}_{action}_AUTHORITY_UNAVAILABLE",
                "Fiscal lifecycle authority unavailable", authorized.correlation_id,
            ) from exc
        except HTTPException as exc:
            # Only the dedicated sales preparation adapter uses controlled
            # HTTP errors; preserve the Bridge correlation/error envelope.
            if operation_id != "prepareSalesSource" and operation_id not in (
                _GOVERNED_BRIDGE_OPERATIONS
            ):
                raise
            detail: dict[str, Any] = exc.detail if isinstance(exc.detail, dict) else {}
            code = detail.get("code", "SALES_PREPARATION_BLOCKED")
            raise HttpContractError(
                exc.status_code, str(code), "Governed fiscal operation blocked",
                authorized.correlation_id,
            ) from exc
        except FiscalValidationError as exc:
            raise HttpContractError(
                400,
                "INVALID_FISCAL_REQUEST",
                "Fiscal request is invalid",
                authorized.correlation_id,
            ) from exc
        return BridgeExecutionResult(
            status_code=_BRIDGE_STATUS_BY_OPERATION[operation_id],
            body=body,
        )


class CanonicalPortalOperationExecutor:
    """Translate authenticated human authority into the same canonical fiscal path."""

    def __init__(
        self,
        *,
        unit_of_work_factory: FiscalUnitOfWorkFactory,
        path: CanonicalFiscalOperationPath,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._path = path

    @property
    def configured_operations(self) -> tuple[str, ...]:
        return self._path.configured_operations

    def validate_prepared(
        self,
        *,
        operation_id: str,
        scope: ExecutionScope,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> None:
        """Scope and permission were checked by the canonical Portal intent authority."""
        self._deny_service_lifecycle(operation_id, payload)
        try:
            self._path.validate_prepared(
                operation_id=operation_id,
                scope=scope,
                payload=payload,
                idempotency_key=idempotency_key,
            )
        except WorkloadAuthorizationError as exc:
            raise HTTPException(
                status_code=403, detail={"code": "S2S_SALE_LIFECYCLE_REQUIRED"},
            ) from exc
        except FiscalValidationError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_PREPARED_DOCUMENT",
                    "message": "Prepared document reference is invalid or unavailable",
                },
            ) from exc

    @staticmethod
    def _deny_service_lifecycle(operation_id: str, payload: Mapping[str, Any]) -> None:
        document_id = payload.get("document_id")
        if (
            operation_id in {"issueFiscalDocument", "reconcileFiscalOperation"}
            and isinstance(document_id, str)
            and document_id.startswith(GOVERNED_SERVICE_DOCUMENT_PREFIX)
        ):
            raise HTTPException(403, detail={"code": "S2S_SERVICE_LIFECYCLE_REQUIRED"})

    def execute(
        self,
        *,
        operation_id: str,
        authority: AuthenticatedHuman,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> Mapping[str, Any]:
        self._deny_service_lifecycle(operation_id, payload)
        if (
            operation_id in {"prepareSalesSource", "prepareServiceSource"}
            or operation_id in _GOVERNED_BRIDGE_OPERATIONS
        ):
            raise HTTPException(403, detail={"code": "S2S_SALES_PREPARATION_REQUIRED"})
        unit_id = payload.get("unit_id")
        if not isinstance(unit_id, str) or not unit_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "FISCAL_UNIT_REQUIRED",
                    "message": "unit_id is required for fiscal operations",
                },
            )
        unit_id = unit_id.strip()
        if authority.account.unit_ids is not None and unit_id not in authority.account.unit_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "PORTAL_FORBIDDEN",
                    "message": "Operation is not permitted for requested unit",
                },
            )

        raw_environment = payload.get("environment", FiscalEnvironment.HOMOLOGATION.value)
        if not isinstance(raw_environment, str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "INVALID_ENVIRONMENT", "message": "environment must be text"},
            )
        try:
            environment = FiscalEnvironment(raw_environment.strip().lower())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_ENVIRONMENT",
                    "message": "Fiscal environment is invalid",
                },
            ) from exc

        with self._unit_of_work_factory() as uow:
            organization = uow.control_plane.get_organization(authority.tenant_id)
            unit = uow.control_plane.get_unit(authority.tenant_id, unit_id)
        if organization is None or unit is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "FISCAL_UNIT_NOT_CONFIGURED",
                    "message": "Fiscal tenant/unit must be configured before execution",
                },
            )
        if environment not in unit.enabled_environments:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FISCAL_ENVIRONMENT_NOT_ENABLED",
                    "message": "Requested fiscal environment is not enabled for this unit",
                },
            )

        correlation_id = idempotency_key or uuid4().hex
        scope = ExecutionScope(
            tenant_id=authority.tenant_id,
            unit_id=unit_id,
            environment=environment,
            correlation_id=correlation_id,
            host_namespace="fm-nfcore",
        )
        try:
            if operation_id == "inutilizeFiscalRange":
                fields = {"model", "series", "first_number", "last_number", "justification"}
                if set(payload) - fields - {"unit_id", "environment"} or not fields <= set(payload):
                    raise FiscalValidationError("inutilization fields do not match the contract")
                if type(payload["model"]) is not int or not isinstance(
                    payload["justification"], str
                ):
                    raise FiscalValidationError("inutilization model/justification type is invalid")
                try:
                    model = ElectronicInvoiceModel(payload["model"])
                except ValueError as exc:
                    raise FiscalValidationError("inutilization model is invalid") from exc
                request = InutilizationRequest.build(
                    scope=scope,
                    model=model,
                    series=payload["series"],
                    first_number=payload["first_number"],
                    last_number=payload["last_number"],
                    justification=payload["justification"],
                )
                payload = {
                    "unit_id": scope.unit_id,
                    "environment": scope.environment.value,
                    "model": request.model.value,
                    "series": request.series,
                    "first_number": request.first_number,
                    "last_number": request.last_number,
                    "justification": request.justification,
                }
            return self._path.execute(
                operation_id=operation_id,
                scope=scope,
                payload=payload,
                idempotency_key=idempotency_key,
            )
        except FiscalRuntimeUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "code": "FISCAL_RUNTIME_NOT_READY",
                    "message": "Canonical fiscal execution dependency is not configured",
                },
            ) from exc
        except WorkloadAuthorizationError as exc:
            raise HTTPException(
                status_code=403, detail={"code": "S2S_SALE_LIFECYCLE_REQUIRED"},
            ) from exc
        except (PersistenceStateError, PersistenceConflictError) as exc:
            if operation_id != "reviewCajamarSubstitution":
                raise
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "CAJAMAR_SUBSTITUTION_SOURCE_NOT_READY",
                    "message": "Original or candidate lacks verified municipal fiscal evidence",
                },
            ) from exc
        except FiscalValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_FISCAL_REQUEST",
                    "message": "Fiscal request is invalid",
                },
            ) from exc
