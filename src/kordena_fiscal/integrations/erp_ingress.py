"""ERP-06 durable ingress foundation, using the existing fiscal inbox/outbox UoW.

The only admitted input is a scoped, authenticated sandbox envelope. This module
does not emit documents, call a provider, or declare a real transport capability.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Protocol

from kordena_fiscal.contingency.outbox import FiscalOutboxService
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import FiscalInboxService, build_inbox_entry_id
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpContractError,
    ValidatedErpEnvelope,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_mapping import ErpMappingEngine, MappingReview
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ResolvedErpConnector,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    WebhookSecurity,
    WebhookSignature,
)

SEMANTIC_PRODUCER = "erp-facts-semantic-v1"
DELIVERY_PRODUCER = "erp-facts-delivery-v1"
PROCESS_OPERATION = "erp_review_facts_v1"
PAGE_PRODUCER = "erp-sync-page-v1"
CURSOR_PRODUCER = "erp-sync-cursor-v1"
HISTORY_PRODUCER = "erp-history-evidence-v1"
MAPPING_REVIEW_PRODUCER = "erp-mapping-review-v1"
MAX_PAGE_RECORDS = 100
_STREAM = re.compile(r"[A-Za-z0-9._-]{1,128}")
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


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


@dataclass(frozen=True, slots=True)
class ErpHistoryGrant:
    """Current, scoped proof from the existing historical evidence authority.

    The authority verifies issuer, artifact kind and competence through the
    canonical import/review path. External claims cannot create this proof.
    """

    archive_entry_id: str
    issuer_cnpj: str
    artifact_kind: str
    competence: str
    reference: str


class ErpHistoryAuthority(Protocol):
    def current(
        self, resolved: ResolvedErpConnector, validated: ValidatedErpEnvelope,
    ) -> ErpHistoryGrant | None: ...


class ErpMappingAuthority(Protocol):
    def mapping(self, resolved: ResolvedErpConnector) -> ErpMappingEngine | None: ...


@dataclass(frozen=True, slots=True)
class ErpPageRequest:
    stream: str
    sequence: int
    cursor: str | None


@dataclass(frozen=True, slots=True)
class ErpPageReceipt:
    sequence: int
    next_cursor: str | None
    replay: bool
    records: tuple[ErpIngressReceipt, ...]
    checkpoint_id: str


def _packet(raw: bytes, fields: frozenset[str]) -> dict[str, Any]:
    """Only canonical JSON packets: duplicates, floats and excess fields rejected."""
    try:
        value = json.loads(raw)
        if (
            not isinstance(value, dict) or set(value) != fields
            or canonical_erp_json(value) != raw
        ):
            raise ErpIngressError("ERP packet is not canonical")
    except (ValueError, UnicodeError, RecursionError, ErpContractError):
        raise ErpIngressError("ERP packet is not canonical") from None
    return value


def _digest(value: object) -> str:
    return hashlib.sha256(canonical_erp_json(value)).hexdigest()


def _cursor(value: object) -> bool:
    return value is None or (
        isinstance(value, str) and 0 < len(value) <= 512 and value.strip() == value
    )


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


def _quota_keys(resolved: ResolvedErpConnector) -> tuple[str, str]:
    binding = resolved.selection.binding
    scope = binding.scope
    account = _digest([
        "erp-account-v1", scope.host_namespace, scope.tenant_id, scope.environment.value,
        binding.provider, binding.external_account_id,
    ])
    return _partition(resolved), account


def _stream_key(resolved: ResolvedErpConnector, stream: str) -> str:
    return _digest([
        _partition(resolved), resolved.descriptor.manifest_sha256,
        resolved.selection.configuration_reference,
        resolved.selection.configuration_revision, resolved.operation.operation_id, stream,
    ])


def _page_key(stream_key: str, sequence: int) -> str:
    return _digest([stream_key, sequence])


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
        history: ErpHistoryAuthority | None = None,
    ) -> None:
        self._runtime = runtime
        self._uow_factory = uow_factory
        self._security_authority = security_authority
        self._limiter = limiter
        self._history = history

    def _resolve(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        *, uow: FiscalUnitOfWork | None = None,
    ) -> ResolvedErpConnector:
        if (
            not isinstance(scope, ExecutionScope)
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            raise ErpIngressError("ERP ingress requires internal homologation scope")
        return self._runtime.resolve_facts(scope, installation_id, operation_id, uow=uow)

    def _authenticate(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        raw: bytes, signature: WebhookSignature, now: datetime,
    ) -> ResolvedErpConnector:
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
        if not self._limiter.allow_all(_quota_keys(resolved), now):
            raise ErpIngressError("ERP installation ingress rate exceeded")
        return resolved

    def _assert_current(
        self, resolved: ResolvedErpConnector, scope: ExecutionScope,
        installation_id: str, operation_id: str,
        *, uow: FiscalUnitOfWork | None = None,
    ) -> None:
        if self._resolve(scope, installation_id, operation_id, uow=uow) != resolved:
            raise ErpIngressError("ERP installation changed during ingress")

    def _verify_history(
        self, uow: FiscalUnitOfWork, resolved: ResolvedErpConnector,
        validated: ValidatedErpEnvelope, now: datetime,
    ) -> str | None:
        if validated.record_kind not in {"historical_artifact", "fiscal_document"}:
            return None
        if self._history is None:
            raise ErpIngressError("ERP historical evidence authority unavailable")
        wire = validated.payload()
        facts = wire["record"]["facts"]
        if validated.record_kind == "historical_artifact":
            kind, reference = facts["artifact_kind"], facts["evidence"]
        else:
            kind, reference = facts["document_kind"] + "_xml", facts["xml"]
        grant = self._history.current(resolved, validated)
        if (
            not isinstance(grant, ErpHistoryGrant)
            or grant.issuer_cnpj != facts["issuer_cnpj"] or grant.artifact_kind != kind
            or grant.competence != wire["competence"] or grant.reference != reference["reference"]
        ):
            raise ErpIngressError("ERP historical evidence proof differs")
        if not isinstance(grant.archive_entry_id, str) or not re.fullmatch(
            r"[a-f0-9]{64}", grant.archive_entry_id,
        ):
            raise ErpIngressError("ERP historical archive identity is invalid")
        entry = uow.archive.get(grant.archive_entry_id)
        scope = resolved.selection.binding.scope
        if (
            entry is None or entry.entry_id != grant.archive_entry_id
            or entry.scope.identity_partition_key != scope.identity_partition_key
            or entry.media_type != reference["media_type"]
            or len(entry.content) != reference["size_bytes"]
            or entry.content_sha256 != reference["sha256"]
            or hashlib.sha256(entry.content).hexdigest() != reference["sha256"]
        ):
            raise ErpIngressError("ERP historical evidence bytes or scope differ")
        # Prevent a second logical import of the same file even if the
        # source assigns a new external identifier. A conflicting identity
        # requires reconciliation rather than a silent second review job.
        key = _digest([_partition(resolved), grant.issuer_cnpj, kind, entry.content_sha256])
        FiscalInboxService(uow.inbox).receive(
            scope=_stable_scope(scope, key), producer=HISTORY_PRODUCER,
            event_id=key, event_type="erp.history.evidence.v1",
            payload=canonical_erp_json({
                "semantic_key": validated.semantic_key,
                "archive_entry_id": entry.entry_id, "competence": grant.competence,
            }),
            occurred_at=_EPOCH, received_at=now, idempotency_key=key,
        )
        if self._history.current(resolved, validated) != grant:
            raise ErpIngressError("ERP historical evidence proof changed")
        return entry.entry_id

    def _persist(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope,
        resolved: ResolvedErpConnector, validated: ValidatedErpEnvelope, raw: bytes, now: datetime,
        *, mapping_evidence: dict[str, object] | None = None,
    ) -> ErpIngressReceipt:
        occurred_at = _instant(validated.payload()["source"]["occurred_at"])
        inbox = FiscalInboxService(uow.inbox)
        payload = _delivery_payload(validated, raw)
        history_entry = self._verify_history(uow, resolved, validated, now)
        if history_entry is not None:
            payload = canonical_erp_json({
                **json.loads(payload), "historical_archive_entry_id": history_entry,
            })
        if mapping_evidence is not None:
            payload = canonical_erp_json({
                **json.loads(payload), "mapping_evidence": mapping_evidence,
            })
        delivery = inbox.receive(
            scope=_stable_scope(scope, validated.delivery_key), producer=DELIVERY_PRODUCER,
            event_id=validated.delivery_key, event_type="erp.delivery.v1",
            payload=payload, occurred_at=occurred_at,
            received_at=now, idempotency_key=validated.delivery_key,
        )
        semantic = inbox.receive(
            scope=_stable_scope(scope, validated.semantic_key), producer=SEMANTIC_PRODUCER,
            event_id=validated.semantic_key, event_type="erp.facts.v1",
            payload=_semantic_payload(validated), occurred_at=occurred_at,
            received_at=now, idempotency_key=validated.semantic_key,
        )
        outbox = FiscalOutboxService(uow.outbox).enqueue(
            scope=semantic.entry.scope, operation=PROCESS_OPERATION,
            deduplication_key=semantic.entry.entry_id,
            payload=semantic.entry.entry_id.encode("ascii"),
            created_at=semantic.entry.received_at,
        )
        return ErpIngressReceipt(
            semantic.entry.entry_id, delivery.entry.entry_id, outbox.entry.entry_id,
            semantic.replay, delivery.replay, validated.facts_sha256,
        )

    def receive(
        self,
        scope: ExecutionScope,
        installation_id: str,
        operation_id: str,
        raw: bytes,
        signature: WebhookSignature,
        *,
        now: datetime,
        expected_delivery_mode: str | None = None,
        expected_resolution: ResolvedErpConnector | None = None,
    ) -> ErpIngressReceipt:
        resolved = self._authenticate(scope, installation_id, operation_id, raw, signature, now)
        if expected_resolution is not None and resolved != expected_resolution:
            raise ErpIngressError("ERP installation changed before ingress")
        if expected_delivery_mode is not None and (
            resolved.operation.delivery_mode != expected_delivery_mode
        ):
            raise ErpIngressError("ERP delivery mode differs from the ingress route")
        validated = self._runtime.validate_facts(scope, installation_id, operation_id, raw)
        self._assert_current(resolved, scope, installation_id, operation_id)
        with self._uow_factory() as uow:
            receipt = self._persist(uow, scope, resolved, validated, raw, now)
            self._assert_current(resolved, scope, installation_id, operation_id, uow=uow)
            uow.commit()
        return receipt

    def receive_mapped(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        raw: bytes, signature: WebhookSignature, *, now: datetime,
        mappings: ErpMappingAuthority,
        expected_delivery_mode: str | None = None,
    ) -> ErpIngressReceipt | MappingReview:
        """Authenticate source AND delivery metadata, then reuse ERP-05."""
        resolved = self._authenticate(scope, installation_id, operation_id, raw, signature, now)
        if expected_delivery_mode is not None and (
            resolved.operation.delivery_mode != expected_delivery_mode
        ):
            raise ErpIngressError("ERP delivery mode differs from the ingress route")
        packet = _packet(raw, frozenset({
            "scope", "source_identity", "operation_id", "source_b64",
            "observed_at", "delivery", "causation_id",
        }))
        binding = resolved.selection.binding
        if (
            packet["scope"] != binding.scope_claims()
            or packet["source_identity"] != binding.source_claims()
            or packet["operation_id"] != operation_id
            or not isinstance(packet["source_b64"], str)
            or not isinstance(packet["observed_at"], str)
            or not isinstance(packet["delivery"], dict)
            or packet["causation_id"] is not None
            and not isinstance(packet["causation_id"], str)
        ):
            raise ErpIngressError("ERP mapped ingress identity or metadata differs")
        try:
            source = base64.b64decode(packet["source_b64"], validate=True)
        except (ValueError, binascii.Error):
            raise ErpIngressError("ERP mapped ingress source encoding is invalid") from None
        if base64.b64encode(source).decode("ascii") != packet["source_b64"]:
            raise ErpIngressError("ERP mapped ingress source encoding is not canonical")
        engine = mappings.mapping(resolved)
        if engine is None:
            raise ErpIngressError("ERP mapping authority unavailable")
        mapped = engine.map(
            scope, installation_id, operation_id, source,
            observed_at=packet["observed_at"], delivery=packet["delivery"],
            causation_id=packet["causation_id"],
        )
        self._assert_current(resolved, scope, installation_id, operation_id)
        if isinstance(mapped, MappingReview):
            # A redacted rejection is durable audit evidence, not a validated
            # fact or consumed delivery identity. No review outbox is created.
            key = _digest([
                _partition(resolved), operation_id, hashlib.sha256(raw).hexdigest(),
            ])
            with self._uow_factory() as uow:
                FiscalInboxService(uow.inbox).receive(
                    scope=_stable_scope(scope, key), producer=MAPPING_REVIEW_PRODUCER,
                    event_id=key, event_type="erp.mapping.review.v1",
                    payload=canonical_erp_json({
                        "reason": mapped.reason, "mapping_sha256": mapped.mapping_sha256,
                        "source_sha256": mapped.source_sha256,
                        "field_path": list(mapped.field_path),
                    }),
                    occurred_at=_EPOCH, received_at=now, idempotency_key=key,
                )
                self._assert_current(resolved, scope, installation_id, operation_id, uow=uow)
                uow.commit()
            return mapped
        engine.reconstruct_source(scope, installation_id, operation_id, mapped)
        validated = self._runtime.validate_facts(
            scope, installation_id, operation_id, mapped.envelope.canonical_bytes,
        )
        provenance = mapped.provenance
        with self._uow_factory() as uow:
            receipt = self._persist(uow, scope, resolved, validated, raw, now, mapping_evidence={
                "mapping_sha256": provenance.mapping_sha256,
                "mapping_revision": provenance.mapping_revision,
                "source_sha256": provenance.source_sha256,
                "canonical_source_sha256": provenance.canonical_source_sha256,
                "binding_sha256": provenance.binding_sha256,
                "facts_sha256": provenance.facts_sha256,
            })
            self._assert_current(resolved, scope, installation_id, operation_id, uow=uow)
            uow.commit()
        return receipt

    def receive_page(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        raw: bytes, signature: WebhookSignature, *, now: datetime,
        expected_request: ErpPageRequest | None = None,
        expected_resolution: ResolvedErpConnector | None = None,
    ) -> ErpPageReceipt:
        """Atomically persist one bounded pull/backfill page and its cursor.

        The signed page binds the cursor, scope, operation and all records.
        Immutable, contiguous checkpoints prevent forks, gaps and cursor reuse.
        A crash rolls back the whole page; replay never adds a second review job.
        """
        resolved = self._authenticate(scope, installation_id, operation_id, raw, signature, now)
        if expected_resolution is not None and resolved != expected_resolution:
            raise ErpIngressError("ERP installation changed before page ingress")
        packet = _packet(raw, frozenset({
            "scope", "source_identity", "operation_id", "stream", "sequence",
            "cursor", "next_cursor", "records",
        }))
        binding = resolved.selection.binding
        stream, sequence = packet["stream"], packet["sequence"]
        cursor, next_cursor = packet["cursor"], packet["next_cursor"]
        records = packet["records"]
        if (
            resolved.operation.delivery_mode not in {"api", "batch"}
            or packet["scope"] != binding.scope_claims()
            or packet["source_identity"] != binding.source_claims()
            or packet["operation_id"] != operation_id
            or not isinstance(stream, str) or not _STREAM.fullmatch(stream)
            or type(sequence) is not int or not 0 <= sequence <= 2_147_483_647
            or not _cursor(cursor) or not _cursor(next_cursor)
            or (sequence == 0) != (cursor is None)
            or (cursor is not None and cursor == next_cursor)
            or not isinstance(records, list) or len(records) > MAX_PAGE_RECORDS
            or (not records and next_cursor is not None)
        ):
            raise ErpIngressError("ERP page identity, cursor or limits are invalid")
        if expected_request is not None and (
            expected_request != ErpPageRequest(stream, sequence, cursor)
        ):
            raise ErpIngressError("ERP pull response differs from requested checkpoint")
        validated_records: list[tuple[ValidatedErpEnvelope, bytes]] = []
        for record in records:
            wire = canonical_erp_json(record)
            validated_records.append((
                self._runtime.validate_facts(scope, installation_id, operation_id, wire),
                wire,
            ))
        self._assert_current(resolved, scope, installation_id, operation_id)
        stream_key = _stream_key(resolved, stream)

        def cursor_key(value: str | None) -> str:
            return _digest([stream_key, value])

        key = _page_key(stream_key, sequence)
        with self._uow_factory() as uow:
            inbox = FiscalInboxService(uow.inbox)
            if sequence:
                previous_key = _page_key(stream_key, sequence - 1)
                previous = uow.inbox.get(build_inbox_entry_id(
                    scope=scope, producer=PAGE_PRODUCER, event_id=previous_key,
                ))
                if previous is None or json.loads(previous.payload)["next_cursor"] != cursor:
                    raise ErpIngressError("ERP page predecessor or cursor is unavailable")
            checkpoint = inbox.receive(
                scope=_stable_scope(scope, key), producer=PAGE_PRODUCER,
                event_id=key, event_type="erp.page.v1",
                payload=canonical_erp_json({
                    "packet_sha256": hashlib.sha256(raw).hexdigest(),
                    "next_cursor": next_cursor, "record_count": len(records),
                }),
                occurred_at=_EPOCH, received_at=now, idempotency_key=key,
            )
            consumed = cursor_key(cursor)
            inbox.receive(
                scope=_stable_scope(scope, consumed), producer=CURSOR_PRODUCER,
                event_id=consumed, event_type="erp.cursor.v1",
                payload=canonical_erp_json({"sequence": sequence}),
                occurred_at=_EPOCH, received_at=now, idempotency_key=consumed,
            )
            if not checkpoint.replay and next_cursor is not None:
                existing = uow.inbox.get(build_inbox_entry_id(
                    scope=scope, producer=CURSOR_PRODUCER, event_id=cursor_key(next_cursor),
                ))
                if existing is not None:
                    raise ErpIngressError("ERP page cursor cycle")
            receipts = tuple(
                self._persist(uow, scope, resolved, validated, wire, now)
                for validated, wire in validated_records
            )
            self._assert_current(resolved, scope, installation_id, operation_id, uow=uow)
            uow.commit()
        return ErpPageReceipt(
            sequence, next_cursor, checkpoint.replay, receipts, checkpoint.entry.entry_id,
        )

    def assert_committed_packet(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        request: ErpPageRequest, raw: bytes, *, expected_resolution: ResolvedErpConnector,
    ) -> str | None:
        """Verify an immutable captured packet against its consumed ERP-06 checkpoint."""
        resolved = self._resolve(scope, installation_id, operation_id)
        if (
            resolved != expected_resolution
            or not _STREAM.fullmatch(request.stream)
            or type(request.sequence) is not int or not 0 <= request.sequence <= 2_147_483_647
            or not _cursor(request.cursor)
            or not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ENVELOPE_BYTES
        ):
            raise ErpIngressError("ERP committed packet request differs")
        packet = _packet(raw, frozenset({
            "scope", "source_identity", "operation_id", "stream", "sequence",
            "cursor", "next_cursor", "records",
        }))
        if (
            packet["scope"] != resolved.selection.binding.scope_claims()
            or packet["source_identity"] != resolved.selection.binding.source_claims()
            or packet["operation_id"] != operation_id or packet["stream"] != request.stream
            or packet["sequence"] != request.sequence or packet["cursor"] != request.cursor
            or not _cursor(packet["next_cursor"]) or not isinstance(packet["records"], list)
            or len(packet["records"]) > MAX_PAGE_RECORDS
        ):
            raise ErpIngressError("ERP committed packet identity differs")
        key = _page_key(_stream_key(resolved, request.stream), request.sequence)
        with self._uow_factory() as uow:
            entry = uow.inbox.get(build_inbox_entry_id(
                scope=scope, producer=PAGE_PRODUCER, event_id=key,
            ))
            if (
                entry is None or entry.scope.identity_partition_key != scope.identity_partition_key
                or entry.scope.correlation_id != key or entry.event_type != "erp.page.v1"
                or entry.payload != canonical_erp_json({
                    "packet_sha256": hashlib.sha256(raw).hexdigest(),
                    "next_cursor": packet["next_cursor"], "record_count": len(packet["records"]),
                })
            ):
                raise ErpIngressError("ERP packet has no matching committed checkpoint")
            self._assert_current(resolved, scope, installation_id, operation_id, uow=uow)
        cursor = packet["next_cursor"]
        return cursor if isinstance(cursor, str) else None

    def next_page_request(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        stream: str, sequence: int,
    ) -> ErpPageRequest | None:
        """Trusted pull composition resumes from the previous committed cursor.

        The caller supplies a sequence, not a cursor. Zero is the initial page;
        a terminal predecessor returns None. Skipping a predecessor is denied.
        No arbitrary checkpoint reader is exposed on the HTTP surface.
        """
        resolved = self._resolve(scope, installation_id, operation_id)
        if (
            resolved.operation.delivery_mode not in {"api", "batch"}
            or not isinstance(stream, str) or not _STREAM.fullmatch(stream)
            or type(sequence) is not int or not 0 <= sequence <= 2_147_483_647
        ):
            raise ErpIngressError("ERP pull request is invalid")
        if sequence == 0:
            return ErpPageRequest(stream, sequence, None)
        key = _page_key(_stream_key(resolved, stream), sequence - 1)
        with self._uow_factory() as uow:
            entry = uow.inbox.get(build_inbox_entry_id(
                scope=scope, producer=PAGE_PRODUCER, event_id=key,
            ))
            if entry is None or entry.scope.identity_partition_key != scope.identity_partition_key:
                raise ErpIngressError("ERP pull predecessor is unavailable")
            cursor = json.loads(entry.payload)["next_cursor"]
            self._assert_current(resolved, scope, installation_id, operation_id, uow=uow)
        if cursor is None:
            return None
        if not isinstance(cursor, str) or not _cursor(cursor):
            raise ErpIngressError("ERP persisted cursor is invalid")
        return ErpPageRequest(stream, sequence, cursor)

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
        if not self._limiter.allow_all(_quota_keys(resolved), now):
            raise ErpIngressError("ERP installation ingress rate exceeded")
        validated = self._runtime.validate_facts(scope, installation_id, operation_id, raw)
        if self._resolve(scope, installation_id, operation_id) != resolved:
            raise ErpIngressError("ERP installation changed during correlation")
        return build_inbox_entry_id(
            scope=_stable_scope(scope, validated.semantic_key),
            producer=SEMANTIC_PRODUCER, event_id=validated.semantic_key,
        )
