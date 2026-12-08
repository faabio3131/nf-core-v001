"""Identity evidence for the explicitly configured raw sales contract.

A new raw source is committed inside the fingerprinted preparation input.
An exact historical preparation replay may attest only the original source
identity for read-only recovery. It never supplies a historical human approval.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.contract_packs import ProductContractPackDescriptor
from kordena_fiscal.domain import (
    ExecutionScope,
    FiscalDocumentKind,
    FiscalValidationError,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import FiscalCapability

from .bridge_preparation_identity import (
    RAW_SALE_SOURCE_TYPE,
    legacy_bridge_source_key,
    legacy_sales_source_id,
)
from .governed_sale_origin import _prepared_sale
from .governed_sale_review import sha256
from .sales_governance import canonical, exact_binding

LEGACY_IDENTITY_MEDIA_TYPE = "application/vnd.nfcore.legacy-sale-source-identity.v1+json"
SOURCE_FIELDS = (
    "tenant_id", "unit_id", "snapshot_id", "fingerprint", "amount_minor", "currency",
)


def raw_origin_commitment(material: Mapping[str, object]) -> str:
    return hashlib.sha256(canonical(["nfcore.raw-sale-origin/v1", dict(material)])).hexdigest()


def build_raw_sale_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, kind: FiscalDocumentKind,
    source: Mapping[str, Any], policy_sha256: str, source_id: str, fingerprint: str,
    pack: ProductContractPackDescriptor,
) -> dict[str, object]:
    if (
        scope.host_namespace is None or pack.host_namespace != scope.host_namespace
        or FiscalCapability.SALE_PREPARE.value not in pack.bridge_extensions
    ):
        raise FiscalValidationError("Explicit raw sale preparation authority required")
    host = HostScope(HostNamespace(scope.host_namespace), source["tenant_id"], source["unit_id"])
    if legacy_sales_source_id(host, sha256(source["snapshot_id"])) != source_id:
        raise PersistenceStateError("Original raw sale source differs")
    sha256(source["fingerprint"])
    if (
        type(source["amount_minor"]) is not int or source["amount_minor"] <= 0
        or source["currency"] != "BRL"
    ):
        raise FiscalValidationError("Original raw source facts invalid")
    cases = [
        case for case in pack.use_cases
        if FiscalOperationKind.SALE in case.operation_kinds and kind in case.document_kinds
    ]
    if len(cases) != 1:
        raise FiscalValidationError("Explicit raw sale use case required")
    return {
        "scope": list(scope.identity_material),
        "source": {field: source[field] for field in SOURCE_FIELDS},
        "source_id": source_id,
        "source_fingerprint": sha256(fingerprint),
        "binding_id": exact_binding(uow, scope, host.tenant_id, host.unit_id),
        "policy_sha256": sha256(policy_sha256),
        "document_kind": kind.value,
        "pack_id": pack.pack_id,
        "pack_version": pack.version,
        "use_case_id": cases[0].use_case_id,
    }


def _validate_material(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    source_key: str, fingerprint: str, material: Mapping[str, Any],
    pack: ProductContractPackDescriptor,
) -> tuple[str, str]:
    prepared, document, kind, source_id = _prepared_sale(uow, scope, document_id)
    try:
        expected = build_raw_sale_origin(
            uow, scope, kind, material["source"], material["policy_sha256"],
            source_id, fingerprint, pack,
        )
        expected_id = "native-sale-" + hashlib.sha256(
            json.dumps([*scope.identity_material, kind.value, source_id]).encode(),
        ).hexdigest()[:40]
        if (
            expected != material or expected_id != document_id
            or legacy_bridge_source_key(scope, source_id) != source_key
        ):
            raise ValueError("original source identity differs")
        source = document["source"]
        marker = source["source_type"]
        if marker == RAW_SALE_SOURCE_TYPE:
            if source["source_id"] != source_id + ":" + raw_origin_commitment(material):
                raise ValueError("raw origin commitment differs")
        elif marker != "nfcore-bridge-sale":
            raise ValueError("not a raw or historical Bridge sale")
        return marker, prepared.request_fingerprint
    except (FiscalValidationError, KeyError, TypeError, ValueError) as exc:
        raise PersistenceStateError("Raw sale origin inconsistent") from exc


def _legacy_evidence(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
) -> tuple[FiscalArchiveEntry, ...]:
    return tuple(
        entry for entry in uow.archive.list_for_document(scope, document_id)
        if entry.kind is FiscalArchiveKind.OTHER and entry.media_type == LEGACY_IDENTITY_MEDIA_TYPE
    )


def complete_raw_sale_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    source_key: str, fingerprint: str, material: Mapping[str, Any],
    pack: ProductContractPackDescriptor, *, original: Mapping[str, object] | None,
) -> dict[str, object]:
    marker, request_fingerprint = _validate_material(
        uow, scope, document_id, source_key, fingerprint, material, pack,
    )
    if marker == RAW_SALE_SOURCE_TYPE:
        return {"document_id": document_id, "raw_origin": dict(material)}
    # Only an exact replay of the original reservation can attest old source
    # identity. The original source receipt remains byte-for-byte unchanged.
    if original != {"document_id": document_id}:
        raise PersistenceConflictError("Historical sale receipt is not an identity-only replay")
    evidence = canonical({
        "document_id": document_id, "request_fingerprint": request_fingerprint,
        "source_key": source_key, "origin": dict(material),
    })
    existing = _legacy_evidence(uow, scope, document_id)
    if existing:
        if len(existing) != 1 or existing[0].content != evidence:
            raise PersistenceConflictError("Historical identity evidence differs")
    else:
        uow.archive.append(FiscalArchiveEntry.build(
            scope=scope, document_reference=document_id, kind=FiscalArchiveKind.OTHER,
            content=evidence, media_type=LEGACY_IDENTITY_MEDIA_TYPE,
            archived_at=datetime.now(UTC),
            retention=RetentionPolicyMetadata("nfcore-fiscal-archive", 1),
        ))
    return {"document_id": document_id}


def require_raw_sale_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    host: HostScope, pack: ProductContractPackDescriptor, *, legacy: bool,
) -> dict[str, Any]:
    _, _, _, source_id = _prepared_sale(uow, scope, document_id)
    source_key = legacy_bridge_source_key(scope, source_id)
    record = uow.commercial.configuration_command_record(scope, source_key)
    if record is None:
        raise PersistenceStateError("Original raw sale source unavailable")
    fingerprint, receipt = record
    if receipt is None:
        raise PersistenceStateError("Original raw sale receipt unavailable")
    if legacy:
        evidence = _legacy_evidence(uow, scope, document_id)
        if receipt != {"document_id": document_id} or len(evidence) != 1:
            raise PersistenceStateError("Historical source identity not attested")
        try:
            envelope = json.loads(evidence[0].content)
            material = envelope["origin"]
        except (KeyError, TypeError, ValueError) as exc:
            raise PersistenceStateError("Historical source identity invalid") from exc
    else:
        material = receipt.get("raw_origin")
    if not isinstance(material, dict):
        raise PersistenceStateError("Raw source identity unavailable")
    marker, request_fingerprint = _validate_material(
        uow, scope, document_id, source_key, fingerprint, material, pack,
    )
    if (
        material["source"]["tenant_id"] != host.tenant_id
        or material["source"]["unit_id"] != host.unit_id
        or host.namespace.value != scope.host_namespace
    ):
        raise PersistenceConflictError("Original raw sale host differs")
    if legacy:
        if marker != "nfcore-bridge-sale" or envelope != {
            "document_id": document_id, "request_fingerprint": request_fingerprint,
            "source_key": source_key, "origin": material,
        }:
            raise PersistenceStateError("Historical source identity evidence differs")
    elif marker != RAW_SALE_SOURCE_TYPE or dict(receipt) != {
        "document_id": document_id, "raw_origin": material,
    }:
        raise PersistenceStateError("Raw source receipt differs")
    return material
