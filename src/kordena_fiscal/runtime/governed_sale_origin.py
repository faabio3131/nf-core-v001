"""Durable source/review binding for the existing fiscal issuance and recovery path."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    PersistenceConflictError,
    PersistenceStateError,
)

from .governed_sale_review import reference, review_material, sha256, validate_source
from .sales_governance import GovernedRegistry, canonical, require_registry_module
from .sales_preparation import CONTRACT as PREPARATION_CONTRACT
from .sales_preparation import _digest

HOST = "fm.vendedor-ia"


def origin_document_id(
    scope: ExecutionScope, source: Mapping[str, Any], kind: str,
) -> str:
    if kind not in {"nfe", "nfce", "nfse"}:
        raise FiscalValidationError("unknown fiscal document kind")
    source_id = _digest([
        PREPARATION_CONTRACT, source["tenant_id"], source["unit_id"], source["snapshot_id"],
    ])
    identity = hashlib.sha256(
        json.dumps([*scope.identity_material, kind, source_id]).encode()
    ).hexdigest()
    return "native-sale-" + identity[:40]


def _receipt_key(document_id: str) -> str:
    if not re.fullmatch(r"native-sale-[a-f0-9]{40}", document_id):
        raise FiscalValidationError("governed prepared document required")
    return "sales-governed-origin:" + document_id


def _pin(scope: ExecutionScope, secret: bytes, data: Mapping[str, Any]) -> str:
    return hmac.new(
        secret, canonical([list(scope.identity_material), dict(data)]), hashlib.sha256,
    ).hexdigest()


def persist_origin(
    reg: GovernedRegistry, source: Mapping[str, Any], review: Mapping[str, Any], kind: str,
) -> str:
    """Reserve the origin in the same UoW that commits the canonical preparation.

    No personal fiscal facts or alternate document data are stored here. The
    receipt points to the already governed and encrypted revision authority.
    """
    document_id = origin_document_id(reg.scope, source, kind)
    data = {
        "document_id": document_id, "document_kind": kind, "source": dict(source),
        "review": dict(review), "binding_id": reg.binding,
    }
    pin = _pin(reg.scope, reg.key, data)
    receipt = data | {"pin": pin}
    key = _receipt_key(document_id)
    previous = reg.store.reserve_configuration_command(reg.scope, key, pin)
    if previous is not None and previous != receipt:
        raise PersistenceConflictError("governed origin changed")
    reg.store.complete_configuration_command(reg.scope, key, receipt)
    return document_id


def verify_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    authority: Mapping[str, Any], secret: bytes, *, dispatch: bool,
) -> None:
    """Require exact authenticated host/binding and a durable, authentic origin.

    At dispatch, lock and revalidate the current review, catalog and fiscal
    policy. Recovery instead inspects the immutable origin: revoking approval
    cannot erase an already submitted fiscal operation or authorize a resend.
    """
    if scope.host_namespace != HOST or scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise FiscalValidationError("governed lifecycle requires exact homologation scope")
    require_registry_module(uow, scope)
    reg = GovernedRegistry(uow, scope, authority["tenant"], authority["unit"], secret)
    stored = reg.store.configuration_receipt(scope, _receipt_key(document_id))
    if stored is None:
        raise PersistenceStateError("governed preparation origin missing")
    data = {k: v for k, v in stored.items() if k != "pin"}
    if (
        set(data) != {"document_id", "document_kind", "source", "review", "binding_id"}
        or not isinstance(stored.get("pin"), str)
        or not hmac.compare_digest(str(stored["pin"]), _pin(scope, secret, data))
        or data["document_id"] != document_id
        or data["binding_id"] != reg.binding
    ):
        raise PersistenceStateError("governed preparation origin invalid")
    external_id, number, pin = reference(data["review"])
    source = validate_source(reg, data["source"], sha256(external_id))
    kind = data["document_kind"]
    if not isinstance(kind, str) or origin_document_id(scope, source, kind) != document_id:
        raise PersistenceStateError("governed origin identity mismatch")
    uow.lifecycle.assert_scope(document_id, scope)
    if dispatch:
        now = datetime.now(UTC)
        approved = reg.approved("review", external_id, number, pin, now=now, lock=True)
        material = review_material(reg, external_id, approved, now=now)
        if material["source"] != source or material["document_kind"] != kind:
            raise PersistenceConflictError("governed dispatch approval changed")
