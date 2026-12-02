"""Opt-in adapter from the canonical fiscal path to durable prepared issuance.

The resolver is supplied by trusted composition and loads a prepared, validated
request from the existing preparation/signing authority. Browser payloads never
supply signed XML, provider selection, certificate material or final outcomes.
"""

import os
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from kordena_fiscal.application.service import (
    DurableNfseRecoveryOutcome,
    DurableRecoveryOutcome,
    FiscalApplicationService,
)
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.domain import ExecutionScope, FiscalValidationError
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


def _source_authority(
    scope: ExecutionScope, payload: Mapping[str, Any], secret: bytes | None,
    *, dispatch: bool,
) -> tuple[Mapping[str, Any], Mapping[str, Any] | None]:
    if scope.host_namespace != "fm.vendedor-ia":
        return payload, None
    flag = (
        "NFCORE_GOVERNED_SALES_ISSUANCE_ENABLED" if dispatch
        else "NFCORE_GOVERNED_SALES_RECONCILIATION_ENABLED"
    )
    if (
        secret is None or len(secret) != 32 or os.environ.get(flag) != "true"
        or set(payload) != {"request", "actor", "tenant", "unit"}
        or not isinstance(payload["request"], dict)
        or set(payload["request"]) != {"document_id"}
    ):
        raise FiscalValidationError("Governed sale lifecycle is unavailable or unauthorized")
    return payload["request"], payload


def build_provider_issuance_handler(
    application: FiscalApplicationService,
    *,
    resolve_prepared: PreparedIssuanceResolver,
    gateway: FiscalGatewayClient | NfseGatewayClient,
    nfse_gateway: NfseGatewayClient | None = None,
    select_xml_gateway: PreparedXmlGatewaySelector | None = None,
    sales_governance_key: bytes | None = None,
) -> FiscalOperationHandler:
    """Bind one explicitly configured document family; never enable a default provider."""

    def resolve(
        scope: ExecutionScope, payload: Mapping[str, Any], key: str | None
    ) -> tuple[
        str,
        AuthorizationRequest | NfseAuthorizationRequest,
        FiscalGatewayClient | NfseGatewayClient,
    ]:
        request_payload, authority = _source_authority(
            scope, payload, sales_governance_key, dispatch=True,
        )
        document_id = _document_reference(request_payload, key)
        if authority is not None:
            from .governed_sale_origin import verify_origin

            assert sales_governance_key is not None
            with application._uow_factory() as uow:
                verify_origin(
                    uow, scope, document_id, authority, sales_governance_key, dispatch=False,
                )
        request = resolve_prepared(scope, document_id)
        request_scope = (
            request.scope if isinstance(request, AuthorizationRequest) else request.document.scope
        )
        if request_scope.identity_partition_key != scope.identity_partition_key:
            raise FiscalValidationError("prepared issuance does not match execution scope")
        return document_id, request, select_gateway(request)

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
        document_id, request, selected_gateway = resolve(scope, payload, idempotency_key)
        _, authority = _source_authority(
            scope, payload, sales_governance_key, dispatch=True,
        )
        before_dispatch: Callable[[FiscalUnitOfWork], None] | None = None
        if authority is not None:
            from .governed_sale_origin import verify_origin

            assert sales_governance_key is not None
            secret = sales_governance_key
            bound_authority = authority

            def check_dispatch(uow: FiscalUnitOfWork) -> None:
                _source_authority(scope, payload, secret, dispatch=True)
                verify_origin(uow, scope, document_id, bound_authority, secret, dispatch=True)

            before_dispatch = check_dispatch
        # HTTP intent keys remain distinct from the canonical fiscal request key.
        outcome = application.authorize_prepared_document(
            document_id=document_id,
            request=request,
            gateway=selected_gateway,
            occurred_at=datetime.now(UTC),
            before_dispatch=before_dispatch,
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
    sales_governance_key: bytes | None = None,
) -> FiscalOperationHandler:
    """Resolve uncertainty through the configured provider; browser supplies no outcome."""

    def reference_for_recovery(
        scope: ExecutionScope, payload: Mapping[str, Any], key: str | None,
    ) -> str:
        request_payload, authority = _source_authority(
            scope, payload, sales_governance_key, dispatch=False,
        )
        document_id = _document_reference(request_payload, key)
        if authority is not None:
            from .governed_sale_origin import verify_origin

            assert sales_governance_key is not None
            with application._uow_factory() as uow:
                verify_origin(
                    uow, scope, document_id, authority, sales_governance_key, dispatch=False,
                )
        return document_id

    def preflight(scope: ExecutionScope, payload: Mapping[str, Any], key: str | None) -> None:
        document_id = reference_for_recovery(scope, payload, key)
        try:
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
        document_id = reference_for_recovery(scope, payload, idempotency_key)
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
