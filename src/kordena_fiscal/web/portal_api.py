"""Session-authorized portal API for the FM NFCORE web control center.

The browser never supplies tenant authority. Human authority is reconstructed from
the opaque session cookie and every operation is delegated to a server-side product
executor. No synthetic fallback exists: if the executor is unavailable the portal
fails closed with 503.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Annotated, Any, Protocol, runtime_checkable
from uuid import uuid4

from fastapi import APIRouter, Body, HTTPException, Request, status
from fastapi.responses import Response

from kordena_fiscal.archive import FiscalArchiveKind
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.commercial_access import customer_message
from kordena_fiscal.security.human_identity import (
    AuthenticatedHuman,
    CsrfValidationError,
    HumanAuthenticationError,
    HumanAuthorizationError,
    HumanIdentityService,
    PortalPermission,
)
from kordena_fiscal.signing.contracts import (
    FiscalSigningError,
    InvalidCertificateMaterialError,
)
from kordena_fiscal.vault.encrypted_a1 import A1VaultUnavailable, EncryptedA1Vault
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE

if TYPE_CHECKING:
    from kordena_fiscal.security.human_mfa import HumanMfaService


@runtime_checkable
class HumanPortalExecutor(Protocol):
    """Server-side product projection and operation boundary used by the web portal."""

    def snapshot(self, *, authority: AuthenticatedHuman) -> Mapping[str, Any]: ...

    def surface(
        self,
        *,
        surface_id: str,
        authority: AuthenticatedHuman,
        unit_id: str | None = None,
        environment: FiscalEnvironment | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Mapping[str, Any]]: ...

    def execute(
        self,
        *,
        operation_id: str,
        authority: AuthenticatedHuman,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> Mapping[str, Any]: ...


_SURFACE_PERMISSIONS: dict[str, PortalPermission] = {
    "overview": PortalPermission.PORTAL_READ,
    "documents": PortalPermission.DOCUMENT_QUERY,
    "issuances": PortalPermission.DOCUMENT_QUERY,
    "inutilizations": PortalPermission.DOCUMENT_INUTILIZE,
    "errors": PortalPermission.PORTAL_READ,
    "reconciliation": PortalPermission.DOCUMENT_QUERY,
    "onboarding": PortalPermission.CONFIGURATION_WRITE,
    "companies": PortalPermission.CONFIGURATION_WRITE,
    "units": PortalPermission.CONFIGURATION_WRITE,
    "environments": PortalPermission.CONFIGURATION_WRITE,
    "capabilities": PortalPermission.PORTAL_READ,
    "tax-reform": PortalPermission.PORTAL_READ,
    "fiscal-economy": PortalPermission.AUDIT_READ,
    "certificates": PortalPermission.CERTIFICATE_MANAGE,
    "providers": PortalPermission.INTEGRATION_MANAGE,
    "webhooks": PortalPermission.INTEGRATION_MANAGE,
    "integrations": PortalPermission.INTEGRATION_MANAGE,
    "usage": PortalPermission.BILLING_READ,
    "billing": PortalPermission.BILLING_READ,
    "plans": PortalPermission.BILLING_READ,
    "audit": PortalPermission.AUDIT_READ,
    "support": PortalPermission.PORTAL_READ,
    "settings": PortalPermission.CONFIGURATION_WRITE,
    "users": PortalPermission.USER_MANAGE,
}

_OPERATION_PERMISSIONS: dict[str, PortalPermission] = {
    "onboardUnit": PortalPermission.CONFIGURATION_WRITE,
    "configureCertificates": PortalPermission.CERTIFICATE_MANAGE,
    "configureProviders": PortalPermission.INTEGRATION_MANAGE,
    "configureWebhooks": PortalPermission.INTEGRATION_MANAGE,
    "configureIntegrations": PortalPermission.INTEGRATION_MANAGE,
    "configureSettings": PortalPermission.CONFIGURATION_WRITE,
    "registerFiscalProfile": PortalPermission.CONFIGURATION_WRITE,
    "declareFederalRegime": PortalPermission.CONFIGURATION_WRITE,
    "changeFiscalProfileCrt": PortalPermission.CONFIGURATION_WRITE,
    "updateFiscalProfile": PortalPermission.CONFIGURATION_WRITE,
    "configureNfseDefaults": PortalPermission.CONFIGURATION_WRITE,
    "configureNfceCsc": PortalPermission.CERTIFICATE_MANAGE,
    "prepareExtremaNfse": PortalPermission.CONFIGURATION_WRITE,
    "prepareNativeNfse": PortalPermission.DOCUMENT_ISSUE,
    "reviewNativeSale": PortalPermission.DOCUMENT_ISSUE,
    "prepareNativeSale": PortalPermission.DOCUMENT_ISSUE,
    "createUser": PortalPermission.USER_MANAGE,
    "updateUser": PortalPermission.USER_MANAGE,
    "issueFiscalDocument": PortalPermission.DOCUMENT_ISSUE,
    "queryFiscalDocument": PortalPermission.DOCUMENT_QUERY,
    "queryArchiveReference": PortalPermission.DOCUMENT_QUERY,
    "cancelFiscalDocument": PortalPermission.DOCUMENT_CANCEL,
    "cancelExtremaNfse": PortalPermission.DOCUMENT_CANCEL,
    "cancelCajamarNfse": PortalPermission.DOCUMENT_CANCEL,
    "cancelOsascoNfse": PortalPermission.DOCUMENT_CANCEL,
    "cancelBarueriNfse": PortalPermission.DOCUMENT_CANCEL,
    "substituteBarueriNfse": PortalPermission.DOCUMENT_CANCEL,
    "reconcileBarueriNfseCancellation": PortalPermission.RECONCILIATION_EXECUTE,
    "cancelJundiaiNfse": PortalPermission.DOCUMENT_CANCEL,
    "cancelGuarulhosNfse": PortalPermission.DOCUMENT_CANCEL,
    "substituteJundiaiNfse": PortalPermission.DOCUMENT_CANCEL,
    "substituteGuarulhosNfse": PortalPermission.DOCUMENT_CANCEL,
    "cancelSantanaNfse": PortalPermission.DOCUMENT_CANCEL,
    "cancelNationalNfse": PortalPermission.DOCUMENT_CANCEL,
    "inspectCajamarNfseCancellation": PortalPermission.RECONCILIATION_EXECUTE,
    "reconcileNationalNfseCancellation": PortalPermission.RECONCILIATION_EXECUTE,
    "substituteSantanaNfse": PortalPermission.DOCUMENT_CANCEL,
    "reconcileSantanaNfseCancellation": PortalPermission.RECONCILIATION_EXECUTE,
    "reconcileSantanaNfseSubstitution": PortalPermission.RECONCILIATION_EXECUTE,
    "reconcileJundiaiNfseCancellation": PortalPermission.RECONCILIATION_EXECUTE,
    "reconcileGuarulhosNfseCancellation": PortalPermission.RECONCILIATION_EXECUTE,
    "substituteOsascoNfse": PortalPermission.DOCUMENT_CANCEL,
    "substituteExtremaNfse": PortalPermission.DOCUMENT_CANCEL,
    "reviewCajamarSubstitution": PortalPermission.DOCUMENT_CANCEL,
    "inutilizeFiscalRange": PortalPermission.DOCUMENT_INUTILIZE,
    "reconcileFiscalOperation": PortalPermission.RECONCILIATION_EXECUTE,
}

# Approved step-up list: A1, regime/CRT, users (role changes). The A1 upload and
# the production egress decision have their own routes and are checked there.
STEP_UP_OPERATIONS = frozenset({
    "configureCertificates",
    "registerFiscalProfile",
    "declareFederalRegime",
    "changeFiscalProfileCrt",
    "updateFiscalProfile",
    "configureNfceCsc",
    "createUser",
    "updateUser",
})

_IDEMPOTENT_MUTATIONS = {
    "onboardUnit",
    "configureCertificates",
    "configureProviders",
    "configureWebhooks",
    "configureIntegrations",
    "configureSettings",
    "registerFiscalProfile",
    "declareFederalRegime",
    "changeFiscalProfileCrt",
    "updateFiscalProfile",
    "configureNfseDefaults",
    "configureNfceCsc",
    "prepareExtremaNfse",
    "prepareNativeNfse",
    "prepareNativeSale",
    "createUser",
    "updateUser",
    "issueFiscalDocument",
    "cancelFiscalDocument",
    "cancelExtremaNfse",
    "cancelCajamarNfse",
    "cancelOsascoNfse",
    "cancelBarueriNfse",
    "substituteBarueriNfse",
    "reconcileBarueriNfseCancellation",
    "cancelJundiaiNfse",
    "cancelGuarulhosNfse",
    "substituteJundiaiNfse",
    "substituteGuarulhosNfse",
    "cancelSantanaNfse",
    "cancelNationalNfse",
    "reconcileNationalNfseCancellation",
    "inspectCajamarNfseCancellation",
    "substituteSantanaNfse",
    "reconcileSantanaNfseCancellation",
    "reconcileSantanaNfseSubstitution",
    "reconcileJundiaiNfseCancellation",
    "reconcileGuarulhosNfseCancellation",
    "substituteOsascoNfse",
    "substituteExtremaNfse",
    "inutilizeFiscalRange",
    "reconcileFiscalOperation",
}

_SECRET_KEYS = {
    "password",
    "password_hash",
    "secret",
    "token",
    "session_token",
    "csrf_token",
    "private_key",
    "private_key_pem",
    "certificate_pem",
    "csc",
}

_BROWSER_AUTHORITY_FIELDS = {
    "tenant_id",
    "account_id",
    "role",
    "permissions",
    "authority",
    "session_epoch",
    "platform_admin",
    "host_namespace",
}


def _safe_payload(value: object, *, path: str = "payload") -> None:
    """Fail closed if a portal projection attempts to expose secret material."""

    if isinstance(value, Mapping):
        for raw_key, nested in value.items():
            key = str(raw_key).strip().casefold()
            if key in _SECRET_KEYS or key.endswith("_secret") or key.endswith("_token"):
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail={
                        "code": "PORTAL_SECRET_BOUNDARY_VIOLATION",
                        "message": "Portal projection attempted to expose protected material",
                    },
                )
            _safe_payload(nested, path=f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, nested in enumerate(value):
            _safe_payload(nested, path=f"{path}[{index}]")


def _reject_browser_authority(value: object) -> None:
    """Reject mass-assignment attempts for server-owned authority fields."""

    if isinstance(value, Mapping):
        for raw_key, nested in value.items():
            key = str(raw_key).strip().casefold()
            if key in _BROWSER_AUTHORITY_FIELDS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "code": "BROWSER_AUTHORITY_REJECTED",
                        "message": "Authority fields are derived from the authenticated session",
                    },
                )
            _reject_browser_authority(nested)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            _reject_browser_authority(nested)


def _authenticated(
    request: Request,
    identity: HumanIdentityService,
    *,
    now: datetime,
) -> AuthenticatedHuman:
    token = request.cookies.get(SESSION_COOKIE, "")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_REQUIRED", "message": "Web session is required"},
        )
    try:
        return identity.authenticate_session(session_token=token, now=now)
    except HumanAuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_SESSION", "message": "Web session is not usable"},
        ) from exc


def _csrf(
    request: Request,
    identity: HumanIdentityService,
    authority: AuthenticatedHuman,
) -> None:
    header_token = request.headers.get(CSRF_HEADER, "")
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    if not header_token or not cookie_token or header_token != cookie_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CSRF_REQUIRED", "message": "Valid CSRF proof is required"},
        )
    try:
        identity.assert_csrf(authority, header_token)
    except CsrfValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CSRF_INVALID", "message": "Valid CSRF proof is required"},
        ) from exc


def _authorized(
    authority: AuthenticatedHuman,
    permission: PortalPermission,
    *,
    unit_id: str | None = None,
) -> None:
    try:
        authority.assert_permission(permission, unit_id=unit_id)
    except HumanAuthorizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PORTAL_FORBIDDEN", "message": "Operation is not permitted"},
        ) from exc


def _a1_failure_code(message: str) -> str:
    """Map fixed, non-secret preflight messages to stable user-facing codes."""
    if "outside validity period" in message:
        return "A1_EXPIRED"
    if "CNPJ does not match" in message or "lacks issuer identity" in message:
        return "A1_CNPJ_MISMATCH"
    if "material is invalid" in message:
        return "A1_FILE_OR_PASSWORD_INVALID"
    return "A1_VALIDATION_FAILED"


# Portal operations that only read documents that already exist (fiscal
# retention): a canceled, refunded or suspended plan never blocks them.
COMMERCIAL_READ_ONLY_OPERATIONS = frozenset({"queryArchiveReference", "queryFiscalDocument"})


def create_portal_router(
    identity: HumanIdentityService,
    executor: HumanPortalExecutor | None,
    *,
    platform_surfaces: tuple[str, ...] = (),
    payroll_database: Any = None,
    esocial_synthetic_plan: Any = None,
    accounting_dossier_available: bool = False,
    economy_center_available: bool = False,
    economy_recovery_available: bool = False,
    fiscal_registry_unit_enabled: Callable[[str, str], bool] | None = None,
    certificate_vault: EncryptedA1Vault | None = None,
    mfa: HumanMfaService | None = None,
    production_authorities: tuple[Any, ...] = (),
    production_grants_readable: bool = True,
) -> APIRouter:
    router = APIRouter(prefix="/v1/portal", tags=["human-portal"])

    def production_lock(auth: AuthenticatedHuman, units: object) -> dict[str, Any]:
        """Server truth of the production lock, read from injected human grants.

        Informational only: emission still requires the exact grant for the
        cell at execution time. Nothing here can release production.
        """
        configured: dict[str, str] = {}
        if isinstance(units, list):
            for item in units:
                if isinstance(item, dict) and isinstance(item.get("unit_id"), str):
                    configured[item["unit_id"].strip().lower()] = item["unit_id"]
        released: set[str] = set()
        if production_grants_readable:
            for grant_authority in production_authorities:
                reader = getattr(grant_authority, "released_units", None)
                if callable(reader):
                    released.update(str(unit) for unit in reader(auth.tenant_id))
        allowed = (
            None if auth.account.unit_ids is None
            else {unit.strip().lower() for unit in auth.account.unit_ids}
        )
        visible = sorted(
            configured[unit] for unit in released
            if unit in configured and (allowed is None or unit in allowed)
        )
        return {
            "locked": not visible,
            "released_units": visible,
            "source": "server_production_grants" if production_grants_readable
            else "production_grants_unreadable",
        }

    def authority(request: Request) -> AuthenticatedHuman:
        auth = _authenticated(request, identity, now=datetime.now(UTC))
        if (
            mfa is not None and mfa.required_for(auth.account)
            and not mfa.is_enrolled(auth.account.account_id)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "MFA_ENROLLMENT_REQUIRED",
                        "message": "Ative o app autenticador para continuar"},
            )
        return auth

    def step_up(auth: AuthenticatedHuman) -> None:
        if mfa is not None and not mfa.has_recent_step_up(auth.session_id, datetime.now(UTC)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "STEP_UP_REQUIRED", "message": "Confirme o código do app"},
            )

    def require_executor() -> HumanPortalExecutor:
        if executor is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "code": "PORTAL_RUNTIME_NOT_READY",
                    "message": "Portal product executor is not configured",
                },
            )
        return executor

    @router.get("/certificates/a1/status")
    def inspect_a1(
        request: Request,
        response: Response,
        unit_id: str,
        issuer_cnpj: str,
        environment: FiscalEnvironment = FiscalEnvironment.HOMOLOGATION,
    ) -> dict[str, str]:
        """Confirm current vault readback for the authenticated fiscal scope.

        The endpoint never sends PKCS#12 bytes, password, storage path or
        decryption key to the browser. No mutation or fiscal operation occurs.
        """
        auth = authority(request)
        _authorized(auth, PortalPermission.CERTIFICATE_MANAGE, unit_id=unit_id)
        response.headers["Cache-Control"] = "no-store"
        if environment is not FiscalEnvironment.HOMOLOGATION:
            raise HTTPException(
                status_code=400, detail={"code": "A1_STATUS_HOMOLOGATION_ONLY"}
            )
        if certificate_vault is None:
            raise HTTPException(
                status_code=503, detail={"code": "A1_VAULT_UNAVAILABLE"}
            )
        scope = ExecutionScope(
            tenant_id=auth.tenant_id, unit_id=unit_id,
            environment=environment, correlation_id=uuid4().hex,
            host_namespace="fm-nfcore",
        )
        try:
            evidence = certificate_vault.inspect(
                scope=scope, issuer_cnpj=issuer_cnpj,
            )
        except (A1VaultUnavailable, FiscalValidationError, InvalidCertificateMaterialError):
            raise HTTPException(
                status_code=503,
                detail={"code": "A1_STATUS_UNVERIFIABLE",
                        "message": "Não foi possível confirmar a leitura do certificado"},
            ) from None
        if evidence is None:
            return {"status": "absent"}
        return {
            "status": "stored",
            "issuer_cnpj": evidence.issuer_cnpj,
            "expires_at": evidence.expires_at.isoformat(),
            "fingerprint_sha256": evidence.certificate_fingerprint_sha256,
        }

    @router.post("/certificates/a1")
    async def upload_a1(request: Request) -> dict[str, str]:
        auth = authority(request)
        _csrf(request, identity, auth)
        step_up(auth)
        if certificate_vault is None:
            raise HTTPException(
                status_code=503,
                detail={"code": "A1_VAULT_UNAVAILABLE",
                        "message": "Cofre A1 não configurado neste ambiente"},
            )
        if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
            raise HTTPException(415, detail={"code": "INVALID_CERTIFICATE_CONTENT_TYPE"})
        raw = await request.body()
        if len(raw) > 3_200_000:
            raise HTTPException(413, detail={"code": "CERTIFICATE_TOO_LARGE"})
        try:
            fields = json.loads(raw)
            if not isinstance(fields, dict) or set(fields) != {
                "unit_id", "environment", "issuer_cnpj", "pfx_base64", "password"
            }:
                raise ValueError
            unit_id = fields["unit_id"]
            issuer_cnpj = fields["issuer_cnpj"]
            environment = FiscalEnvironment(fields["environment"])
            if (
                not isinstance(unit_id, str) or not unit_id or
                not isinstance(issuer_cnpj, str) or
                not isinstance(fields["pfx_base64"], str) or
                not isinstance(fields["password"], str)
            ):
                raise ValueError
            certificate = base64.b64decode(fields["pfx_base64"], validate=True)
            password = fields["password"].encode("utf-8")
            if environment is not FiscalEnvironment.HOMOLOGATION:
                raise ValueError
        except (ValueError, TypeError, KeyError, UnicodeError, binascii.Error):
            raise HTTPException(
                400, detail={"code": "INVALID_A1_UPLOAD",
                             "message": "Dados do certificado A1 inválidos"},
            ) from None
        _authorized(auth, PortalPermission.CERTIFICATE_MANAGE, unit_id=unit_id)
        scope = ExecutionScope(
            tenant_id=auth.tenant_id, unit_id=unit_id,
            environment=environment, correlation_id=uuid4().hex,
            host_namespace="fm-nfcore",
        )
        try:
            evidence = certificate_vault.provision(
                scope=scope, issuer_cnpj=issuer_cnpj,
                pkcs12_bytes=certificate, password=password,
                actor=auth.account.account_id,
            )
        except FiscalSigningError as exc:
            # Preflight failures are not FiscalValidationError; they used to escape as HTTP 500.
            raise HTTPException(
                422, detail={"code": _a1_failure_code(str(exc)),
                             "message": "Certificado A1 inválido, vencido ou não pertence ao CNPJ"},
            ) from None
        except (A1VaultUnavailable, FiscalValidationError):
            raise HTTPException(
                422, detail={"code": "A1_VALIDATION_FAILED",
                             "message": "Certificado A1 inválido, vencido ou não pertence ao CNPJ"},
            ) from None
        except OSError:
            # Vault directory not writable/full: never leak paths or errno details.
            raise HTTPException(
                503, detail={"code": "A1_VAULT_UNAVAILABLE",
                             "message": "Cofre A1 indisponível para gravação neste ambiente"},
            ) from None
        return {
            "status": "stored",
            "issuer_cnpj": evidence.issuer_cnpj,
            "expires_at": evidence.expires_at.isoformat(),
            "fingerprint_sha256": evidence.certificate_fingerprint_sha256,
        }

    @router.get("/documents/{document_reference}/artifacts/{kind}")
    async def download_fiscal_artifact(
        document_reference: str,
        kind: str,
        request: Request,
        unit_id: str,
        environment: FiscalEnvironment = FiscalEnvironment.HOMOLOGATION,
    ) -> Response:
        """Serve immutable fiscal files to the same authorized human session."""
        auth = authority(request)
        _authorized(auth, PortalPermission.DOCUMENT_QUERY, unit_id=unit_id)
        if kind not in {"authorized_xml", "danfe", "auxiliary_pdf"}:
            raise HTTPException(400, detail={"code": "FISCAL_ARTIFACT_KIND_INVALID"})
        if not 1 <= len(document_reference) <= 256:
            raise HTTPException(400, detail={"code": "FISCAL_ARTIFACT_REFERENCE_INVALID"})
        reader = getattr(require_executor(), "fiscal_artifact", None)
        if not callable(reader):
            raise HTTPException(503, detail={"code": "FISCAL_ARTIFACT_READER_NOT_CONFIGURED"})
        content, media_type = reader(
            authority=auth, unit_id=unit_id, environment=environment,
            document_reference=document_reference, kind=FiscalArchiveKind(kind),
        )
        extension = "xml" if kind == "authorized_xml" else "pdf"
        disposition = "attachment" if extension == "xml" else "inline"
        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": f'{disposition}; filename="nfcore-documento.{extension}"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    def payroll_context(request: Request, unit_id: str, *, write: bool) -> Any:
        auth = authority(request)
        if not unit_id or unit_id != unit_id.strip() or len(unit_id) > 128:
            raise HTTPException(422, detail={"code": "INVALID_UNIT"})
        _authorized(auth, PortalPermission.PAYROLL_MANAGE, unit_id=unit_id)
        if write:
            _csrf(request, identity, auth)
        step_up(auth)
        units = require_executor().snapshot(authority=auth).get("authorized_units", ())
        if not any(
            item.get("unit_id") == unit_id and "homologation" in item.get("environments", [])
            for item in units
            if isinstance(item, dict)
        ):
            raise HTTPException(403, detail={"code": "PORTAL_FORBIDDEN"})
        if payroll_database is None:
            raise HTTPException(503, detail={"code": "PAYROLL_UNAVAILABLE"})
        scope = ExecutionScope(
            auth.tenant_id, unit_id, FiscalEnvironment.HOMOLOGATION, uuid4().hex, "fm-nfcore"
        )
        return scope, payroll_database.payroll(scope, auth.account.account_id)

    @router.get("/payroll")
    def payroll_read(request: Request, unit_id: str, response: Response) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        _, context = payroll_context(request, unit_id, write=False)
        try:
            with context as store:
                data: dict[str, Any] = store.read()
            return data
        except Exception:
            raise HTTPException(503, detail={"code": "PAYROLL_UNAVAILABLE"}) from None

    @router.post("/payroll")
    def payroll_write(
        request: Request, unit_id: str, response: Response, body: dict[str, Any]
    ) -> dict[str, int]:
        from pydantic import ValidationError

        from kordena_fiscal.application.payroll import Archive, Command, Conflict

        response.headers["Cache-Control"] = "no-store"
        _, context = payroll_context(request, unit_id, write=True)
        try:
            if "record" in body:
                command = Command.model_validate(body)
                with context as store:
                    revision = store.write(
                        command.record.category, command.record.code, command.revision, command
                    )
            else:
                removal = Archive.model_validate(body)
                with context as store:
                    revision = store.write(removal.category, removal.code, removal.revision, None)
            return {"revision": revision}
        except (ValidationError, FiscalValidationError):
            raise HTTPException(422, detail={"code": "INVALID_PAYROLL_RECORD"}) from None
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "PAYROLL_UNAVAILABLE"}) from None

    @router.get("/payroll/monthly")
    def monthly_read(request: Request, unit_id: str, response: Response) -> dict[str, Any]:
        from kordena_fiscal.application.monthly_payroll import feed, history

        response.headers["Cache-Control"] = "no-store"
        _, context = payroll_context(request, unit_id, write=False)
        try:
            with context as store:
                store.ensure_monthly()
                rows = history(store)
                return {key: {**row, "feed": feed(rows, key)} for key, row in rows.items()}
        except Exception:
            raise HTTPException(503, detail={"code": "PAYROLL_UNAVAILABLE"}) from None

    @router.post("/payroll/monthly/{operation}")
    def monthly_action(
        request: Request, unit_id: str, response: Response, operation: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        from kordena_fiscal.application.monthly_payroll import (
            Close,
            Factor,
            Real,
            close,
            factor,
            history,
            real,
            snapshot,
        )
        from kordena_fiscal.application.payroll import Conflict

        response.headers["Cache-Control"] = "no-store"
        scope, context = payroll_context(request, unit_id, write=True)
        try:
            with context as store:
                store.ensure_monthly()
                if operation in ("audit", "afd-audit"):
                    from kordena_fiscal.application.payroll_audit import Review, audit

                    review = Review.model_validate(body.get("review", {}))
                    body = {k: v for k, v in body.items() if k != "review"}
                    store.lock()
                    if operation == "audit":
                        return audit(store, snapshot(store, Close.model_validate(body)), review)
                if operation in ("afd-preview", "afd-close", "afd-audit"):
                    from kordena_fiscal.application.payroll_afd import import_afd

                    resolver = getattr(executor, "payroll_employer", None)
                    employer = resolver(scope) if callable(resolver) else None
                    if not employer:
                        raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
                    imported = import_afd(store, body, employer[0], operation == "afd-close")
                    if operation == "afd-audit":
                        return audit(store, imported, review)
                    return imported
                if operation == "preview":
                    return snapshot(store, Close.model_validate(body))
                if operation == "close-reviewed":
                    if set(body) != {"request", "digest"}:
                        raise ValueError("invalid reviewed payroll")
                    reviewed_close = Close.model_validate(body["request"])
                    store.lock()
                    if snapshot(store, reviewed_close)["digest"] != body["digest"]:
                        raise Conflict("STALE_REVISION")
                    return close(store, reviewed_close)
                if operation == "close":
                    return close(store, Close.model_validate(body))
                if operation == "factor-r":
                    return factor(history(store), Factor.model_validate(body))
                if operation == "lucro-real":
                    from kordena_fiscal.application.payroll_provisions import integrate

                    reviewed = Real.model_validate(body)
                    store.lock()
                    rows = integrate(store, history(store), reviewed.quarter.period_start)
                    return real(rows, reviewed)
                raise ValueError("Unknown operation")
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (ValueError, ArithmeticError):
            raise HTTPException(422, detail={"code": "INVALID_PAYROLL_RECORD"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "PAYROLL_UNAVAILABLE"}) from None

    @router.get("/payroll/provisions")
    def provisions_read(request: Request, unit_id: str, response: Response) -> dict[str, Any]:
        from kordena_fiscal.application.payroll_provisions import report

        _, context = payroll_context(request, unit_id, write=False)
        response.headers["Cache-Control"] = "no-store"
        try:
            with context as store:
                return report(store)
        except Exception:
            raise HTTPException(503, detail={"code": "PROVISIONS_UNAVAILABLE"}) from None

    @router.post("/payroll/obligations/{operation}")
    def obligations(
        request: Request, unit_id: str, operation: str, body: dict[str, Any]
    ) -> Response:
        from fastapi.responses import JSONResponse

        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.application.payroll_obligations import (
            Annual,
            Payslips,
            Review,
            income,
            payslips,
            process,
        )
        from kordena_fiscal.web.obligation_documents import render

        scope, context = payroll_context(request, unit_id, write=True)
        headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
        if operation not in ("preview", "close", "guides", "income", "payslips", "batches"):
            raise HTTPException(404, detail={"code": "UNKNOWN_OBLIGATION"})
        try:
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            if not employer:
                raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
            with context as store:
                if operation == "batches":
                    from kordena_fiscal.application.payroll_batches import BatchQuery, archive

                    query = BatchQuery.model_validate(body)
                    content, media, filename = archive(payslips(store, query, employer[0]), query)
                    headers["Content-Disposition"] = "attachment; filename=" + filename
                    return Response(content, media_type=media, headers=headers)
                if operation == "payslips":
                    result = payslips(store, Payslips.model_validate(body), employer[0])
                elif operation == "income":
                    result = income(store, Annual.model_validate(body), employer[0])
                else:
                    review = Review.model_validate(body)
                    result = process(store, review, employer[0], commit=operation == "close")
                    if operation == "guides" and not result["closed"]:
                        raise Conflict("OBLIGATIONS_STALE")
                if operation in ("preview", "close"):
                    return JSONResponse(
                        {k: v for k, v in result.items() if k not in ("income", "request")},
                        headers=headers,
                    )
                content, media, filename = render(result, operation)
                headers["Content-Disposition"] = "attachment; filename=" + filename
                return Response(content, media_type=media, headers=headers)
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (ValueError, ArithmeticError):
            raise HTTPException(422, detail={"code": "INVALID_OBLIGATIONS"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "OBLIGATIONS_UNAVAILABLE"}) from None

    @router.post("/payroll/provisions/{operation}")
    def provisions_payroll(
        request: Request, unit_id: str, operation: str, body: dict[str, Any]
    ) -> Response:
        from fastapi.responses import JSONResponse

        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.application.payroll_provisions import Statement, process

        _, context = payroll_context(request, unit_id, write=True)
        if operation not in ("preview", "close"):
            raise HTTPException(404, detail={"code": "UNKNOWN_PROVISIONS_OPERATION"})
        try:
            data = Statement.model_validate(body)
            with context as store:
                result = process(store, data, commit=operation == "close")
                return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (ValueError, ArithmeticError):
            raise HTTPException(422, detail={"code": "INVALID_PROVISIONS_PAYROLL"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "PROVISIONS_UNAVAILABLE"}) from None

    @router.post("/payroll/collective/{operation}")
    def collective_payroll(
        request: Request, unit_id: str, operation: str, body: dict[str, Any]
    ) -> Response:
        from fastapi.responses import JSONResponse

        from kordena_fiscal.application.collective_payroll import Submission, process
        from kordena_fiscal.application.payroll import Conflict

        _, context = payroll_context(request, unit_id, write=True)
        if operation not in ("preview", "close"):
            raise HTTPException(404, detail={"code": "UNKNOWN_COLLECTIVE_OPERATION"})
        try:
            data = Submission.model_validate(body)
            with context as store:
                result = process(store, data, commit=operation == "close")
                return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (ValueError, ArithmeticError):
            raise HTTPException(422, detail={"code": "INVALID_COLLECTIVE_PAYROLL"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "COLLECTIVE_UNAVAILABLE"}) from None

    @router.post("/payroll/events/{operation}")
    def payroll_event(
        request: Request, unit_id: str, operation: str, body: dict[str, Any]
    ) -> Response:
        from fastapi.responses import JSONResponse

        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.application.payroll_events import Batch, process
        from kordena_fiscal.web.payroll_documents import documents

        scope, context = payroll_context(request, unit_id, write=True)
        headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
        if operation not in ("preview", "issue", "issue-reviewed"):
            raise HTTPException(404, detail={"code": "UNKNOWN_EVENT_OPERATION"})
        try:
            reviewed = operation == "issue-reviewed"
            if reviewed and set(body) != {"request", "digests"}:
                raise ValueError
            batch = Batch.model_validate(body["request"] if reviewed else body)
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            if not employer:
                raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
            with context as store:
                if reviewed:
                    preview = process(store, batch, employer=employer, commit=False)
                    if [row["digest"] for row in preview] != body["digests"]:
                        raise Conflict("STALE_REVISION")
                rows = process(store, batch, employer=employer, commit=operation != "preview")
                content, media, filename = documents(batch, rows)
                if operation == "preview":
                    return JSONResponse({"rows": rows}, headers=headers)
                headers["Content-Disposition"] = "attachment; filename=" + filename
                return Response(content, media_type=media, headers=headers)
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (ValueError, ArithmeticError):
            raise HTTPException(422, detail={"code": "INVALID_PAYROLL_EVENT"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "PAYROLL_EVENT_UNAVAILABLE"}) from None

    @router.get("/payroll/esocial")
    def esocial_read(request: Request, unit_id: str, response: Response) -> dict[str, Any]:
        from kordena_fiscal.application.esocial_payroll import personnel_sources
        from kordena_fiscal.application.esocial_projection import payroll_readiness
        from kordena_fiscal.application.esocial_reviewed import leave_sources, profile_reference
        from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas
        from kordena_fiscal.xml.schema import SchemaIntegrityError, XmlSchemaValidationError

        scope, context = payroll_context(request, unit_id, write=False)
        response.headers["Cache-Control"] = "no-store"
        try:
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            with context as store:
                result = payroll_readiness(store)
                result["profile_sha256"] = profile_reference(store, employer) if employer else None
                result["leave_sources"] = leave_sources(store)
                result["personnel_sources"] = personnel_sources(store)
                # R1-FOLHA-020/021: references only (no CPF or names), additive keys.
                from kordena_fiscal.application.esocial_dp_events import (
                    cession_sources,
                    intern_change_sources,
                    registry_sources,
                    reinstatement_sources,
                    tsv_end_sources,
                )
                from kordena_fiscal.application.esocial_payroll import KINDS

                result["category_sources"] = personnel_sources(
                    store, tuple(str(k) for k in KINDS)
                )
                result["tsv_end_sources"] = tsv_end_sources(store)
                result["registry_sources"] = registry_sources(store)
                # R1-FOLHA-036: cessão, reintegração e alteração de estágio.
                result["cession_sources"] = cession_sources(store)
                result["reinstatement_sources"] = reinstatement_sources(store)
                result["intern_change_sources"] = intern_change_sources(store)
                # R1-FOLHA-037: SST (S-2210, S-2220, S-2240) on active employee contracts.
                from kordena_fiscal.application.esocial_sst_events import sst_sources

                result["sst_sources"] = sst_sources(store)
                result["simulation_available"] = esocial_synthetic_plan is not None
                if esocial_synthetic_plan is not None:
                    result["history"] = esocial_synthetic_plan.history(store)
            try:
                configured_esocial_schemas()
                result["official_schemas"] = "available"
            except (SchemaIntegrityError, XmlSchemaValidationError):
                result["official_schemas"] = "blocked"
            result["certificate"] = "blocked"
            if employer and certificate_vault is not None:
                try:
                    result["certificate"] = (
                        "available" if certificate_vault.inspect(
                            scope=scope, issuer_cnpj=employer[0],
                        ) else "absent"
                    )
                except (A1VaultUnavailable, FiscalSigningError, FiscalValidationError):
                    pass
            return result
        except Exception:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None

    @router.post("/payroll/esocial/rubric-preview")
    def esocial_rubric_preview(
        request: Request, unit_id: str, body: dict[str, Any],
    ) -> Response:
        from kordena_fiscal.application.esocial_projection import RubricReview, sign_rubric_preview
        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.domain.identifiers import Cnpj
        from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas
        from kordena_fiscal.xml.schema import SchemaIntegrityError, XmlSchemaValidationError

        scope, context = payroll_context(request, unit_id, write=True)
        auth = authority(request)
        _authorized(auth, PortalPermission.CERTIFICATE_MANAGE, unit_id=unit_id)
        if certificate_vault is None:
            raise HTTPException(503, detail={"code": "A1_VAULT_UNAVAILABLE"})
        try:
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            if not employer:
                raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
            review = RubricReview.model_validate(body)
            schemas = configured_esocial_schemas()
            with context as store:
                signed, source = sign_rubric_preview(
                    store, review, issuer=Cnpj(employer[0]), now=datetime.now(UTC),
                    vault=certificate_vault, schemas=schemas,
                )
            return Response(
                signed, media_type="application/xml",
                headers={
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                    "Content-Disposition": 'attachment; filename="S-1010-sandbox-preview.xml"',
                    "X-NFCore-Source-SHA256": source,
                    "X-NFCore-Mode": "simulation-preview-no-dispatch",
                },
            )
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (A1VaultUnavailable, SchemaIntegrityError, FiscalSigningError):
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None
        except (ValueError, FiscalValidationError, XmlSchemaValidationError):
            raise HTTPException(422, detail={"code": "INVALID_ESOCIAL_REVIEW"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None

    @router.post("/payroll/esocial/simulate")
    def esocial_simulate(
        request: Request, unit_id: str, body: dict[str, Any], expected_source: str,
    ) -> dict[str, Any]:
        from kordena_fiscal.application.esocial_projection import RubricReview, sign_rubric_preview
        from kordena_fiscal.application.esocial_reviewed import (
            REVIEW_ADAPTER,
            sign_reviewed_preview,
        )
        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.domain.identifiers import Cnpj
        from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

        scope, context = payroll_context(request, unit_id, write=True)
        _authorized(authority(request), PortalPermission.CERTIFICATE_MANAGE, unit_id=unit_id)
        plan = esocial_synthetic_plan
        if plan is None or certificate_vault is None:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"})
        try:
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            if not employer:
                raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
            schemas = configured_esocial_schemas()
            now = datetime.now(UTC)
            code = body.get("event", "S-1010")
            with context as store:
                if code == "S-1010":
                    signed, source = sign_rubric_preview(
                        store, RubricReview.model_validate(body), issuer=Cnpj(employer[0]),
                        now=now, vault=certificate_vault, schemas=schemas,
                    )
                else:
                    signed, source = sign_reviewed_preview(
                        store, REVIEW_ADAPTER.validate_python(body), employer=employer, now=now,
                        vault=certificate_vault, schemas=schemas,
                    )
                if source != expected_source:
                    raise Conflict("STALE_PAYROLL_REFERENCE")
                signed = plan.archive(store, source, code, signed)
            # Commit encrypted payload before touching the canonical queue.
            # Replay always recovers the original signed Id after interruption.
            _, next_context = payroll_context(request, unit_id, write=True)
            with next_context as store:
                if not callable(resolver) or resolver(scope) != employer:
                    raise Conflict("STALE_PAYROLL_REFERENCE")
                from kordena_fiscal.application.esocial_projection import rubric_xml
                from kordena_fiscal.application.esocial_reviewed import reviewed_xml

                if code == "S-1010":
                    _, current = rubric_xml(
                        store, RubricReview.model_validate(body), issuer=Cnpj(employer[0]), now=now,
                    )
                else:
                    _, current = reviewed_xml(
                        store, REVIEW_ADAPTER.validate_python(body), employer=employer, now=now,
                    )
                if current != source:
                    raise Conflict("STALE_PAYROLL_REFERENCE")
                restored = plan.archive(store, source, code, signed)
                result: dict[str, Any] = plan.simulate(
                    store, source=source, code=code, signed=restored, issuer=employer[0],
                    vault=certificate_vault, schemas=schemas, now=datetime.now(UTC),
                )
                return result
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except ValueError:
            raise HTTPException(422, detail={"code": "INVALID_ESOCIAL_REVIEW"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None

    @router.post("/payroll/esocial/reviewed-preview")
    def esocial_reviewed_preview(
        request: Request, unit_id: str, body: dict[str, Any],
    ) -> Response:
        from kordena_fiscal.application.esocial_reviewed import (
            REVIEW_ADAPTER,
            sign_reviewed_preview,
        )
        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas
        from kordena_fiscal.xml.schema import SchemaIntegrityError, XmlSchemaValidationError

        scope, context = payroll_context(request, unit_id, write=True)
        auth = authority(request)
        _authorized(auth, PortalPermission.CERTIFICATE_MANAGE, unit_id=unit_id)
        if certificate_vault is None:
            raise HTTPException(503, detail={"code": "A1_VAULT_UNAVAILABLE"})
        try:
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            if not employer:
                raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
            review = REVIEW_ADAPTER.validate_python(body)
            schemas = configured_esocial_schemas()
            with context as store:
                signed, source = sign_reviewed_preview(
                    store, review, employer=employer, now=datetime.now(UTC),
                    vault=certificate_vault, schemas=schemas,
                )
            return Response(
                signed, media_type="application/xml",
                headers={
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                    "Content-Disposition": (
                        f'attachment; filename="{review.event}-sandbox-preview.xml"'
                    ),
                    "X-NFCore-Source-SHA256": source,
                    "X-NFCore-Mode": "simulation-preview-no-dispatch",
                },
            )
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except (A1VaultUnavailable, SchemaIntegrityError, FiscalSigningError):
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None
        except (ValueError, FiscalValidationError, XmlSchemaValidationError):
            raise HTTPException(422, detail={"code": "INVALID_ESOCIAL_REVIEW"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None

    @router.post("/payroll/esocial/totalizers/reconcile")
    def esocial_totalizers_reconcile(
        request: Request, unit_id: str, body: dict[str, Any], response: Response,
    ) -> dict[str, Any]:
        """R1-FOLHA-038: read returned totalizers; no signing, dispatch or storage."""
        from kordena_fiscal.application.esocial_reviewed import profile_reference
        from kordena_fiscal.application.esocial_totalizers import (
            TOTALIZER_ADAPTER,
            reconcile_totalizers,
        )
        from kordena_fiscal.application.payroll import Conflict
        from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas
        from kordena_fiscal.xml.schema import SchemaIntegrityError

        scope, context = payroll_context(request, unit_id, write=True)
        response.headers["Cache-Control"] = "no-store"
        try:
            resolver = getattr(executor, "payroll_employer", None)
            employer = resolver(scope) if callable(resolver) else None
            if not employer:
                raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
            review = TOTALIZER_ADAPTER.validate_python(body)
            schemas = configured_esocial_schemas()
            with context as store:
                store.lock()
                return reconcile_totalizers(
                    store, review, employer=employer,
                    profile=profile_reference(store, employer),
                    schemas=schemas, now=datetime.now(UTC),
                )
        except Conflict as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from None
        except SchemaIntegrityError:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None
        except ValueError:
            raise HTTPException(422, detail={"code": "INVALID_TOTALIZER_REVIEW"}) from None
        except Exception:
            raise HTTPException(503, detail={"code": "ESOCIAL_UNAVAILABLE"}) from None

    @router.get("/integrations/catalog")
    def integration_catalog(
        request: Request, unit_id: str, response: Response,
    ) -> dict[str, object]:
        auth = authority(request)
        if not unit_id.strip() or len(unit_id) > 128:
            raise HTTPException(422, detail={"code": "INVALID_UNIT"})
        _authorized(auth, PortalPermission.INTEGRATION_MANAGE, unit_id=unit_id)
        response.headers["Cache-Control"] = "no-store"
        try:
            from kordena_fiscal.web.erp_center import contracts

            return {"rows": contracts()}
        except (ImportError, OSError, ValueError, KeyError, RuntimeError):
            raise HTTPException(503, detail={"code": "ERP_CATALOG_UNAVAILABLE"}) from None

    @router.get("/fiscal-settings")
    def fiscal_settings(
        request: Request, response: Response, unit_id: str,
        environment: FiscalEnvironment = FiscalEnvironment.HOMOLOGATION,
    ) -> dict[str, Any]:
        """NFS-e defaults and the masked NFC-e CSC of one unit and environment."""
        auth = authority(request)
        if not unit_id.strip() or len(unit_id) > 128:
            raise HTTPException(422, detail={"code": "INVALID_UNIT"})
        _authorized(auth, PortalPermission.CONFIGURATION_WRITE, unit_id=unit_id)
        response.headers["Cache-Control"] = "no-store"
        reader = getattr(require_executor(), "fiscal_settings", None)
        if not callable(reader):
            raise HTTPException(503, detail={"code": "FISCAL_SETTINGS_NOT_READY"})
        result = dict(reader(authority=auth, unit_id=unit_id, environment=environment.value))
        _safe_payload(result)
        return result

    def commercial_standing(auth: AuthenticatedHuman) -> Mapping[str, Any] | None:
        """Tenant plan standing; platform administrators are never gated by it."""
        if auth.account.platform_admin:
            return None
        reader = getattr(executor, "commercial_standing", None)
        if not callable(reader):
            return None
        standing = reader(authority=auth)
        return standing if isinstance(standing, Mapping) else None

    @router.get("/bootstrap")
    async def bootstrap(request: Request) -> dict[str, Any]:
        auth = authority(request)
        _authorized(auth, PortalPermission.PORTAL_READ)
        projection = dict(require_executor().snapshot(authority=auth))
        projection["commercial_access"] = commercial_standing(auth)
        # Informational only. The service still authenticates every operation.
        projection["accounting_dossier_available"] = (
            accounting_dossier_available and auth.account.role.value == "accountant"
        )
        projection["economy_center_available"] = (
            economy_center_available and PortalPermission.AUDIT_READ in auth.permissions
        )
        projection["economy_recovery_available"] = (
            economy_recovery_available and PortalPermission.AUDIT_READ in auth.permissions
        )
        available = projection.get("available_surfaces")
        if isinstance(available, (list, tuple)):
            normalized = [
                str(item)
                for item in available
                if (
                    _SURFACE_PERMISSIONS.get(str(item)) is None
                    or _SURFACE_PERMISSIONS[str(item)] in auth.permissions
                )
            ]
            if auth.account.platform_admin:
                for platform_surface in platform_surfaces:
                    if platform_surface not in normalized:
                        normalized.append(platform_surface)
            registry_units: list[str] = []
            authorized_units = projection.get("authorized_units")
            if (
                fiscal_registry_unit_enabled is not None
                and isinstance(authorized_units, list)
                and (
                    PortalPermission.CONFIGURATION_WRITE in auth.permissions
                    or (auth.account.role.value == "accountant"
                        and auth.account.unit_ids is not None)
                )
            ):
                for item in authorized_units:
                    if not isinstance(item, dict):
                        continue
                    unit_id = item.get("unit_id")
                    if (
                        isinstance(unit_id, str)
                        and (auth.account.unit_ids is None or unit_id in auth.account.unit_ids)
                        and fiscal_registry_unit_enabled(auth.tenant_id, unit_id)
                    ):
                        registry_units.append(unit_id)
                if registry_units and "fiscal-registry" not in normalized:
                    normalized.append("fiscal-registry")
            projection["fiscal_registry_units"] = sorted(set(registry_units))
            if projection["economy_center_available"] and "fiscal-economy" not in normalized:
                normalized.append("fiscal-economy")
            projection["available_surfaces"] = normalized
        lock = production_lock(auth, projection.get("authorized_units"))
        projection["production_lock"] = lock
        declared = projection.get("production_state")
        if not lock["locked"]:
            projection["production_state"] = "APPROVED"
        elif not isinstance(declared, str) or declared.strip().upper() in {
            "", "READY", "APPROVED",
        }:
            # Fail closed: without an active grant nothing reads as released.
            projection["production_state"] = "HUMAN_APPROVAL_REQUIRED"
        _safe_payload(projection)
        unit_ids = sorted(auth.account.unit_ids) if auth.account.unit_ids is not None else None
        return {
            "product": "FM NFCORE",
            "version": "1.0",
            "tenant_id": auth.account.tenant_id,
            "unit_ids": unit_ids,
            "role": auth.account.role.value,
            "platform_admin": auth.account.platform_admin,
            "permissions": sorted(permission.value for permission in auth.permissions),
            "supported_documents": ["nfe", "nfce", "nfse"],
            "projection": projection,
        }

    @router.get("/surfaces/{surface_id}")
    async def surface(surface_id: str, request: Request) -> dict[str, Any]:
        permission = _SURFACE_PERMISSIONS.get(surface_id)
        if permission is None or (surface_id == "fiscal-economy" and not economy_center_available):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "UNKNOWN_PORTAL_SURFACE", "message": "Unknown portal surface"},
            )
        auth = authority(request)
        unit_id = request.query_params.get("unit_id")
        _authorized(auth, permission, unit_id=unit_id)
        try:
            raw_environment = request.query_params.get("environment")
            environment = FiscalEnvironment(raw_environment) if raw_environment else None
            limit = int(request.query_params.get("limit", "100"))
            offset = int(request.query_params.get("offset", "0"))
            if not 1 <= limit <= 100 or not 0 <= offset <= 10000:
                raise ValueError("invalid page")
            if unit_id is not None and not unit_id.strip():
                raise ValueError("blank unit")
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_SURFACE_FILTER",
                    "message": "Invalid unit, environment or page",
                },
            ) from exc
        projected_rows = require_executor().surface(
            surface_id="tax-reform" if surface_id == "fiscal-economy" else surface_id,
            authority=auth,
            unit_id=unit_id,
            environment=environment,
            limit=limit,
            offset=offset,
        )
        rows = [dict(row) for row in projected_rows]
        _safe_payload(rows)
        return {"surface": surface_id, "rows": rows}

    def recovery_method(name: str) -> Any:
        method = getattr(require_executor(), name, None)
        if not callable(method):
            raise HTTPException(503, detail={"code": "FISCAL_RECOVERY_NOT_READY"})
        return method

    @router.get("/fiscal-intents")
    async def fiscal_intents(
        request: Request,
        unit_id: str,
        environment: FiscalEnvironment = FiscalEnvironment.HOMOLOGATION,
    ) -> dict[str, Any]:
        auth = authority(request)
        _authorized(auth, PortalPermission.PORTAL_READ, unit_id=unit_id)
        return {
            "rows": list(
                recovery_method("fiscal_intents")(
                    authority=auth, unit_id=unit_id, environment=environment
                )
            )
        }

    @router.post("/fiscal-intents/prepare/{operation_id}")
    async def prepare_intent(
        operation_id: str, request: Request, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        auth = authority(request)
        _reject_browser_authority(payload)
        _csrf(request, identity, auth)
        return dict(
            recovery_method("prepare_fiscal_intent")(
                authority=auth,
                operation_id=operation_id,
                payload=payload,
                idempotency_key=request.headers.get("Idempotency-Key"),
            )
        )

    @router.post("/fiscal-intents/{intent_id}/resume")
    async def resume_intent(
        intent_id: str, request: Request, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        auth = authority(request)
        _reject_browser_authority(payload)
        _csrf(request, identity, auth)
        result = dict(
            recovery_method("resume_fiscal_intent")(
                authority=auth,
                intent_id=intent_id,
                payload=payload,
                idempotency_key=request.headers.get("Idempotency-Key"),
            )
        )
        _safe_payload(result)
        return result

    @router.post("/operations/{operation_id}")
    async def execute_operation(
        operation_id: str,
        request: Request,
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        permission = _OPERATION_PERMISSIONS.get(operation_id)
        if permission is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "UNKNOWN_PORTAL_OPERATION", "message": "Unknown portal operation"},
            )
        auth = authority(request)
        _reject_browser_authority(payload)
        unit_id = payload.get("unit_id")
        if unit_id is not None and not isinstance(unit_id, str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "INVALID_UNIT", "message": "unit_id must be text"},
            )
        _authorized(auth, permission, unit_id=unit_id)
        _csrf(request, identity, auth)
        if operation_id in STEP_UP_OPERATIONS:
            step_up(auth)
        idempotency_key = request.headers.get("Idempotency-Key")
        if operation_id in _IDEMPOTENT_MUTATIONS and not (idempotency_key or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "MISSING_IDEMPOTENCY_KEY",
                    "message": "Idempotency-Key is required",
                },
            )
        commercial = (
            None if operation_id in COMMERCIAL_READ_ONLY_OPERATIONS else commercial_standing(auth)
        )
        if commercial is not None and commercial.get("code") == "COMMERCIAL_ACCESS_REVOKED":
            # A canceled, refunded or suspended plan revokes new portal work.
            # Existing documents remain readable (read routes and the query
            # operations in COMMERCIAL_READ_ONLY_OPERATIONS). An
            # expired period or a reached limit is refused by the fiscal guard
            # at the moment a document or CNPJ would be created.
            denial_code = str(commercial.get("code") or "COMMERCIAL_ACCESS_REVOKED")
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail={"code": denial_code, "message": customer_message(denial_code)},
            )
        result = dict(
            require_executor().execute(
                operation_id=operation_id,
                authority=auth,
                payload=payload,
                idempotency_key=idempotency_key.strip() if idempotency_key else None,
            )
        )
        _safe_payload(result)
        return result

    @router.get("/egress/{tenant_id}/{unit_id}/{environment}/{destination_id}")
    async def review_egress(
        tenant_id: str,
        unit_id: str,
        environment: FiscalEnvironment,
        destination_id: str,
        request: Request,
    ) -> dict[str, Any]:
        auth = authority(request)
        if not auth.account.platform_admin:
            raise HTTPException(403, detail={"code": "EGRESS_FORBIDDEN"})
        method = getattr(require_executor(), "egress_request", None)
        if not callable(method):
            raise HTTPException(503, detail={"code": "EGRESS_RUNTIME_NOT_READY"})
        result = dict(
            method(
                authority=auth,
                tenant_id=tenant_id,
                unit_id=unit_id,
                environment=environment,
                destination_id=destination_id,
            )
        )
        _safe_payload(result)
        return result

    @router.post("/egress/{tenant_id}/{unit_id}/{environment}/{destination_id}/{decision}")
    async def decide_egress(
        tenant_id: str,
        unit_id: str,
        environment: FiscalEnvironment,
        destination_id: str,
        decision: str,
        request: Request,
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        auth = authority(request)
        if not auth.account.platform_admin:
            raise HTTPException(403, detail={"code": "EGRESS_FORBIDDEN"})
        _csrf(request, identity, auth)
        step_up(auth)
        _reject_browser_authority(payload)
        if set(payload) - {"url", "expires_at", "expected_version"}:
            raise HTTPException(400, detail={"code": "INVALID_EGRESS_DECISION"})
        key = request.headers.get("Idempotency-Key", "").strip()
        if not key:
            raise HTTPException(400, detail={"code": "MISSING_IDEMPOTENCY_KEY"})
        method = getattr(require_executor(), "configure", None)
        if not callable(method):
            raise HTTPException(503, detail={"code": "EGRESS_RUNTIME_NOT_READY"})
        result = dict(
            method(
                authority=auth,
                tenant_id=tenant_id,
                surface_id="webhooks",
                decision=decision,
                idempotency_key=key,
                payload={
                    "unit_id": unit_id,
                    "environment": environment.value,
                    "expected_version": payload.get("expected_version"),
                    "values": {
                        "destination_id": destination_id,
                        "url": payload.get("url", ""),
                        "expires_at": payload.get("expires_at", ""),
                    },
                },
            )
        )
        _safe_payload(result)
        return result

    return router
