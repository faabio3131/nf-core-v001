"""Read-only Bling result projection behind the existing S2S query capability."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from kordena_fiscal.application.bling_orders import BlingOrders
from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.persistence.bling_installations import BlingInstallationRepository
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import AuthorizedFiscalRequest, FiscalCapability
from kordena_fiscal.web.app import BridgeSecurityBoundary, HttpContractError, _context

from .bling_universal import require_bling_installation_binding


def build_bling_status_router(
    database: FiscalUnitOfWorkFactory,
    company_id: str | None,
    security: BridgeSecurityBoundary,
    *,
    installations: BlingInstallationRepository | None = None,
) -> APIRouter:
    if (company_id is None) == (installations is None):
        raise ValueError("Exactly one Bling company authority is required")
    router = APIRouter()

    @router.get("/v1/integrations/bling/orders/{order_id}")
    def status(order_id: int, request: Request) -> JSONResponse:
        try:
            context = _context(request, idempotency_required=False)
            authorized = security.authorize(operation_id="queryFiscalDocument", context=context)
        except HttpContractError as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"code": exc.code, "message": exc.message},
                headers={"Cache-Control": "no-store"},
            )
        authority = authorized.authority
        if (
            not isinstance(authority, AuthorizedFiscalRequest)
            or authority.capability is not FiscalCapability.QUERY
            or authority.scope.host_namespace != "bling"
        ):
            raise HTTPException(403, "Invalid Bling query authority")
        if order_id <= 0:
            raise HTTPException(422, "Invalid order identifier")
        selected_company = company_id
        if installations is not None:
            # The existing URL has no installation ID. Do not guess a company
            # even if exactly one of several historical bindings is connected.
            views, continuation = installations.list_for_scope(authority.scope, limit=2)
            if len(views) != 1 or continuation is not None:
                raise HTTPException(404, "Bling order not found")
            view = views[0]
            try:
                host = require_bling_installation_binding(
                    installations, FiscalApplicationService(database), authority.scope, view,
                )
                if host != authority.host_scope:
                    raise FiscalValidationError("Bling query host binding mismatch")
            except FiscalValidationError:
                raise HTTPException(404, "Bling order not found") from None
            selected_company = view.company_id
        if selected_company is None:
            raise HTTPException(404, "Bling order not found")
        row = BlingOrders(database, authority.scope, selected_company).get(order_id)
        if row is None:
            raise HTTPException(404, "Bling order not found")
        # No raw customer data, credential, provider error or archive contents here.
        fields = (
            "order_id",
            "state",
            "normalization_ready",
            "snapshot_sha256",
            "document_id",
            "recovery_required",
            "result_reference",
            "review_required",
            "deleted",
        )
        return JSONResponse(
            content={key: row[key] for key in fields if key in row},
            headers={"Cache-Control": "no-store", "X-Correlation-Id": authorized.correlation_id},
        )

    return router
