"""Platform-admin HTTP surface for the governed fiscal production release.

Each mutation needs the human session, CSRF, the platform_admin flag, a recent
MFA step-up and an explicit human approval reference. Releasing a cell never
skips the official homologation evidence of that exact cell.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Body, HTTPException, Request

from kordena_fiscal.application.fiscal_production_grants import (
    FiscalProductionGrantAdministration,
)
from kordena_fiscal.control_plane.models import AdminPrincipal, ControlPlanePermission
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    FiscalDocumentKind,
    FiscalDomainError,
    FiscalValidationError,
)
from kordena_fiscal.gateway.production_activation import (
    ProductionActivationKey,
    ProductionActivationRecord,
)
from kordena_fiscal.gateway.provider import ProviderOperation
from kordena_fiscal.security.human_identity import AuthenticatedHuman, HumanIdentityService
from kordena_fiscal.security.human_mfa import HumanMfaService
from kordena_fiscal.web.portal_api import _authenticated, _csrf

_KEY_FIELDS = frozenset(
    {"tenant_id", "unit_id", "provider_id", "document_kind", "uf", "municipality_ibge_code",
     "operation"}
)


def _mapping(record: ProductionActivationRecord) -> dict[str, object]:
    key = record.key
    return {
        "tenant_id": key.tenant_id, "unit_id": key.unit_id, "provider_id": key.provider_id,
        "document_kind": key.document_kind.value, "uf": key.jurisdiction.state_code,
        "municipality_ibge_code": key.jurisdiction.municipality_ibge_code,
        "operation": key.operation.value, "state": record.state.value,
        "approval_reference": record.approval_reference,
        "external_evidence_id": record.external_evidence_id,
        "changed_by": record.changed_by, "changed_at": record.changed_at.isoformat(),
    }


def _key(payload: dict[str, Any]) -> ProductionActivationKey:
    raw = payload.get("cell")
    if not isinstance(raw, dict) or set(raw) != _KEY_FIELDS:
        raise FiscalValidationError("cell must name exactly one production cell")
    municipality = raw["municipality_ibge_code"]
    if municipality is not None and not isinstance(municipality, str):
        raise FiscalValidationError("municipality_ibge_code must be text or null")
    return ProductionActivationKey(
        tenant_id=str(raw["tenant_id"]), unit_id=str(raw["unit_id"]),
        provider_id=str(raw["provider_id"]),
        document_kind=FiscalDocumentKind(str(raw["document_kind"])),
        jurisdiction=BrazilianJurisdiction(str(raw["uf"]), municipality),
        operation=ProviderOperation(str(raw["operation"])),
    )


def create_fiscal_production_grant_router(
    identity: HumanIdentityService,
    mfa: HumanMfaService | None,
    administration: FiscalProductionGrantAdministration,
) -> APIRouter:
    router = APIRouter(prefix="/v1/admin/fiscal-production", tags=["fiscal-production"])

    def actor(request: Request, *, mutation: bool) -> tuple[AuthenticatedHuman, AdminPrincipal]:
        now = datetime.now(UTC)
        auth = _authenticated(request, identity, now=now)
        if not auth.account.platform_admin:
            raise HTTPException(403, detail={"code": "PLATFORM_ADMIN_REQUIRED"})
        if mutation:
            _csrf(request, identity, auth)
            if mfa is None:
                raise HTTPException(503, detail={"code": "FISCAL_PRODUCTION_MFA_UNAVAILABLE"})
            if not mfa.has_recent_step_up(auth.session_id, now):
                raise HTTPException(403, detail={"code": "STEP_UP_REQUIRED"})
        return auth, AdminPrincipal(
            actor_id=auth.account.account_id,
            permissions=frozenset({ControlPlanePermission.CAPABILITY_WRITE}),
            global_scope=True,
        )

    @router.get("/grants")
    async def grants(request: Request, tenant_id: str | None = None) -> dict[str, object]:
        actor(request, mutation=False)
        try:
            records = administration.latest(tenant_id)
        except FiscalValidationError:
            raise HTTPException(400, detail={"code": "INVALID_TENANT"}) from None
        return {"grants": [_mapping(record) for record in records]}

    @router.post("/grants/approve")
    async def approve(
        request: Request, payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, object]:
        _, principal = actor(request, mutation=True)
        reference = payload.get("approval_reference")
        if set(payload) != {"cell", "approval_reference"} or not isinstance(reference, str):
            raise HTTPException(400, detail={"code": "INVALID_PRODUCTION_APPROVAL"})
        try:
            record = administration.approve(
                actor=principal, key=_key(payload), approval_reference=reference,
                correlation_id=uuid4().hex,
            )
        except (FiscalDomainError, ValueError) as exc:
            raise HTTPException(
                409, detail={"code": "PRODUCTION_APPROVAL_REFUSED", "message": str(exc)},
            ) from None
        return {"grant": _mapping(record)}

    @router.post("/grants/revoke")
    async def revoke(
        request: Request, payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, object]:
        _, principal = actor(request, mutation=True)
        if set(payload) != {"cell"}:
            raise HTTPException(400, detail={"code": "INVALID_PRODUCTION_REVOCATION"})
        try:
            record = administration.revoke(
                actor=principal, key=_key(payload), correlation_id=uuid4().hex,
            )
        except (FiscalDomainError, ValueError) as exc:
            raise HTTPException(
                409, detail={"code": "PRODUCTION_REVOCATION_REFUSED", "message": str(exc)},
            ) from None
        return {"grant": _mapping(record)}

    return router


__all__ = ["create_fiscal_production_grant_router"]
