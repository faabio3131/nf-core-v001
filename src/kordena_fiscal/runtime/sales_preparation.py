"""Versioned source-bound sales preparation; never transmits a fiscal document."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any

from fastapi import HTTPException

from kordena_fiscal.contract_packs import FM_PRODUCT_CONTRACT_REGISTRY, ProductContractPackRegistry
from kordena_fiscal.control_plane.service import ControlPlaneNotFoundError
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import FiscalCapability
from kordena_fiscal.web.native_sale_preparation import (
    SaleOriginReceiptBuilder,
    _scoped_sale_operation,
)

from .fiscal_runtime import FiscalOperationHandler

CONTRACT = "nfcore.sales-preparation/v1"
_FIELDS = {
    "contract_version", "source", "document_kind", "issued_at", "jurisdiction",
    "policy_sha256", "recipient", "items", "payments", "change_amount",
}
_SOURCE = {"tenant_id", "unit_id", "snapshot_id", "fingerprint", "amount_minor", "currency"}
_STATES = {"SP", "MG"}


def _digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _hex(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def _id(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{1,128}", value) is not None


def build_sales_preparation_handler(
    factory: FiscalUnitOfWorkFactory,
    *,
    pack_registry: ProductContractPackRegistry = FM_PRODUCT_CONTRACT_REGISTRY,
    governance_guard: Callable[[FiscalUnitOfWork], None] | None = None,
    origin_receipt_builder: SaleOriginReceiptBuilder | None = None,
) -> FiscalOperationHandler:
    """Opt-in canonical handler. Bridge executor verifies the external scope.

    Scope is the *mapped fiscal* scope, never copied from a consumer body.
    The v1 extension supports one fully settled PIX sale, with NF-e/NFC-e
    selected explicitly and checked against the NFCore reviewed policy.
    """

    capability = (
        FiscalCapability.SALE_PREPARE if governance_guard is None
        else FiscalCapability.SALE_GOVERNED_PREPARE
    )

    def prepare(
        scope: ExecutionScope, payload: Mapping[str, Any], key: str | None,
    ) -> Mapping[str, Any]:
        if not pack_registry.host_allows_extension(scope.host_namespace, capability) or (
            scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            raise HTTPException(403, detail={"code": "SALES_PREPARATION_SCOPE_DENIED"})
        try:
            if set(payload) != _FIELDS or payload["contract_version"] != CONTRACT:
                raise FiscalValidationError("Unknown sales preparation contract")
            source = payload["source"]
            if not isinstance(source, dict) or set(source) != _SOURCE:
                raise FiscalValidationError("Complete source binding required")
            if (
                not _id(source["tenant_id"])
                or not _id(source["unit_id"])
                or not _hex(source["snapshot_id"])
                or not _hex(source["fingerprint"])
                or type(source["amount_minor"]) is not int
                or not 0 < source["amount_minor"] <= 999_999_999_999
                or source["currency"] != "BRL"
                or not _hex(payload["policy_sha256"])
                or payload["document_kind"] not in ("nfe", "nfce")
                or not isinstance(key, str)
                or not 1 <= len(key) <= 256
            ):
                raise FiscalValidationError("Invalid sales source or document selection")
            jurisdiction = payload["jurisdiction"]
            if (
                not isinstance(jurisdiction, dict)
                or set(jurisdiction) != {"state_code", "municipality_ibge_code"}
                or jurisdiction["state_code"] not in _STATES
                or not isinstance(jurisdiction["municipality_ibge_code"], str)
                or not re.fullmatch("[0-9]{7}", jurisdiction["municipality_ibge_code"])
            ):
                raise FiscalValidationError("Explicit supported issuer jurisdiction required")
            # No inference of method from gateway, no partial or manual settlement.
            amount = format(Decimal(source["amount_minor"]) / Decimal(100), ".2f")
            if payload["payments"] != [{"method": "pix", "amount": amount}] or (
                payload["change_amount"] != "0.00"
            ):
                raise FiscalValidationError("Only exact fully settled PIX is supported")
            if not isinstance(payload["issued_at"], str):
                raise FiscalValidationError("Explicit issuance instant required")

            source_id = _digest([
                CONTRACT, source["tenant_id"], source["unit_id"], source["snapshot_id"],
            ])
            # Stable internal correlation prevents an HTTP retry from changing
            # the serialized signed preparation. Security audit retains each
            # actual HTTP correlation independently.
            prepared_scope = replace(scope, correlation_id="sales-preparation-" + source_id)
            native = {
                field: payload[field]
                for field in (
                    "document_kind", "issued_at", "policy_sha256", "recipient",
                    "items", "payments", "change_amount",
                )
            }
            native.update(
                unit_id=scope.unit_id, environment="homologation", source_id=source_id,
            )
            result = _scoped_sale_operation(
                factory=factory, scope=prepared_scope, payload=native,
                idempotency_key=key, bridge_source={
                    **source, **jurisdiction, "contract_version": CONTRACT,
                },
                governance_guard=governance_guard, pack_registry=pack_registry,
                origin_receipt_builder=origin_receipt_builder,
            )
            return {
                "contract_version": CONTRACT,
                "source": dict(source),
                "document_kind": payload["document_kind"],
                "document_id": result["document_id"],
                "status": result["status"],
                "replay": result["replay"],
                "environment": "homologation",
                "transmitted": False,
            }
        except ControlPlaneNotFoundError as exc:
            raise HTTPException(409, detail={"code": "SALES_PREPARATION_NOT_READY"}) from exc
        except (FiscalValidationError, KeyError, TypeError, ValueError, ArithmeticError) as exc:
            raise HTTPException(
                400, detail={"code": "SALES_PREPARATION_INVALID_FACTS"}
            ) from exc

    return prepare
