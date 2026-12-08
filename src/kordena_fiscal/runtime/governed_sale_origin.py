"""Authenticated provenance in the existing source receipt; never authorizes I/O."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Mapping
from typing import Any

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import FiscalArchiveKind
from kordena_fiscal.contract_packs import ProductContractPackDescriptor
from kordena_fiscal.domain import (
    ExecutionScope,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalValidationError,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.gateway import AuthorizationRequest
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, PersistenceStateError

from .bridge_preparation_identity import legacy_bridge_source_key, legacy_sales_source_id
from .governed_sale_review import reference, sha256, validate_source
from .sales_governance import GovernedRegistry, canonical

ORIGIN_CONTRACT = "nfcore.governed-sale-origin/v1"
INPUT_MEDIA_TYPE = "application/vnd.nfcore.preparation-input.v1+json"


def _prepared_sale(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
) -> tuple[AuthorizationRequest, dict[str, Any], FiscalDocumentKind, str]:
    """Use the existing archived input and durable attempt, not the ID prefix."""
    prepared = FiscalApplicationService._load_prepared_from_uow(uow, scope, document_id)
    if not isinstance(prepared, AuthorizationRequest):
        raise PersistenceStateError("Governed sale requires a prepared XML document")
    inputs = [
        entry for entry in uow.archive.list_for_document(scope, document_id)
        if entry.kind is FiscalArchiveKind.OTHER and entry.media_type == INPUT_MEDIA_TYPE
    ]
    if len(inputs) != 1:
        raise PersistenceStateError("One original sale preparation input required")
    try:
        content = inputs[0].content
        if hashlib.sha256(content).hexdigest() != prepared.request_fingerprint:
            raise ValueError("input fingerprint mismatch")
        document = json.loads(content)["document"]
        if not isinstance(document, dict) or document["document_id"] != document_id:
            raise ValueError("document mismatch")
        saved_scope = document["scope"]
        if (
            saved_scope["tenant_id"] != scope.tenant_id
            or saved_scope["unit_id"] != scope.unit_id
            or saved_scope["environment"] != scope.environment.value
            or saved_scope.get("host_namespace") != scope.host_namespace
        ):
            raise ValueError("scope mismatch")
        source = document["source"]
        if source["source_type"] != "nfcore-bridge-sale":
            raise ValueError("not a Bridge sale")
        source_id = sha256(source["source_id"])
        kind = FiscalDocumentKind(document["document_kind"])
        model = {FiscalDocumentKind.NFE: "55", FiscalDocumentKind.NFCE: "65"}
        if kind not in model or prepared.access_key.value[20:22] != model[kind]:
            raise ValueError("document model mismatch")
    except (KeyError, TypeError, ValueError, FiscalValidationError) as exc:
        raise PersistenceStateError("Original sale preparation input invalid") from exc
    return prepared, document, kind, source_id


def _pin(registry: GovernedRegistry, origin: Mapping[str, object]) -> str:
    return hmac.new(
        registry.key, canonical([ORIGIN_CONTRACT, list(registry.scope.identity_material), origin]),
        hashlib.sha256,
    ).hexdigest()


def build_governed_sale_receipt(
    registry: GovernedRegistry, pack: ProductContractPackDescriptor, document_id: str,
    source_key: str, fingerprint: str, *, source: Any, review: Any,
) -> dict[str, object]:
    """Called only by the trusted preparation UoW; no independent reservation."""
    scope = registry.scope
    if (
        scope.environment is not FiscalEnvironment.HOMOLOGATION
        or scope.host_namespace is None
        or pack.host_namespace != scope.host_namespace
        or "fiscal.sale.governed.prepare" not in pack.bridge_extensions
    ):
        raise FiscalValidationError("Declared governed sale preparation required")
    external_id, number, pin = reference(review)
    source_data = validate_source(registry, source, sha256(external_id))
    _, reviewed = registry.pinned_approved_revision("review", external_id, number, pin)
    prepared, document, kind, source_id = _prepared_sale(registry.uow, scope, document_id)
    host = HostScope(HostNamespace(scope.host_namespace), registry.tenant, registry.unit)
    expected_source = legacy_sales_source_id(host, external_id)
    expected_key = legacy_bridge_source_key(scope, expected_source)
    expected_id = "native-sale-" + hashlib.sha256(
        json.dumps([*scope.identity_material, kind.value, expected_source]).encode(),
    ).hexdigest()[:40]
    cases = [
        case for case in pack.use_cases
        if FiscalOperationKind.SALE in case.operation_kinds and kind in case.document_kinds
    ]
    if (
        reviewed.get("source") != source_data or reviewed.get("document_kind") != kind.value
        or source_id != expected_source or source_key != expected_key
        or document_id != expected_id or len(cases) != 1
    ):
        raise PersistenceStateError("Governed sale original identity inconsistent")
    issuer = document["issuer"]
    origin: dict[str, object] = {
        "contract_version": ORIGIN_CONTRACT,
        "document_id": document_id,
        "document_kind": kind.value,
        "source_key": source_key,
        "source_fingerprint": sha256(fingerprint),
        "binding_id": registry.binding,
        "source": source_data,
        "review": {"external_id": external_id, "version": number, "pin": pin},
        "policy_sha256": sha256(reviewed.get("policy_sha256")),
        "issuer_profile_id": issuer["profile_id"],
        "issuer_profile_version": issuer["version"],
        "pack_id": pack.pack_id,
        "pack_version": pack.version,
        "use_case_id": cases[0].use_case_id,
        "request_fingerprint": prepared.request_fingerprint,
        "signed_xml_sha256": hashlib.sha256(prepared.signed_xml).hexdigest(),
    }
    return {
        "document_id": document_id,
        "governed_origin": origin,
        "origin_pin": _pin(registry, origin),
    }


def require_governed_sale_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    tenant: str, unit: str, registry_key: bytes, pack: ProductContractPackDescriptor,
) -> Mapping[str, object]:
    """Read historical proof without consulting current approval or mutating the ledger.

    A missing historical receipt is not evidence of an ungoverned sale. A
    subsequent lifecycle gate must distinguish this state explicitly.
    """
    _, _, _, source_id = _prepared_sale(uow, scope, document_id)
    source_key = legacy_bridge_source_key(scope, source_id)
    record = uow.commercial.configuration_command_record(scope, source_key)
    if record is None:
        raise PersistenceStateError("Governed sale source unavailable")
    fingerprint, receipt = record
    if receipt is None:
        raise PersistenceStateError("Governed sale source unavailable")
    origin = receipt.get("governed_origin")
    saved_pin = receipt.get("origin_pin")
    if not isinstance(origin, dict) or not isinstance(saved_pin, str):
        raise PersistenceStateError("Historical governed sale provenance unavailable")
    try:
        registry = GovernedRegistry(uow, scope, tenant, unit, registry_key)
        if not hmac.compare_digest(saved_pin, _pin(registry, origin)):
            raise PersistenceStateError("Governed sale provenance authentication failed")
        expected = build_governed_sale_receipt(
            registry, pack, document_id, source_key, fingerprint,
            source=origin.get("source"), review=origin.get("review"),
        )
    except (FiscalValidationError, KeyError, TypeError, ValueError) as exc:
        raise PersistenceStateError("Governed sale provenance inconsistent") from exc
    if dict(receipt) != expected:
        raise PersistenceStateError("Governed sale provenance inconsistent")
    return dict(origin)
