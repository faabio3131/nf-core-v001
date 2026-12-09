"""Opt-in adapter from the canonical fiscal path to durable prepared issuance.

The resolver is supplied by trusted composition and loads a prepared, validated
request from the existing preparation/signing authority. Browser payloads never
supply signed XML, provider selection, certificate material or final outcomes.
"""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from kordena_fiscal.application.service import (
    GOVERNED_SERVICE_DOCUMENT_PREFIX,
    NATIVE_SALE_DOCUMENT_PREFIX,
    DurableNfseRecoveryOutcome,
    DurableRecoveryOutcome,
    FiscalApplicationService,
    GovernedSaleOriginGuard,
    GovernedServiceOriginGuard,
    SaleProviderSelector,
    SaleQuerySelector,
)
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.contract_packs import ProductContractPackDescriptor
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalValidationError,
)
from kordena_fiscal.gateway import AuthorizationRequest, FiscalGatewayClient
from kordena_fiscal.issuance.nfe_nfse import (
    NfseAuthorizationRequest,
    NfseAuthorizationResult,
    NfseGatewayClient,
    NfseQueryClient,
)
from kordena_fiscal.operations import FiscalOperationsClient
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import (
    AuthorizedFiscalRequest,
    FiscalCapability,
    WorkloadAuthorizationError,
)

from .fiscal_runtime import FiscalOperationHandler, PreflightFiscalOperationHandler

PreparedXmlGatewaySelector = Callable[[AuthorizationRequest], FiscalGatewayClient]

PreparedIssuanceResolver = Callable[
    [ExecutionScope, str], AuthorizationRequest | NfseAuthorizationRequest
]


def _document_reference(payload: Mapping[str, Any], key: str | None) -> str:
    if set(payload) - {"document_id", "unit_id", "environment"}:
        raise FiscalValidationError("operation accepts only a prepared document reference")
    document_id = payload.get("document_id")
    if not isinstance(document_id, str) or not document_id.strip():
        raise FiscalValidationError("document_id is required")
    if not isinstance(key, str) or not key.strip():
        raise FiscalValidationError("HTTP idempotency key is required")
    return document_id


def _lifecycle_reference(
    scope: ExecutionScope, payload: Mapping[str, Any], key: str | None,
    capability: FiscalCapability, *, raw_issue_enabled: bool = False,
) -> tuple[str, GovernedServiceOriginGuard | None, GovernedSaleOriginGuard | None]:
    if "authority" not in payload and "request" not in payload and "pack" not in payload:
        document_id = _document_reference(payload, key)
        if document_id.startswith(GOVERNED_SERVICE_DOCUMENT_PREFIX):
            raise WorkloadAuthorizationError("Bound service lifecycle authority required")
        return document_id, None, None
    authority = payload.get("authority")
    request = payload.get("request")
    pack = payload.get("pack")
    if (
        set(payload) != {"authority", "request", "pack"}
        or not isinstance(pack, ProductContractPackDescriptor)
        or pack.host_namespace != scope.host_namespace
        or not isinstance(authority, AuthorizedFiscalRequest)
        or authority.scope != scope
        or authority.capability is not capability
        or not isinstance(request, Mapping)
    ):
        raise FiscalValidationError("Invalid trusted fiscal lifecycle context")
    legacy_preparation = request.get("legacy_preparation")
    if set(request) != {"document_id"} and not (
        capability is FiscalCapability.RECONCILE
        and set(request) == {"document_id", "legacy_preparation"}
        and isinstance(request.get("document_id"), str)
        and request["document_id"].startswith(NATIVE_SALE_DOCUMENT_PREFIX)
        and isinstance(legacy_preparation, Mapping)
    ):
        raise FiscalValidationError("Invalid trusted fiscal lifecycle request")
    document_id = _document_reference({"document_id": request["document_id"]}, key)
    if document_id.startswith(NATIVE_SALE_DOCUMENT_PREFIX):
        def sale_guard(
            uow: FiscalUnitOfWork, reference: str, registry_key: bytes | None,
            first_dispatch: bool,
        ) -> tuple[FiscalDocumentKind, BrazilianJurisdiction, datetime]:
            from .governed_sale_origin import require_sale_lifecycle_origin

            if reference != document_id:
                raise WorkloadAuthorizationError("Sale lifecycle document differs")
            return require_sale_lifecycle_origin(
                uow, authority, reference, registry_key, pack,
                lambda: datetime.now(UTC), first_dispatch, raw_issue_enabled=raw_issue_enabled,
                legacy_preparation=legacy_preparation,
            )

        return document_id, None, sale_guard
    if not document_id.startswith(GOVERNED_SERVICE_DOCUMENT_PREFIX):
        raise FiscalValidationError("Invalid governed service document")

    def guard(
        uow: FiscalUnitOfWork, prepared: NfseAuthorizationRequest,
        registry_key: bytes, first_dispatch: bool,
    ) -> datetime:
        from .atomic_service_preparation import require_service_lifecycle_origin

        return require_service_lifecycle_origin(
            uow, authority, prepared, registry_key, pack, lambda: datetime.now(UTC),
            first_dispatch,
        )

    return document_id, guard, None


def build_provider_issuance_handler(
    application: FiscalApplicationService,
    *,
    resolve_prepared: PreparedIssuanceResolver,
    gateway: FiscalGatewayClient | NfseGatewayClient,
    nfse_gateway: NfseGatewayClient | None = None,
    select_xml_gateway: PreparedXmlGatewaySelector | None = None,
    select_sale_provider: SaleProviderSelector | None = None,
    raw_sale_issue_enabled: bool = False,
) -> FiscalOperationHandler:
    """Bind one explicitly configured document family; never enable a default provider."""

    def resolve(
        scope: ExecutionScope, payload: Mapping[str, Any], key: str | None
    ) -> tuple[
        str,
        AuthorizationRequest | NfseAuthorizationRequest,
        FiscalGatewayClient | NfseGatewayClient,
        GovernedServiceOriginGuard | None,
        GovernedSaleOriginGuard | None,
    ]:
        document_id, guard, sale_guard = _lifecycle_reference(
            scope, payload, key, FiscalCapability.ISSUE,
            raw_issue_enabled=raw_sale_issue_enabled,
        )
        application.validate_sale_lifecycle(
            scope, document_id, action=FiscalActionCapability.ISSUE, origin_guard=sale_guard,
        )
        request = resolve_prepared(scope, document_id)
        request_scope = (
            request.scope if isinstance(request, AuthorizationRequest) else request.document.scope
        )
        if request_scope.identity_partition_key != scope.identity_partition_key:
            raise FiscalValidationError("prepared issuance does not match execution scope")
        # Bound XML sale selection occurs under the claim lock, never on replay.
        selected = gateway if sale_guard is not None else select_gateway(request)
        return document_id, request, selected, guard, sale_guard

    def select_gateway(
        request: AuthorizationRequest | NfseAuthorizationRequest,
    ) -> FiscalGatewayClient | NfseGatewayClient:
        if isinstance(request, NfseAuthorizationRequest):
            selected = nfse_gateway or gateway
            if not isinstance(selected, NfseGatewayClient):
                raise FiscalValidationError("NFS-e provider gateway is not configured")
            return selected
        if select_xml_gateway is not None:
            return select_xml_gateway(request)
        if not isinstance(gateway, FiscalGatewayClient):
            raise FiscalValidationError("XML provider gateway is not configured")
        return gateway

    def preflight(scope: ExecutionScope, payload: Mapping[str, Any], key: str | None) -> None:
        # The trusted resolver is read-only; no preparation or provider dispatch here.
        try:
            resolve(scope, payload, key)
        except (PersistenceConflictError, PersistenceStateError) as exc:
            raise FiscalValidationError("prepared document is unavailable in this scope") from exc

    def issue(
        scope: ExecutionScope,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> Mapping[str, Any]:
        document_id, request, selected_gateway, guard, sale_guard = resolve(
            scope, payload, idempotency_key,
        )
        # HTTP intent keys remain distinct from the canonical fiscal request key.
        outcome = application.authorize_prepared_document(
            document_id=document_id,
            request=request,
            gateway=selected_gateway,
            occurred_at=datetime.now(UTC),
            governed_origin_guard=guard,
            sale_origin_guard=sale_guard,
            sale_provider_selector=select_sale_provider,
        )
        return {
            "document_id": outcome.attempt.document_id,
            "status": outcome.lifecycle.state.value,
            "replay": outcome.replay,
            "recovery_required": outcome.recovery_required,
            "result_reference": outcome.attempt.result_reference,
            "rejection_reason": outcome.attempt.rejection_reason,
            "rejection_message": (
                outcome.provider_result.rejection_message
                if isinstance(outcome.provider_result, NfseAuthorizationResult)
                else None
            ),
        }

    return PreflightFiscalOperationHandler(issue, preflight)


def build_provider_reconciliation_handler(
    application: FiscalApplicationService,
    *,
    client: FiscalOperationsClient,
    archive_retention: RetentionPolicyMetadata,
    nfse_client: NfseQueryClient | None = None,
    select_sale_query: SaleQuerySelector | None = None,
) -> FiscalOperationHandler:
    """Resolve uncertainty through the configured provider; browser supplies no outcome."""

    def preflight(scope: ExecutionScope, payload: Mapping[str, Any], key: str | None) -> None:
        document_id, _, sale_guard = _lifecycle_reference(
            scope, payload, key, FiscalCapability.RECONCILE,
        )
        try:
            application.validate_sale_lifecycle(
                scope, document_id, action=FiscalActionCapability.RECONCILE,
                origin_guard=sale_guard,
            )
            prepared = application.load_prepared_document_authorization(scope, document_id)
            if isinstance(prepared, NfseAuthorizationRequest) and not isinstance(
                nfse_client, NfseQueryClient
            ):
                raise FiscalValidationError("NFS-e recovery query is not configured")
        except (PersistenceConflictError, PersistenceStateError) as exc:
            raise FiscalValidationError("prepared document is unavailable in this scope") from exc

    def reconcile(
        scope: ExecutionScope,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> Mapping[str, Any]:
        document_id, guard, sale_guard = _lifecycle_reference(
            scope, payload, idempotency_key, FiscalCapability.RECONCILE,
        )
        prepared = application.load_prepared_document_authorization(scope, document_id)
        outcome: DurableNfseRecoveryOutcome | DurableRecoveryOutcome
        if isinstance(prepared, NfseAuthorizationRequest):
            if not isinstance(nfse_client, NfseQueryClient):
                raise FiscalValidationError("NFS-e recovery query is not configured")
            outcome = application.reconcile_prepared_nfse_authorization(
                scope=scope,
                document_id=document_id,
                client=nfse_client,
                occurred_at=datetime.now(UTC),
                retention=archive_retention,
                governed_origin_guard=guard,
            )
            query_status = (
                outcome.query_result.status.value if outcome.query_result is not None else None
            )
        else:
            outcome = application.reconcile_prepared_authorization(
                scope=scope,
                document_id=document_id,
                client=client,
                occurred_at=datetime.now(UTC),
                retention=archive_retention,
                sale_origin_guard=sale_guard,
                sale_query_selector=select_sale_query,
            )
            query_status = (
                outcome.query_result.status.value if outcome.query_result is not None else None
            )
        return {
            "document_id": outcome.attempt.document_id,
            "status": outcome.lifecycle.state.value,
            "replay": outcome.replay,
            "recovery_required": outcome.recovery_required,
            "result_reference": outcome.attempt.result_reference,
            "query_status": query_status,
        }

    return PreflightFiscalOperationHandler(reconcile, preflight)
