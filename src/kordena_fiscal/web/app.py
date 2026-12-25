"""Fail-closed ASGI/HTTP adapter for the public FM NFCORE Bridge API."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, Protocol, runtime_checkable
from uuid import uuid4

from fastapi import APIRouter, Body, FastAPI, Request
from fastapi.responses import JSONResponse

from kordena_fiscal.control_plane.cakto_checkout import (
    CaktoCheckoutAdministrationService,
)
from kordena_fiscal.control_plane.commercial_release import (
    CommercialReleaseAdministrationService,
)
from kordena_fiscal.control_plane.pricing_admin import CommercialPricingAdministrationService
from kordena_fiscal.persistence.commercial_access import (
    CommercialAccessDenied,
    customer_message,
)
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.product.checkout import CommercialCheckoutProjector
from kordena_fiscal.product.commercial_readiness import CommercialDeliveryPathReadiness
from kordena_fiscal.runtime.observability import (
    MetricsRegistry,
    RequestTimer,
    SafeTracer,
    StructuredLogger,
    StructuredLogTraceSink,
    TraceContext,
)
from kordena_fiscal.security.human_identity import HumanIdentityService
from kordena_fiscal.security.human_mfa import HumanMfaService
from kordena_fiscal.security.human_recovery import PasswordRecoveryService
from kordena_fiscal.tenant_access import request_access
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault
from kordena_fiscal.web.cakto_checkout import create_cakto_checkout_router
from kordena_fiscal.web.commercial_release import create_commercial_release_router
from kordena_fiscal.web.human_auth import create_human_auth_router
from kordena_fiscal.web.human_recovery import (
    PasswordResetDelivery,
    create_password_recovery_router,
)
from kordena_fiscal.web.portal_api import HumanPortalExecutor, create_portal_router
from kordena_fiscal.web.pricing_admin import create_pricing_router


@dataclass(frozen=True, slots=True)
class BridgeHttpContext:
    """Untrusted HTTP claims collected before workload authorization."""

    host_namespace: str
    tenant_id: str
    unit_id: str
    environment: str
    correlation_id: str
    causation_id: str | None
    credential_id: str
    presented_secret: str
    idempotency_key: str | None

    def __repr__(self) -> str:
        return (
            "BridgeHttpContext("
            f"host_namespace={self.host_namespace!r}, tenant_id={self.tenant_id!r}, "
            f"unit_id={self.unit_id!r}, environment={self.environment!r}, "
            f"correlation_id={self.correlation_id!r}, causation_id={self.causation_id!r}, "
            f"credential_id={self.credential_id!r}, presented_secret=<redacted>, "
            f"idempotency_key={self.idempotency_key!r})"
        )


@dataclass(frozen=True, slots=True)
class AuthorizedBridgeContext:
    """Opaque result of the security boundary used by the HTTP adapter."""

    authority: object
    correlation_id: str


@dataclass(frozen=True, slots=True)
class BridgeExecutionResult:
    status_code: int
    body: Mapping[str, Any]


@runtime_checkable
class BridgeSecurityBoundary(Protocol):
    def authorize(
        self,
        *,
        operation_id: str,
        context: BridgeHttpContext,
    ) -> AuthorizedBridgeContext:
        """Authenticate and authorize one request or raise a security-domain error."""


@runtime_checkable
class BridgeRequestExecutor(Protocol):
    def execute(
        self,
        *,
        operation_id: str,
        authorized: AuthorizedBridgeContext,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> BridgeExecutionResult:
        """Execute one already-authorized Bridge operation."""


class HttpContractError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        correlation_id: str = "unknown",
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.correlation_id = correlation_id


_OPERATION_PATHS: tuple[tuple[str, str, int, bool], ...] = (
    ("/v1/archive/references/query", "queryArchiveReference", 200, False),
    ("/v1/cancellations", "cancelFiscalDocument", 202, True),
    ("/v1/capabilities/query", "queryCapabilities", 200, False),
    ("/v1/inutilizations", "inutilizeFiscalRange", 202, True),
    ("/v1/issuances", "issueFiscalDocument", 202, True),
    ("/v1/sales/preparations", "prepareSalesSource", 200, True),
    ("/v1/services/preparations", "prepareServiceSource", 200, True),
    ("/v1/fiscal-registry/records/query", "readGovernedFiscalRecord", 200, False),
    ("/v1/fiscal-registry/records/proposals", "proposeGovernedFiscalRecord", 200, True),
    ("/v1/sales/governed-preparations", "prepareGovernedSalesSource", 200, True),
    ("/v1/queries", "queryFiscalDocument", 200, False),
    ("/v1/reconciliations", "reconcileFiscalOperation", 200, True),
)


def _required_header(request: Request, name: str, correlation_id: str) -> str:
    value = request.headers.get(name, "").strip()
    if not value:
        raise HttpContractError(
            400,
            "MISSING_HEADER",
            f"Required header {name} is missing",
            correlation_id,
        )
    if len(value) > 256:
        raise HttpContractError(
            400,
            "INVALID_HEADER",
            f"Header {name} is too long",
            correlation_id,
        )
    return value


def _credentials(request: Request, correlation_id: str) -> tuple[str, str]:
    credential_id = request.headers.get("X-FM-Workload-Credential-Id", "").strip()
    authorization = request.headers.get("Authorization", "").strip()
    if not credential_id or not authorization:
        raise HttpContractError(
            401,
            "AUTHENTICATION_REQUIRED",
            "Workload authentication is required",
            correlation_id,
        )
    scheme, separator, secret = authorization.partition(" ")
    if scheme.lower() != "bearer" or not separator or not secret.strip():
        raise HttpContractError(
            401,
            "INVALID_AUTHORIZATION",
            "Authorization must use Bearer credentials",
            correlation_id,
        )
    if len(credential_id) > 128 or len(secret) > 4096:
        raise HttpContractError(
            401,
            "INVALID_AUTHORIZATION",
            "Workload credential is invalid",
            correlation_id,
        )
    return credential_id, secret.strip()


def _context(request: Request, *, idempotency_required: bool) -> BridgeHttpContext:
    correlation_id = request.headers.get("X-Correlation-Id", "").strip() or "unknown"
    if correlation_id == "unknown" or len(correlation_id) > 256:
        raise HttpContractError(
            400,
            "INVALID_CORRELATION_ID",
            "X-Correlation-Id is required",
            correlation_id,
        )

    credential_id, presented_secret = _credentials(request, correlation_id)
    environment = _required_header(request, "X-FM-Environment", correlation_id)
    if environment not in {"homologation", "production"}:
        raise HttpContractError(
            400,
            "INVALID_ENVIRONMENT",
            "X-FM-Environment is invalid",
            correlation_id,
        )

    idempotency_key = request.headers.get("Idempotency-Key")
    if idempotency_required and (idempotency_key is None or not idempotency_key.strip()):
        raise HttpContractError(
            400,
            "MISSING_IDEMPOTENCY_KEY",
            "Idempotency-Key is required",
            correlation_id,
        )
    if idempotency_key is not None:
        idempotency_key = idempotency_key.strip()
        if len(idempotency_key) > 256:
            raise HttpContractError(
                400,
                "INVALID_IDEMPOTENCY_KEY",
                "Idempotency-Key is too long",
                correlation_id,
            )

    causation_id = request.headers.get("X-Causation-Id")
    if causation_id is not None:
        causation_id = causation_id.strip() or None
        if causation_id is not None and len(causation_id) > 256:
            raise HttpContractError(
                400,
                "INVALID_CAUSATION_ID",
                "X-Causation-Id is too long",
                correlation_id,
            )

    return BridgeHttpContext(
        host_namespace=_required_header(request, "X-FM-Host-Namespace", correlation_id),
        tenant_id=_required_header(request, "X-FM-Tenant-Id", correlation_id),
        unit_id=_required_header(request, "X-FM-Unit-Id", correlation_id),
        environment=environment,
        correlation_id=correlation_id,
        causation_id=causation_id,
        credential_id=credential_id,
        presented_secret=presented_secret,
        idempotency_key=idempotency_key,
    )


def _error_payload(error: HttpContractError) -> dict[str, str]:
    return {
        "code": error.code,
        "message": error.message,
        "correlation_id": error.correlation_id,
    }


def _metric_http_method(method: str) -> str:
    """Bound metric cardinality; never expose arbitrary method or request fields."""
    allowed = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
    return method if method in allowed else "OTHER"


def create_app(
    *,
    public_docs: bool = True,
    security: BridgeSecurityBoundary | None = None,
    executor: BridgeRequestExecutor | None = None,
    human_identity: HumanIdentityService | None = None,
    human_mfa: HumanMfaService | None = None,
    human_login_completed: Callable[[str, datetime], None] | None = None,
    password_recovery: PasswordRecoveryService | None = None,
    password_reset_delivery: PasswordResetDelivery | None = None,
    password_reset_completed: Callable[[str, datetime], None] | None = None,
    portal_executor: HumanPortalExecutor | None = None,
    payroll_database: Any = None,
    esocial_synthetic_plan: Any = None,
    accounting_dossier_available: bool = False,
    economy_center_available: bool = False,
    economy_recovery_available: bool = False,
    certificate_vault: EncryptedA1Vault | None = None,
    iron_a1_database: PostgresFiscalDatabase | None = None,
    iron_a1_allowed_origin: str | None = None,
    pricing_administration: CommercialPricingAdministrationService | None = None,
    commercial_release_administration: CommercialReleaseAdministrationService | None = None,
    commercial_checkout: CommercialCheckoutProjector | None = None,
    commercial_checkout_processing_configured: bool = False,
    commercial_trial_ingress_configured: bool = False,
    commercial_trial_site_channel_configured: bool = False,
    commercial_public_trial_configured: bool = False,
    commercial_delivery_readiness: CommercialDeliveryPathReadiness | None = None,
    commercial_operational_readiness: Callable[[], bool] | None = None,
    commercial_trial_operational_readiness: Callable[[], bool] | None = None,
    cakto_checkout_administration: CaktoCheckoutAdministrationService | None = None,
    runtime_metrics: MetricsRegistry | None = None,
    cognitive_router: APIRouter | None = None,
    command_commercial_router: APIRouter | None = None,
    command_operational_usage_router: APIRouter | None = None,
    fiscal_registry_router: APIRouter | None = None,
    fiscal_registry_unit_enabled: Callable[[str, str], bool] | None = None,
    production_authorities: tuple[Any, ...] = (),
    production_grants_readable: bool = True,
) -> FastAPI:
    """Create the web adapter without granting fiscal authority by default."""

    app = FastAPI(
        title="FM NFCORE Bridge API",
        version="1.0.0",
        description="Web-first HTTP adapter for FM NFCORE fiscal infrastructure.",
        docs_url="/docs" if public_docs else None,
        redoc_url="/redoc" if public_docs else None,
        openapi_url="/openapi.json" if public_docs else None,
    )

    http_metrics = runtime_metrics if runtime_metrics is not None else MetricsRegistry()
    app.state.runtime_metrics = http_metrics
    http_tracer = SafeTracer(
        StructuredLogTraceSink(
            StructuredLogger(service="nfcore-api", environment="unspecified")
        )
    )

    @app.middleware("http")
    async def scope_database_access(
        request: Request, call_next: Callable[[Request], Awaitable[Any]]
    ) -> Any:
        # Fresh, unbound database access per request (see kordena_fiscal.tenant_access).
        with request_access(request.url.path):
            return await call_next(request)

    @app.middleware("http")
    async def trace_http_request(
        request: Request, call_next: Callable[[Request], Awaitable[Any]]
    ) -> Any:
        timer = RequestTimer()
        started = datetime.now(UTC)
        context = TraceContext(trace_id=uuid4().hex, correlation_id=uuid4().hex)
        try:
            response = await call_next(request)
        except Exception:
            duration = timer.elapsed()
            try:
                http_metrics.increment(
                    "nfcore_http_requests_total",
                    method=_metric_http_method(request.method), status_class="5xx",
                )
                http_metrics.observe_seconds(
                    "nfcore_http_request", duration,
                    method=_metric_http_method(request.method), status_class="5xx",
                )
            except Exception:
                pass  # Metrics cannot become an HTTP/fiscal execution authority.
            http_tracer.record(
                operation="http.request", context=context, started_at=started,
                elapsed_seconds=duration, outcome="error",
            )
            raise
        duration = timer.elapsed()
        status_class = (
            f"{response.status_code // 100}xx"
            if 100 <= response.status_code <= 599 else "other"
        )
        try:
            http_metrics.increment(
                "nfcore_http_requests_total",
                method=_metric_http_method(request.method), status_class=status_class,
            )
            http_metrics.observe_seconds(
                "nfcore_http_request", duration,
                method=_metric_http_method(request.method), status_class=status_class,
            )
        except Exception:
            pass  # No telemetry failure may change the canonical HTTP response.
        http_tracer.record(
            operation="http.request", context=context, started_at=started,
            elapsed_seconds=duration,
            outcome="error" if response.status_code >= 500 else "ok",
        )
        return response

    if cognitive_router is not None:
        # Mounted unconditionally: the Command read-only metrics sub-route inside
        # cognitive_router does not depend on human_identity (see
        # kordena_fiscal.cognitive.composition.build_cognitive_router, which already
        # returns a metrics-only router when human_identity/portal_executor are
        # absent or the AI advisory flag is off). Gating the whole router behind
        # human_identity here would re-introduce the same 404 the PR fixed: in any
        # composition where human_identity ends up None (e.g. no PostgreSQL
        # composition), GET /v1/command/cognitive/metrics would vanish from the real
        # app even though build_cognitive_router built it. The advisory sub-route
        # keeps its own internal gating untouched.
        app.include_router(cognitive_router)

    if command_commercial_router is not None:
        # Same rationale as cognitive_router above: this router fails closed
        # per-request (503) when its reader isn't wired, and must stay routable
        # regardless of human_identity so Command never sees a 404.
        app.include_router(command_commercial_router)

    if command_operational_usage_router is not None:
        # Same rationale as command_commercial_router above: read-only,
        # fails closed per-request, mounted regardless of human_identity.
        app.include_router(command_operational_usage_router)

    # A1 delegated enrollment is mounted on the real canonical API, not a shadow app.
    # Disabled deployments fail closed at the router without exposing a PFX endpoint.
    from kordena_fiscal.web.iron_a1_delegation import create_iron_a1_router
    app.include_router(create_iron_a1_router(
        security=security, database=iron_a1_database,
        vault=certificate_vault, allowed_origin=iron_a1_allowed_origin,
        context_from_request=lambda request: _context(request, idempotency_required=False),
    ))

    if fiscal_registry_router is not None:
        app.include_router(fiscal_registry_router)

    if human_identity is not None:
        app.include_router(
            create_human_auth_router(
                human_identity,
                on_login=human_login_completed,
                mfa=human_mfa,
            )
        )
        platform_surfaces = tuple(
            surface
            for surface, configured in (
                ("pricing-admin", pricing_administration is not None),
                (
                    "commercial-release",
                    commercial_release_administration is not None,
                ),
                (
                    "checkout-admin",
                    cakto_checkout_administration is not None,
                ),
            )
            if configured
        )
        app.include_router(
            create_portal_router(
                human_identity,
                portal_executor,
                payroll_database=payroll_database,
                esocial_synthetic_plan=esocial_synthetic_plan,
                platform_surfaces=platform_surfaces,
                accounting_dossier_available=accounting_dossier_available,
                economy_center_available=economy_center_available,
                economy_recovery_available=economy_recovery_available,
                fiscal_registry_unit_enabled=fiscal_registry_unit_enabled,
                certificate_vault=certificate_vault,
                mfa=human_mfa,
                production_authorities=production_authorities,
                production_grants_readable=production_grants_readable,
            )
        )
        if pricing_administration is not None:
            app.include_router(
                create_pricing_router(human_identity, pricing_administration)
            )
        if cakto_checkout_administration is not None:
            app.include_router(
                create_cakto_checkout_router(
                    human_identity,
                    cakto_checkout_administration,
                )
            )
        if (
            pricing_administration is not None
            and commercial_release_administration is not None
        ):
            app.include_router(
                create_commercial_release_router(
                    human_identity,
                    pricing_administration,
                    commercial_release_administration,
                    commercial_checkout,
                    checkout_processing_configured=(
                        commercial_checkout_processing_configured
                    ),
                    delivery_readiness=commercial_delivery_readiness,
                    trial_ingress_configured=commercial_trial_ingress_configured,
                    trial_site_channel_configured=(
                        commercial_trial_site_channel_configured
                    ),
                    public_trial_configured=commercial_public_trial_configured,
                    operational_readiness=commercial_operational_readiness,
                    trial_operational_readiness=commercial_trial_operational_readiness,
                    runtime_metrics=http_metrics,
                )
            )
    if password_recovery is not None:
        # A recovery the user asked for gets its own wording, never the
        # "activate your access" text of a new account.
        recovery_delivery = password_reset_delivery
        for_recovery = getattr(password_reset_delivery, "for_password_recovery", None)
        if callable(for_recovery):
            recovery_delivery = for_recovery()
        app.include_router(
            create_password_recovery_router(
                password_recovery,
                delivery=recovery_delivery,
                on_completed=password_reset_completed,
            )
        )

    @app.exception_handler(HttpContractError)
    async def contract_error_handler(
        _request: Request,
        exc: HttpContractError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc),
            headers={"X-Correlation-Id": exc.correlation_id},
        )

    @app.exception_handler(CommercialAccessDenied)
    async def commercial_access_handler(
        _request: Request,
        exc: CommercialAccessDenied,
    ) -> JSONResponse:
        # The plan (canceled, refunded, suspended, expired or at its limit)
        # refuses new fiscal work; nothing about the payload was wrong.
        return JSONResponse(
            status_code=402,
            content={"detail": {
                "code": exc.code,
                "message": customer_message(exc.code),
            }},
        )

    @app.get("/health/live", tags=["health"])
    async def liveness() -> dict[str, str]:
        return {"status": "live", "product": "FM NFCORE"}

    @app.get("/health/ready", tags=["health"])
    async def readiness() -> JSONResponse:
        if security is None or executor is None:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "not_ready",
                    "reason": "bridge_dependencies_not_configured",
                },
            )
        return JSONResponse(status_code=200, content={"status": "ready"})

    def endpoint_factory(
        operation_id: str,
        success_status: int,
        idempotency_required: bool,
    ) -> Callable[..., Awaitable[JSONResponse]]:
        async def endpoint(
            request: Request,
            payload: Annotated[dict[str, Any], Body()],
        ) -> JSONResponse:
            context = _context(request, idempotency_required=idempotency_required)
            if security is None or executor is None:
                raise HttpContractError(
                    503,
                    "RUNTIME_NOT_READY",
                    "Bridge security and execution adapters are not configured",
                    context.correlation_id,
                )
            authorized = security.authorize(operation_id=operation_id, context=context)
            result = executor.execute(
                operation_id=operation_id,
                authorized=authorized,
                payload=payload,
                idempotency_key=context.idempotency_key,
            )
            status_code = result.status_code or success_status
            return JSONResponse(
                status_code=status_code,
                content=dict(result.body),
                headers={"X-Correlation-Id": authorized.correlation_id},
            )

        if operation_id in {
            "readGovernedFiscalRecord", "proposeGovernedFiscalRecord",
            "prepareGovernedSalesSource", "prepareServiceSource",
        }:
            async def governed_endpoint(request: Request) -> JSONResponse:
                from kordena_fiscal.runtime.sale_facts import _unique
                from kordena_fiscal.runtime.sales_governance import MAX_CONTENT

                context = _context(request, idempotency_required=idempotency_required)
                if security is None or executor is None:
                    raise HttpContractError(
                        503, "RUNTIME_NOT_READY", "Bridge dependencies unavailable",
                        context.correlation_id,
                    )
                authorized = security.authorize(operation_id=operation_id, context=context)
                service_preparation = operation_id == "prepareServiceSource"
                raw = bytearray()
                async for chunk in request.stream():
                    raw.extend(chunk)
                    if len(raw) > MAX_CONTENT:
                        raise HttpContractError(
                            413,
                            "SERVICE_PREPARATION_TOO_LARGE" if service_preparation
                            else "FISCAL_GOVERNANCE_TOO_LARGE",
                            "Request exceeds limit",
                            context.correlation_id,
                        )
                try:
                    def reject_constant(value: str) -> None:
                        raise ValueError("Non-finite JSON constant")

                    payload = (
                        json.loads(
                            raw.decode("utf-8"), object_pairs_hook=_unique,
                            parse_constant=reject_constant,
                        )
                        if service_preparation else json.loads(raw, object_pairs_hook=_unique)
                    )
                    if not isinstance(payload, dict):
                        raise ValueError("invalid object")
                except (ValueError, TypeError, RecursionError) as exc:
                    raise HttpContractError(
                        400, "INVALID_FISCAL_REQUEST" if service_preparation
                        else "FISCAL_GOVERNANCE_INVALID", "Invalid fiscal request",
                        context.correlation_id,
                    ) from exc
                result = executor.execute(
                    operation_id=operation_id, authorized=authorized, payload=payload,
                    idempotency_key=context.idempotency_key,
                )
                return JSONResponse(
                    status_code=result.status_code or success_status, content=dict(result.body),
                    headers={"X-Correlation-Id": authorized.correlation_id,
                             "Cache-Control": "no-store"},
                )

            governed_endpoint.__name__ = operation_id
            return governed_endpoint
        endpoint.__name__ = operation_id
        return endpoint

    for path, operation_id, success_status, idempotency_required in _OPERATION_PATHS:
        app.add_api_route(
            path,
            endpoint_factory(operation_id, success_status, idempotency_required),
            methods=["POST"],
            operation_id=operation_id,
            status_code=success_status,
            tags=["bridge"],
        )

    # Build included-router dependency schemas before accepting concurrent requests.
    # FastAPI lazily builds these contexts on first dispatch; on Python 3.11
    # its Pydantic warning-filter context is process-global, not thread-local.
    # OpenAPI generation materializes the route contexts synchronously, even
    # when public documentation endpoints are disabled.
    app.openapi()
    return app


app = create_app()
