"""Host-neutral fiscal registry command and query service."""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from fastapi import HTTPException

from kordena_fiscal.domain import FiscalDocumentKind, FiscalValidationError

from .governed_sale_review import review_material
from .native_nfse_policy import current_nfse_policy_metadata
from .native_sale_policy import load_sale_policy
from .sales_governance import CONTRACT, GovernedRegistry, identifier


def record_query(reg: GovernedRegistry, request: Mapping[str, Any]) -> dict[str, Any]:
    if set(request) not in (
        {"contract_version", "kind", "external_id"},
        {"contract_version", "kind", "external_id", "version"},
    ) or request["contract_version"] != CONTRACT:
        raise FiscalValidationError("invalid governed query")
    kind, external_id = identifier(request["kind"]), identifier(request["external_id"])
    if kind == "policy":
        if "version" in request:
            raise FiscalValidationError("policy query returns only current pin")
        model = FiscalDocumentKind(external_id)
        if model is FiscalDocumentKind.NFSE:
            return {"contract_version": CONTRACT, "kind": "policy"} | (
                current_nfse_policy_metadata(os.environ, reg.scope)
            )
        policy, pin, _raw = load_sale_policy(os.environ, reg.scope, model)
        return {
            "contract_version": CONTRACT, "kind": "policy", "document_kind": model.value,
            "policy_id": policy["policy_id"], "version": policy["version"],
            "policy_sha256": pin, "issuer_profile_id": policy["issuer_profile_id"],
            "issuer_profile_version": policy["issuer_profile_version"],
            "products": policy["products"],
        }
    record, _data = (
        reg.historical(kind, external_id, request["version"])
        if "version" in request else reg.current(kind, external_id)
    )
    return public_receipt(reg.public(record))


def public_receipt(record: dict[str, Any]) -> dict[str, Any]:
    """No human evidence, actor or fiscal personal information leaves the registry."""
    return {k: v for k, v in record.items() if k not in {"actor", "evidence"}}


def record_change(
    reg: GovernedRegistry, request: Mapping[str, Any], *, actor: str,
    key: str, human: bool, now: datetime,
) -> dict[str, Any]:
    if set(request) != {
        "contract_version", "kind", "external_id", "expected_version", "action",
        "data", "evidence", "expires_at",
    } or request["contract_version"] != CONTRACT:
        raise FiscalValidationError("invalid governed command")
    kind = identifier(request["kind"])
    external_id = identifier(request["external_id"])
    action = request["action"]
    data = request["data"]
    if data is not None and not isinstance(data, dict):
        raise FiscalValidationError("invalid governed data")
    if not human and (action != "propose" or request["evidence"] is not None):
        raise HTTPException(403, detail={"code": "FISCAL_HUMAN_REVIEW_REQUIRED"})
    return reg.change(
        kind=kind, external_id=external_id, expected=request["expected_version"],
        action=action, data=data, actor=actor, evidence=request["evidence"],
        expires_at=datetime.fromisoformat(request["expires_at"]), now=now,
        command=key, human=human,
        review_validator=lambda facts: review_material(reg, external_id, facts, now=now),
    )
