"""Fiscal Bridge handlers for pack-declared governance extensions."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException

from kordena_fiscal.contract_packs import FM_PRODUCT_CONTRACT_REGISTRY, ProductContractPackRegistry
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.domain.errors import FiscalValidationError
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import FiscalCapability
from kordena_fiscal.tax import TaxRuleAmbiguityError, TaxRuleNotFoundError

from .fiscal_registry_service import public_receipt, record_change, record_query
from .fiscal_runtime import FiscalOperationHandler
from .governed_sale_origin import build_governed_sale_receipt
from .governed_sale_review import reference, review_material, sha256, validate_source
from .sales_governance import (
    CONTRACT,
    GovernanceModuleDenied,
    GovernedRegistry,
    canonical,
    require_registry_module,
)
from .sales_preparation import CONTRACT as PREPARATION_CONTRACT
from .sales_preparation import build_sales_preparation_handler


def build_governed_handlers(
    factory: FiscalUnitOfWorkFactory, key: bytes, *,
    pack_registry: ProductContractPackRegistry = FM_PRODUCT_CONTRACT_REGISTRY,
) -> dict[str, FiscalOperationHandler]:
    """Register explicitly opted-in operations, without issue/reconcile capabilities."""
    def dispatch(
        operation: FiscalCapability, scope: ExecutionScope, envelope: Mapping[str, Any],
        command: str | None,
    ) -> Mapping[str, Any]:
        if scope.environment is not FiscalEnvironment.HOMOLOGATION or not (
            pack_registry.host_allows_extension(scope.host_namespace, operation)
        ):
            raise HTTPException(403, detail={"code": "FISCAL_GOVERNANCE_SCOPE_DENIED"})
        try:
            if set(envelope) != {"request", "actor", "tenant", "unit"}:
                raise FiscalValidationError("canonical authority required")
            request = envelope["request"]
            if not isinstance(request, dict):
                raise FiscalValidationError("invalid request")
            canonical(request)
            if operation is not FiscalCapability.FISCAL_GOVERNANCE_READ and (
                not isinstance(command, str) or not 1 <= len(command) <= 256
            ):
                raise FiscalValidationError("idempotency key required")

            def registry(uow: FiscalUnitOfWork) -> GovernedRegistry:
                require_registry_module(uow, scope)
                return GovernedRegistry(uow, scope, envelope["tenant"], envelope["unit"], key)

            now = datetime.now(UTC)
            if operation is FiscalCapability.FISCAL_GOVERNANCE_READ:
                with factory() as uow:
                    return record_query(registry(uow), request)
            if operation is FiscalCapability.FISCAL_GOVERNANCE_PROPOSE:
                with factory() as uow:
                    assert command is not None
                    receipt = record_change(
                        registry(uow), request, actor=envelope["actor"], key=command,
                        human=False, now=now, pack_registry=pack_registry,
                    )
                    uow.commit()
                    return public_receipt(receipt)
            if set(request) != {"contract_version", "source", "review"} or (
                request["contract_version"] != CONTRACT
            ):
                raise FiscalValidationError("invalid governed preparation request")
            external_id, number, pin = reference(request["review"])
            sha256(external_id)

            def material(uow: FiscalUnitOfWork) -> dict[str, Any]:
                reg = registry(uow)
                instant = datetime.now(UTC)
                source = validate_source(reg, request["source"], external_id)
                facts = reg.approved("review", external_id, number, pin, now=instant, lock=True)
                if facts.get("source") != source:
                    raise PersistenceConflictError("source differs from approved review")
                result = review_material(reg, external_id, facts, now=instant)
                if result["document_kind"] == "nfse":
                    raise HTTPException(409, detail={"code": "SERVICE_CLASSIFICATION_ONLY"})
                return result | {"contract_version": PREPARATION_CONTRACT}

            with factory() as uow:
                payload = material(uow)

            def guard(uow: FiscalUnitOfWork) -> None:
                # Recheck approval, binding, module, catalog, policy and source
                # in the same transaction that commits the prepared document.
                if canonical(material(uow)) != canonical(payload):
                    raise PersistenceConflictError("governed preparation material changed")

            def origin_receipt(
                uow: FiscalUnitOfWork, document_id: str, source_key: str, fingerprint: str,
            ) -> Mapping[str, object]:
                reg = registry(uow)
                pack = pack_registry.require_for_host(scope.host_namespace or "").descriptor
                return build_governed_sale_receipt(
                    reg, pack, document_id, source_key, fingerprint,
                    source=request["source"], review=request["review"],
                )

            result = build_sales_preparation_handler(
                factory, governance_guard=guard, pack_registry=pack_registry,
                origin_receipt_builder=origin_receipt,
            )(scope, payload, command)
            return dict(result) | {"contract_version": CONTRACT, "review": request["review"]}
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

    def query(
        scope: ExecutionScope, payload: Mapping[str, Any], command: str | None,
    ) -> Mapping[str, Any]:
        return dispatch(FiscalCapability.FISCAL_GOVERNANCE_READ, scope, payload, command)

    def propose(
        scope: ExecutionScope, payload: Mapping[str, Any], command: str | None,
    ) -> Mapping[str, Any]:
        return dispatch(FiscalCapability.FISCAL_GOVERNANCE_PROPOSE, scope, payload, command)

    def prepare(
        scope: ExecutionScope, payload: Mapping[str, Any], command: str | None,
    ) -> Mapping[str, Any]:
        return dispatch(FiscalCapability.SALE_GOVERNED_PREPARE, scope, payload, command)

    return {
        "readGovernedFiscalRecord": query,
        "proposeGovernedFiscalRecord": propose,
        "prepareGovernedSalesSource": prepare,
    }
