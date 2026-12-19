"""Neutral administrative fiscal registry, using existing human authority."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from kordena_fiscal.contract_packs import FM_PRODUCT_CONTRACT_REGISTRY, ProductContractPackRegistry
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.runtime.fiscal_registry_service import record_change, record_query
from kordena_fiscal.runtime.sale_facts import _unique
from kordena_fiscal.runtime.sales_governance import (
    CONTRACT,
    MAX_CONTENT,
    NATIVE_HOST,
    GovernanceModuleDenied,
    GovernedRegistry,
    identifier,
    require_registry_module,
)
from kordena_fiscal.security.human_identity import (
    HumanIdentityService,
    PortalPermission,
    PortalRole,
)
from kordena_fiscal.security.human_mfa import HumanMfaService
from kordena_fiscal.tax import TaxRuleAmbiguityError, TaxRuleNotFoundError

from .portal_api import _authenticated, _authorized, _csrf


def fiscal_registry_unit_enabled(
    factory: FiscalUnitOfWorkFactory, tenant_id: str, unit_id: str,
) -> bool:
    """Informational projection; commands recheck independently."""
    try:
        scope = ExecutionScope(
            tenant_id, unit_id, FiscalEnvironment.HOMOLOGATION, "registry-navigation", NATIVE_HOST,
        )
        with factory() as uow:
            registration = uow.control_plane.get_unit(tenant_id, unit_id)
            if registration is None or scope.environment not in registration.enabled_environments:
                return False
            require_registry_module(uow, scope)
        return True
    except FiscalValidationError:
        return False


def create_fiscal_registry_router(
    factory: FiscalUnitOfWorkFactory, identity: HumanIdentityService,
    mfa: HumanMfaService | None, key: bytes,
    *, pack_registry: ProductContractPackRegistry = FM_PRODUCT_CONTRACT_REGISTRY,
) -> APIRouter:
    router = APIRouter(prefix="/v1/portal/fiscal-registry", tags=["fiscal-registry"])

    async def fiscal_registry(operation: str, request: Request) -> JSONResponse:
        now = datetime.now(UTC)
        auth = _authenticated(request, identity, now=now)
        _csrf(request, identity, auth)
        if mfa is None:
            raise HTTPException(503, detail={"code": "FISCAL_REGISTRY_MFA_UNAVAILABLE"})
        if not mfa.has_recent_step_up(auth.session_id, now):
            raise HTTPException(403, detail={"code": "STEP_UP_REQUIRED"})
        if operation not in {"query", "change"}:
            raise HTTPException(404, detail={"code": "FISCAL_REGISTRY_UNKNOWN_OPERATION"})
        try:
            raw = bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > MAX_CONTENT:
                    raise HTTPException(413, detail={"code": "FISCAL_REGISTRY_TOO_LARGE"})
            body = json.loads(raw, object_pairs_hook=_unique)
            if not isinstance(body, dict) or set(body) != {
                "unit_id", "binding_id", "request",
            }:
                raise FiscalValidationError("invalid administrative request")
            unit_id = identifier(body["unit_id"])
            command = body["request"]
            if not isinstance(command, dict):
                raise FiscalValidationError("invalid administrative command")
            binding_id = body["binding_id"]
            _authorized(auth, PortalPermission.PORTAL_READ, unit_id=unit_id)
            with factory() as uow:
                environment = FiscalEnvironment.HOMOLOGATION
                correlation = uuid4().hex
                if binding_id is None:
                    scope = ExecutionScope(
                        auth.tenant_id, unit_id, environment, correlation, NATIVE_HOST,
                    )
                    tenant, unit = auth.tenant_id, unit_id
                else:
                    binding = uow.bindings.get_by_id(identifier(binding_id))
                    if (
                        binding is None or binding.fiscal_account_id.value != auth.tenant_id
                        or binding.fiscal_unit_id.value != unit_id
                    ):
                        raise HTTPException(403, detail={"code": "FISCAL_BINDING_DENIED"})
                    scope = binding.to_execution_scope(
                        environment=environment, correlation_id=correlation,
                    )
                    tenant, unit = binding.host_scope.tenant_id, binding.host_scope.unit_id
                require_registry_module(uow, scope)
                reg = GovernedRegistry(
                    uow, scope, tenant, unit, key, native=binding_id is None,
                )
                if operation == "query":
                    # Fiscal content only for configuration managers or the
                    # designated accountant of the exact fiscal unit.
                    designated = (
                        auth.account.role is PortalRole.ACCOUNTANT
                        and auth.account.unit_ids is not None and unit_id in auth.account.unit_ids
                    )
                    if not designated:
                        _authorized(auth, PortalPermission.CONFIGURATION_WRITE, unit_id=unit_id)
                    if (
                        set(command) not in (
                            {"contract_version", "kind", "external_id"},
                            {"contract_version", "kind", "external_id", "version"},
                        ) or command["contract_version"] != CONTRACT
                    ):
                        raise FiscalValidationError("invalid registry query")
                    if command["kind"] == "policy":
                        result = record_query(reg, command)
                    else:
                        kind = identifier(command["kind"])
                        external_id = identifier(command["external_id"])
                        record, data = (
                            reg.historical(kind, external_id, command["version"])
                            if "version" in command else reg.current(kind, external_id)
                        )
                        result = reg.public(record) | {"data": data}
                else:
                    if command.get("action") == "propose":
                        _authorized(auth, PortalPermission.CONFIGURATION_WRITE, unit_id=unit_id)
                    elif not (
                        auth.account.role is PortalRole.ACCOUNTANT
                        and auth.account.unit_ids is not None and unit_id in auth.account.unit_ids
                    ):
                        raise HTTPException(403, detail={"code": "ACCOUNTANT_REQUIRED"})
                    idempotency = request.headers.get("Idempotency-Key", "").strip()
                    if not idempotency or len(idempotency) > 256:
                        raise FiscalValidationError("idempotency key required")
                    result = record_change(
                        reg, command, actor="human:" + auth.account.account_id, key=idempotency,
                        human=True, now=now, pack_registry=pack_registry,
                    )
                    uow.commit()
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except HTTPException:
            raise
        except GovernanceModuleDenied as exc:
            raise HTTPException(403, detail={"code": "FISCAL_GOVERNANCE_MODULE_DENIED"}) from exc
        except (PersistenceConflictError, PersistenceStateError) as exc:
            raise HTTPException(409, detail={"code": "FISCAL_GOVERNANCE_CONFLICT"}) from exc
        except (
            FiscalValidationError, TaxRuleAmbiguityError, TaxRuleNotFoundError,
            KeyError, TypeError, ValueError, ArithmeticError, RecursionError,
        ) as exc:
            raise HTTPException(400, detail={"code": "FISCAL_GOVERNANCE_INVALID"}) from exc

    @router.post("/query", operation_id="queryHumanFiscalRegistry")
    async def query(request: Request) -> JSONResponse:
        return await fiscal_registry("query", request)

    @router.post("/change", operation_id="changeHumanFiscalRegistry")
    async def change(request: Request) -> JSONResponse:
        return await fiscal_registry("change", request)

    return router
