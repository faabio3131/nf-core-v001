"""Host-neutral fiscal registry command and query service."""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from fastapi import HTTPException

from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.contract_packs import FM_PRODUCT_CONTRACT_REGISTRY, ProductContractPackRegistry
from kordena_fiscal.contract_packs.base import ProductContractPackError
from kordena_fiscal.domain import FiscalDocumentKind, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.security.s2s import FiscalCapability

from .governed_sale_review import review_material
from .governed_service_nfse import parse_service_review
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


def _review_material(
    reg: GovernedRegistry, external_id: str, facts: dict[str, Any], *, now: datetime,
    pack_registry: ProductContractPackRegistry,
) -> object:
    """Validate both review shapes through the one existing human registry."""
    if "service_ref" not in facts:
        # Preserve the legacy sale review's full validator and identity.
        return review_material(reg, external_id, facts, now=now)
    approval = parse_service_review(facts)
    scope = reg.scope
    namespace = scope.host_namespace
    if (
        namespace is None or scope.environment is not FiscalEnvironment.HOMOLOGATION
        or not pack_registry.host_allows_extension(namespace, FiscalCapability.SERVICE_PREPARE)
    ):
        raise FiscalValidationError("Service review requires declared homologation scope")
    try:
        use_case = pack_registry.require_for_host(namespace).descriptor.require_use_case(
            approval.use_case_id,
        )
    except ProductContractPackError as exc:
        raise FiscalValidationError("Service review use case is unavailable") from exc
    if (
        FiscalDocumentKind.NFSE not in use_case.document_kinds
        or FiscalActionCapability.PREPARE not in use_case.fiscal_actions
    ):
        raise FiscalValidationError("Service review requires declared preparation action")
    service = reg.approved(
        "service", approval.service.external_id, approval.service.version,
        approval.service.pin, now=now, lock=True,
    )
    if service["iss_withheld"] is not False:
        raise FiscalValidationError("Service review cannot authorize withholding")
    profile = reg.uow.control_plane.resolve_profile(
        host_namespace=namespace, tenant_id=scope.tenant_id, unit_id=scope.unit_id,
        environment=scope.environment, instant=now,
    )
    if (
        profile is None or profile.scope.identity_partition_key != scope.identity_partition_key
        or profile.profile_id != approval.issuer_profile_id
        or profile.version != approval.issuer_profile_version
    ):
        raise PersistenceConflictError("Service review issuer profile changed or unavailable")
    policy = current_nfse_policy_metadata(os.environ, scope)
    if (
        policy["policy_id"] != approval.policy.policy_id
        or policy["version"] != approval.policy.version
        or policy["policy_sha256"] != approval.policy.digest
    ):
        raise PersistenceConflictError("Service review policy pin changed or unavailable")
    # This establishes identity and compatibility, not treatment applicability
    # or readiness. Every preparation repeats the complete fiscal checks.
    return approval


def record_change(
    reg: GovernedRegistry, request: Mapping[str, Any], *, actor: str,
    key: str, human: bool, now: datetime,
    pack_registry: ProductContractPackRegistry = FM_PRODUCT_CONTRACT_REGISTRY,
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
        review_validator=lambda facts: _review_material(
            reg, external_id, facts, now=now, pack_registry=pack_registry,
        ),
    )
