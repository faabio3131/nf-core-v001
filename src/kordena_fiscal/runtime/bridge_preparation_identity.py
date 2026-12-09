"""Source and command keys in the existing durable commercial command ledger."""

from __future__ import annotations

import hashlib
import json
import re

from kordena_fiscal.domain import ExecutionScope, FiscalValidationError, HostScope, SourceReference

LEGACY_SALES_CONTRACT = "nfcore.sales-preparation/v1"
LEGACY_SNAPSHOT_SOURCE = "legacy-sales-snapshot"
GOVERNED_SALE_SOURCE_TYPE = "nfcore-governed-sale"
RAW_SALE_SOURCE_TYPE = "nfcore-raw-bridge-sale"


def _digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode(),
    ).hexdigest()


def bridge_sale_preparation_fingerprint(payload: object, bridge_source: object) -> str:
    """Keep the original v1 ledger fingerprint; do not infer a historical receipt."""
    return _digest({"payload": payload, "bridge_source": bridge_source})


def legacy_sales_source_id(host: HostScope, snapshot_id: str) -> str:
    if re.fullmatch(r"[a-f0-9]{64}", snapshot_id) is None:
        raise FiscalValidationError("Explicit legacy snapshot identity required")
    return _digest([LEGACY_SALES_CONTRACT, host.tenant_id, host.unit_id, snapshot_id])


def legacy_bridge_source_key(scope: ExecutionScope, legacy_source_id: str) -> str:
    # Deliberately preserve the old JSON separators, hash and namespace.
    identity = hashlib.sha256(
        json.dumps([*scope.identity_material, legacy_source_id]).encode(),
    ).hexdigest()
    return "bridge-sale-source:" + identity


def legacy_bridge_command_key(idempotency_key: str) -> str:
    return "bridge-sale-command:" + hashlib.sha256(idempotency_key.encode()).hexdigest()


def service_preparation_source_key(
    scope: ExecutionScope, host: HostScope, binding_id: str, source: SourceReference,
) -> str:
    """Immutable source identity, independent of the HTTP lifecycle command."""
    if (
        scope.host_namespace != host.namespace.value or not binding_id
        or not isinstance(source, SourceReference)
    ):
        raise FiscalValidationError("Exact scoped preparation source required")
    if source.source_type in {
        "nfcore-bridge-sale", GOVERNED_SALE_SOURCE_TYPE, RAW_SALE_SOURCE_TYPE,
        "nfcore-governed-service",
    }:
        # These are derived/internal historical references, not a raw snapshot
        # identity. Never silently allocate a second source for a transition.
        raise FiscalValidationError("Legacy transition requires explicit snapshot identity")
    partition = [*scope.identity_material, host.tenant_id, host.unit_id, binding_id]
    return "bridge-service-source:" + _digest([partition, *source.canonical_tuple])


def service_preparation_keys(
    scope: ExecutionScope,
    host: HostScope,
    binding_id: str,
    source: SourceReference,
    idempotency_key: str,
) -> tuple[str, tuple[str, ...]]:
    """Stable source plus legacy fences; no caller-supplied alias override."""
    if (
        not isinstance(idempotency_key, str)
        or not 1 <= len(idempotency_key) <= 256
        or idempotency_key != idempotency_key.strip()
    ):
        raise FiscalValidationError("Exact scoped preparation source and command required")
    source_key = service_preparation_source_key(scope, host, binding_id, source)
    partition = [*scope.identity_material, host.tenant_id, host.unit_id, binding_id]
    command_key = "bridge-service-command:" + _digest([partition, idempotency_key])
    aliases: tuple[str, ...] = ()
    if source.source_type == LEGACY_SNAPSHOT_SOURCE:
        aliases = (legacy_bridge_source_key(scope, legacy_sales_source_id(host, source.source_id)),)
    return source_key, (*aliases, legacy_bridge_command_key(idempotency_key), command_key)
