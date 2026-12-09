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
from kordena_fiscal.lifecycle import FiscalDocumentState
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import FiscalCapability

from .bridge_preparation_identity import (
    RAW_SALE_SOURCE_TYPE,
    bridge_sale_preparation_fingerprint,
    legacy_bridge_source_key,
    legacy_sales_source_id,
)
from .governed_sale_origin import _prepared_sale
from .governed_sale_review import sha256
from .sales_governance import canonical, exact_binding

LEGACY_IDENTITY_MEDIA_TYPE = "application/vnd.nfcore.legacy-sale-source-identity.v1+json"
LEGACY_IDENTITY_V2_MEDIA_TYPE = "application/vnd.nfcore.legacy-sale-source-identity.v2+json"
_HISTORICAL_CONTEXT_FIELDS = frozenset({"binding_id", "pack_id", "pack_version", "use_case_id"})
SOURCE_FIELDS = (
    "tenant_id", "unit_id", "snapshot_id", "fingerprint", "amount_minor", "currency",
)


def raw_origin_commitment(material: Mapping[str, object]) -> str:
    return hashlib.sha256(canonical(["nfcore.raw-sale-origin/v1", dict(material)])).hexdigest()


def _source_material(
    scope: ExecutionScope, kind: FiscalDocumentKind, source: Mapping[str, Any],
    policy_sha256: str, source_id: str, fingerprint: str,
) -> dict[str, Any]:
    """Immutable facts only; historic context labels are not current authority."""
    if scope.host_namespace is None:
        raise FiscalValidationError("Bound raw sale scope required")
    host = HostScope(HostNamespace(scope.host_namespace), source["tenant_id"], source["unit_id"])
    if legacy_sales_source_id(host, sha256(source["snapshot_id"])) != source_id:
        raise PersistenceStateError("Original raw sale source differs")
    sha256(source["fingerprint"])
    if (
        type(source["amount_minor"]) is not int or source["amount_minor"] <= 0
        or source["currency"] != "BRL"
    ):
        raise FiscalValidationError("Original raw source facts invalid")
    return {
        "scope": list(scope.identity_material),
        "source": {field: source[field] for field in SOURCE_FIELDS},
        "source_id": source_id,
        "source_fingerprint": sha256(fingerprint),
        "policy_sha256": sha256(policy_sha256),
        "document_kind": kind.value,
    }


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
    material = _source_material(scope, kind, source, policy_sha256, source_id, fingerprint)
    cases = [
        case for case in pack.use_cases
        if FiscalOperationKind.SALE in case.operation_kinds and kind in case.document_kinds
    ]
    if len(cases) != 1:
        raise FiscalValidationError("Explicit raw sale use case required")
    return {
        **material,
        "binding_id": exact_binding(uow, scope, source["tenant_id"], source["unit_id"]),
        "pack_id": pack.pack_id,
        "pack_version": pack.version,
        "use_case_id": cases[0].use_case_id,
    }


def _validate_material(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    source_key: str, fingerprint: str, material: Mapping[str, Any],
    pack: ProductContractPackDescriptor, *, historical: bool = False,
) -> tuple[str, str]:
    prepared, document, kind, source_id = _prepared_sale(uow, scope, document_id)
    try:
        source = document["source"]
        marker = source["source_type"]
        if historical:
            expected = _source_material(
                scope, kind, material["source"], material["policy_sha256"], source_id, fingerprint,
            )
            fields = set(material) - set(expected)
            if fields == _HISTORICAL_CONTEXT_FIELDS:
                if any(
                    not isinstance(material[key], str) or not material[key].strip()
                    for key in fields
                ):
                    raise ValueError("invalid historical context")
            elif fields or marker != "nfcore-bridge-sale":
                raise ValueError("invalid historical origin shape")
            if {key: material[key] for key in expected} != expected:
                raise ValueError("historical source facts differ")
        else:
            expected = build_raw_sale_origin(
                uow, scope, kind, material["source"], material["policy_sha256"],
                source_id, fingerprint, pack,
            )
            if expected != material:
                raise ValueError("original preparation authority differs")
        expected_id = "native-sale-" + hashlib.sha256(
            json.dumps([*scope.identity_material, kind.value, source_id]).encode(),
        ).hexdigest()[:40]
        if expected_id != document_id or legacy_bridge_source_key(scope, source_id) != source_key:
            raise ValueError("original source identity differs")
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
        if entry.kind is FiscalArchiveKind.OTHER and entry.media_type in {
            LEGACY_IDENTITY_MEDIA_TYPE, LEGACY_IDENTITY_V2_MEDIA_TYPE,
        }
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
    uow.lock_configuration_command(scope, source_key)
    existing = _legacy_evidence(uow, scope, document_id)
    if existing:
        host = HostScope(
            HostNamespace(pack.host_namespace), material["source"]["tenant_id"],
            material["source"]["unit_id"],
        )
        saved = require_raw_sale_origin(uow, scope, document_id, host, pack, legacy=True)
        if any(
            saved[key] != value for key, value in material.items()
            if key not in _HISTORICAL_CONTEXT_FIELDS
        ):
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
    historical: bool = False,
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
        historical=legacy or historical,
    )
    if (
        material["source"]["tenant_id"] != host.tenant_id
        or material["source"]["unit_id"] != host.unit_id
        or host.namespace.value != scope.host_namespace
    ):
        raise PersistenceConflictError("Original raw sale host differs")
    if legacy:
        context_fields = set(material) & _HISTORICAL_CONTEXT_FIELDS
        if (
            evidence[0].media_type == LEGACY_IDENTITY_MEDIA_TYPE
            and context_fields != _HISTORICAL_CONTEXT_FIELDS
        ) or (
            evidence[0].media_type == LEGACY_IDENTITY_V2_MEDIA_TYPE and context_fields
        ):
            raise PersistenceStateError("Historical identity evidence version differs")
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


def attest_legacy_sale_recovery(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    host: HostScope, pack: ProductContractPackDescriptor, payload: Mapping[str, Any],
) -> None:
    """Verify an exact original preparation under RECONCILE; never reserve or issue."""
    from .sales_preparation import sales_preparation_facts

    prepared, document, kind, source_id = _prepared_sale(uow, scope, document_id)
    if document["source"]["source_type"] != "nfcore-bridge-sale":
        raise PersistenceConflictError("Historical identity requires a legacy sale")
    try:
        native, bridge_source = sales_preparation_facts(scope, payload)
    except (TypeError, KeyError, ValueError, ArithmeticError) as exc:
        raise FiscalValidationError("Invalid historical preparation facts") from exc
    if (
        native["source_id"] != source_id or native["document_kind"] != kind.value
        or bridge_source["tenant_id"] != host.tenant_id
        or bridge_source["unit_id"] != host.unit_id
        or bridge_source["state_code"] != document["issuer"]["address"]["state_code"]
        or bridge_source["municipality_ibge_code"]
        != document["issuer"]["address"]["municipality_ibge_code"]
    ):
        raise PersistenceConflictError("Historical preparation source differs")
    fingerprint = bridge_sale_preparation_fingerprint(native, bridge_source)
    source_key = legacy_bridge_source_key(scope, source_id)
    uow.lock_configuration_command(scope, source_key)
    record = uow.commercial.configuration_command_record(scope, source_key)
    if record != (fingerprint, {"document_id": document_id}):
        raise PersistenceConflictError("Original historical preparation receipt differs")
    material = _source_material(
        scope, kind, bridge_source, native["policy_sha256"], source_id, fingerprint,
    )
    _validate_material(
        uow, scope, document_id, source_key, fingerprint, material, pack, historical=True,
    )
    if _legacy_evidence(uow, scope, document_id):
        saved = require_raw_sale_origin(uow, scope, document_id, host, pack, legacy=True)
        if any(saved[key] != value for key, value in material.items()):
            raise PersistenceConflictError("Historical identity evidence differs")
        return
    state = uow.lifecycle.get(document_id)
    if state is None or state.state is not FiscalDocumentState.TRANSMITTING:
        raise PersistenceConflictError("Historical identity requires an uncertain transmission")
    uow.archive.append(FiscalArchiveEntry.build(
        scope=scope, document_reference=document_id, kind=FiscalArchiveKind.OTHER,
        content=canonical({
            "document_id": document_id, "request_fingerprint": prepared.request_fingerprint,
            "source_key": source_key, "origin": material,
        }),
        media_type=LEGACY_IDENTITY_V2_MEDIA_TYPE, archived_at=datetime.now(UTC),
        retention=RetentionPolicyMetadata("nfcore-fiscal-archive", 1),
    ))
