"""ERP-06 durable ingress foundation, using the existing fiscal inbox/outbox UoW.

The only admitted input is a scoped, authenticated sandbox envelope. This module
does not emit documents, call a provider, or declare a real transport capability.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Protocol

from kordena_fiscal.contingency.outbox import FiscalOutboxService
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import FiscalInboxService, build_inbox_entry_id
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpContractError,
    ValidatedErpEnvelope,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ResolvedErpConnector,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    WebhookSecurity,
    WebhookSignature,
)

SEMANTIC_PRODUCER = "erp-facts-semantic-v1"
DELIVERY_PRODUCER = "erp-facts-delivery-v1"
PROCESS_OPERATION = "erp_review_facts_v1"


class ErpIngressError(ErpContractError):
    """Ingress is not authorized, is out of bounds or changed during validation."""


class ErpIngressSecurityAuthority(Protocol):
    """Trusted composition resolves scoped verification keys, never an HTTP caller.

    Implementations must bind the secret resolver and its accepted key IDs to
    the exact installation, manifest, operation, revision and four-axis scope.
    A provider without a documented signature protocol is not enabled here.
    """

    def verification_security(
        self, resolved: ResolvedErpConnector,
    ) -> WebhookSecurity | None: ...


@dataclass(frozen=True, slots=True)
class ErpIngressReceipt:
    """Durable admission, not fiscal approval or successful processing."""

    semantic_entry_id: str
    delivery_entry_id: str
    outbox_entry_id: str
    semantic_replay: bool
    delivery_replay: bool
    facts_sha256: str


def _stable_scope(scope: ExecutionScope, key: str) -> ExecutionScope:
    # The inbox compares correlation as immutable content. Stable scoped
    # correlation is used for dedupe; delivery retains the original correlation.
    return replace(scope, correlation_id=key)


def _instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _partition(resolved: ResolvedErpConnector) -> str:
    return hashlib.sha256(canonical_erp_json(
        list(resolved.selection.binding.identity_material),
    )).hexdigest()


def _semantic_payload(validated: ValidatedErpEnvelope) -> bytes:
    wire = validated.payload()
    source = wire["source"]
    # Provider version and delivery metadata are not semantic identity.
    # Never overwrite facts with later delivery data. A different version of a
    # record has a different semantic key; source ordering is a separate gate.
    return canonical_erp_json({
        "contract_version": wire["contract_version"],
        "scope": wire["scope"],
        "source_identity": {
            key: value for key, value in source.items()
            if key not in {
                "product_version", "observed_at", "occurred_at", "source_sha256",
            }
        },
        "occurred_at": _instant(source["occurred_at"]).isoformat(),
        "competence": wire["competence"],
        "record": wire["record"],
        "facts_sha256": validated.facts_sha256,
    })


def _delivery_payload(
    validated: ValidatedErpEnvelope, raw: bytes,
) -> bytes:
    # Store immutable evidence including exact transport digest; an identical
    # delivery ID with changed transport bytes conflicts rather than overwrites.
    return canonical_erp_json({
        "semantic_key": validated.semantic_key,
        "wire_sha256": hashlib.sha256(raw).hexdigest(),
        "envelope": validated.payload(),
    })


class ErpDurableIngress:
    """Authenticated internal ingress with atomic two-level dedupe.

    Transport attempts (delivery_key) and business records (semantic_key) use
    different deterministic entries in the same existing inbox. Both entries
    and one semantic review outbox entry commit together. Distinct delivery
    channels cannot create a second logical review of the same facts.

    No production router or worker is registered by this module.
    """

    def __init__(
        self,
        runtime: ErpConnectorRuntime,
        uow_factory: FiscalUnitOfWorkFactory,
        security_authority: ErpIngressSecurityAuthority,
        *,
        limiter: FixedWindowRateLimiter,
    ) -> None:
        self._runtime = runtime
        self._uow_factory = uow_factory
        self._security_authority = security_authority
        self._limiter = limiter

    def _resolve(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
    ) -> ResolvedErpConnector:
        if (
            not isinstance(scope, ExecutionScope)
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            raise ErpIngressError("ERP ingress requires internal homologation scope")
        resolved = self._runtime.resolve(scope, installation_id, operation_id)
        if resolved.descriptor.engine != "canonical_facts_sandbox":
            raise ErpIngressError("ERP ingress requires a declared sandbox connector")
        return resolved

    def receive(
        self,
        scope: ExecutionScope,
        installation_id: str,
        operation_id: str,
        raw: bytes,
        signature: WebhookSignature,
        *,
        now: datetime,
    ) -> ErpIngressReceipt:
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ENVELOPE_BYTES:
            raise ErpIngressError("ERP ingress size or encoding is invalid")
        if (
            not isinstance(now, datetime) or now.tzinfo is None
            or now.utcoffset() is None
        ):
            raise ErpIngressError("ERP ingress clock must be timezone aware")
        resolved = self._resolve(scope, installation_id, operation_id)
        security = self._security_authority.verification_security(resolved)
        if security is None:
            raise ErpIngressError("ERP ingress signature authority unavailable")
        security.assert_dispatch_scope(scope)
        security.verify(raw, signature, now=now)
        if not self._limiter.allow(_partition(resolved), now):
            raise ErpIngressError("ERP installation ingress rate exceeded")
        validated = self._runtime.validate_facts(scope, installation_id, operation_id, raw)
        if self._resolve(scope, installation_id, operation_id) != resolved:
            raise ErpIngressError("ERP installation changed during ingress")
        wire = validated.payload()
        occurred_at = _instant(wire["source"]["occurred_at"])
        semantic_scope = _stable_scope(scope, validated.semantic_key)
        delivery_scope = _stable_scope(scope, validated.delivery_key)
        with self._uow_factory() as uow:
            inbox = FiscalInboxService(uow.inbox)
            delivery = inbox.receive(
                scope=delivery_scope, producer=DELIVERY_PRODUCER,
                event_id=validated.delivery_key, event_type="erp.delivery.v1",
                payload=_delivery_payload(validated, raw), occurred_at=occurred_at,
                received_at=now, idempotency_key=validated.delivery_key,
            )
            semantic = inbox.receive(
                scope=semantic_scope, producer=SEMANTIC_PRODUCER,
                event_id=validated.semantic_key, event_type="erp.facts.v1",
                payload=_semantic_payload(validated), occurred_at=occurred_at,
                received_at=now, idempotency_key=validated.semantic_key,
            )
            # Always use the persisted entry timestamp, not retry receive time.
            outbox = FiscalOutboxService(uow.outbox).enqueue(
                scope=semantic.entry.scope, operation=PROCESS_OPERATION,
                deduplication_key=semantic.entry.entry_id,
                payload=semantic.entry.entry_id.encode("ascii"),
                created_at=semantic.entry.received_at,
            )
            if self._resolve(scope, installation_id, operation_id) != resolved:
                raise ErpIngressError("ERP installation changed before ingress commit")
            uow.commit()
        return ErpIngressReceipt(
            semantic.entry.entry_id, delivery.entry.entry_id, outbox.entry.entry_id,
            semantic.replay, delivery.replay, validated.facts_sha256,
        )

    def semantic_entry_id(
        self,
        scope: ExecutionScope,
        installation_id: str,
        operation_id: str,
        raw: bytes,
        signature: WebhookSignature,
        *,
        now: datetime,
    ) -> str:
        """Read-only authenticated correlation; never exposes an inbox payload."""
        resolved = self._resolve(scope, installation_id, operation_id)
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ENVELOPE_BYTES:
            raise ErpIngressError("ERP ingress size or encoding is invalid")
        security = self._security_authority.verification_security(resolved)
        if security is None:
            raise ErpIngressError("ERP ingress signature authority unavailable")
        security.assert_dispatch_scope(scope)
        security.verify(raw, signature, now=now)
        if not self._limiter.allow(_partition(resolved), now):
            raise ErpIngressError("ERP installation ingress rate exceeded")
        validated = self._runtime.validate_facts(scope, installation_id, operation_id, raw)
        if self._resolve(scope, installation_id, operation_id) != resolved:
            raise ErpIngressError("ERP installation changed during correlation")
        return build_inbox_entry_id(
            scope=_stable_scope(scope, validated.semantic_key),
            producer=SEMANTIC_PRODUCER, event_id=validated.semantic_key,
        )
