"""Olist read snapshots through the existing ERP-06 atomic page checkpoint.

The source is a trusted in-process sandbox port, not a network credential
authority. Offset pagination alone cannot certify incremental completeness.
Capture metadata must be stable across replay; no provider time is invented.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Protocol

from kordena_fiscal.connectors.olist_v3_api import (
    decode_olist_object,
    parse_page,
    positive_id,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import FiscalInboxService, build_inbox_entry_id
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ValidatedErpEnvelope,
    canonical_erp_json,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_ingress import (
    MAX_PAGE_RECORDS,
    SEMANTIC_PRODUCER,
    ErpDurableIngress,
    ErpPageReceipt,
    ErpPageRequest,
)
from kordena_fiscal.integrations.erp_pull import ErpPullCoordinator, ErpPullTransport
from kordena_fiscal.integrations.erp_registry import ErpConnectorRuntime, ResolvedErpConnector
from kordena_fiscal.integrations.olist_v3 import (
    OLIST_KEY,
    OLIST_SANDBOX_SHA256,
    OlistReviewRequired,
    project_olist_snapshot,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import WebhookSecurity, WebhookSignature

_KINDS = {"read-product": "product", "read-partner": "partner", "read-sale": "sale"}
_CURSOR = re.compile(r"olist-v3:([1-9][0-9]{0,2}):([1-9][0-9]{0,9}):([1-9][0-9]{0,9})")


@dataclass(frozen=True, slots=True, repr=False)
class OlistCollectedDetail:
    raw: bytes
    captured_at: datetime
    observed_at: datetime
    competence: str
    product_snapshots: Mapping[int, bytes] | None = None
    customer_confirmed: bool = False


@dataclass(frozen=True, slots=True, repr=False)
class OlistCollectedPage:
    raw: bytes
    details: tuple[OlistCollectedDetail, ...]


class OlistSnapshotSource(Protocol):
    """Trusted, scope-bound immutable captures; never accept these from an HTTP caller."""

    def collect(
        self, resolved: ResolvedErpConnector, kind: str, *, limit: int, offset: int,
    ) -> OlistCollectedPage: ...


def _kind(resolved: ResolvedErpConnector) -> str | None:
    if (
        resolved.descriptor.key != OLIST_KEY
        or resolved.descriptor.manifest_sha256 != OLIST_SANDBOX_SHA256
        or resolved.selection.binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or resolved.operation.delivery_mode != "api"
    ):
        return None
    return _KINDS.get(resolved.operation.operation_id)


class OlistSandboxPageTransport:
    def __init__(
        self, resolved: ResolvedErpConnector, source: OlistSnapshotSource,
        security: WebhookSecurity, clock: Callable[[], datetime], *, limit: int,
    ) -> None:
        kind = _kind(resolved)
        if kind is None or type(limit) is not int or not 1 <= limit <= MAX_PAGE_RECORDS:
            raise OlistReviewRequired("Olist sandbox page authority or limit invalid")
        self._resolved = resolved
        self._kind = kind
        self._source = source
        self._security = security
        self._clock = clock
        self._limit = limit

    def _offset(self, request: ErpPageRequest) -> tuple[int, int | None]:
        if request.sequence == 0 and request.cursor is None:
            return 0, None
        if request.sequence <= 0 or not isinstance(request.cursor, str):
            raise OlistReviewRequired("Olist page cursor is invalid")
        match = _CURSOR.fullmatch(request.cursor)
        if match is None:
            raise OlistReviewRequired("Olist page cursor is invalid")
        limit, total, offset = map(int, match.groups())
        if (
            limit != self._limit or not 0 < offset < total <= 2_147_483_647
            or offset != request.sequence * limit
        ):
            raise OlistReviewRequired("Olist page cursor differs from committed scan")
        return offset, total

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]:
        offset, previous_total = self._offset(request)
        collected = self._source.collect(
            self._resolved, self._kind, limit=self._limit, offset=offset,
        )
        page = parse_page(collected.raw, limit=self._limit, offset=offset)
        if previous_total is not None and previous_total != page.total:
            raise OlistReviewRequired("Olist total changed; restart or reconcile scan")
        if len(page.ids) != len(collected.details):
            raise OlistReviewRequired("Olist page details are incomplete")
        binding = self._resolved.selection.binding
        records = []
        now = self._clock()
        for identifier, detail in zip(page.ids, collected.details, strict=True):
            if positive_id(decode_olist_object(detail.raw).get("id")) != identifier:
                raise OlistReviewRequired("Olist detail identity differs from page")
            if (
                now.tzinfo is None or now.utcoffset() is None
                or detail.observed_at.tzinfo is None or detail.observed_at.utcoffset() is None
                or detail.observed_at > now
            ):
                raise OlistReviewRequired("Olist observation or collection clock invalid")
            request_id = hashlib.sha256(canonical_erp_json([
                "olist-page-delivery/v1", *binding.identity_material,
                self._resolved.selection.configuration_reference,
                self._resolved.selection.configuration_revision,
                request.stream, request.sequence, self._kind, identifier,
            ])).hexdigest()
            validated = project_olist_snapshot(
                binding, self._kind, detail.raw,
                captured_at=detail.captured_at, observed_at=detail.observed_at,
                competence=detail.competence, request_id=request_id,
                product_snapshots=detail.product_snapshots,
                customer_confirmed=detail.customer_confirmed,
            )
            records.append(validated.payload())
        next_cursor = (
            f"olist-v3:{self._limit}:{page.total}:{page.next_offset}"
            if page.next_offset is not None else None
        )
        packet = canonical_erp_json({
            "scope": binding.scope_claims(), "source_identity": binding.source_claims(),
            "operation_id": self._resolved.operation.operation_id,
            "stream": request.stream, "sequence": request.sequence,
            "cursor": request.cursor, "next_cursor": next_cursor, "records": records,
        })
        return packet, self._security.sign(packet, now=now)


_CAPTURE_PRODUCER = "erp-olist-projected-page-v1"
_STAMP_PRODUCER = "erp-olist-snapshot-stamp-v1"
_STAMP_TYPE = "erp.olist.snapshot-stamp.v1"
_CAPTURE_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class OlistCapturedPageTransport:
    """Stage the validated canonical packet, not a second raw ERP data store.

    A process restart or concurrent fetch reuses the first immutable capture
    for the same stream and revision. The ERP-06 checkpoint is still the sole
    authority for consumed pages. A minimal first-capture stamp in the same
    inbox preserves immutable semantic timestamps across scan identities.
    No token or raw provider payload is stored.
    """

    def __init__(
        self, resolved: ResolvedErpConnector, runtime: ErpConnectorRuntime,
        factory: FiscalUnitOfWorkFactory, transport: OlistSandboxPageTransport,
        security: WebhookSecurity, clock: Callable[[], datetime], *, limit: int,
    ) -> None:
        self._resolved = resolved
        self._runtime = runtime
        self._factory = factory
        self._transport = transport
        self._security = security
        self._clock = clock
        self._limit = limit

    def _assert_current(self, uow: FiscalUnitOfWork) -> None:
        selected = self._resolved.selection
        if self._runtime.resolve_facts(
            selected.binding.scope, selected.binding.installation_id,
            self._resolved.operation.operation_id, uow=uow,
        ) != self._resolved:
            raise OlistReviewRequired("Olist capture installation changed")

    def _existing(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope, key: str,
    ) -> bytes | None:
        entry = uow.inbox.get(build_inbox_entry_id(
            scope=scope, producer=_CAPTURE_PRODUCER, event_id=key,
        ))
        if entry is None:
            return None
        if (
            entry.scope.identity_partition_key != scope.identity_partition_key
            or entry.scope.correlation_id != key
            or entry.event_type != "erp.olist.projected-page.v1"
            or not 0 < len(entry.payload) <= MAX_ENVELOPE_BYTES
        ):
            raise OlistReviewRequired("Olist capture identity invalid")
        return entry.payload

    @staticmethod
    def _stamp(
        value: dict[str, Any], facts_sha256: str,
    ) -> dict[str, str]:
        if value.get("facts_sha256") != facts_sha256:
            raise OlistReviewRequired("Olist snapshot facts differ from first capture")
        instant, competence = value.get("occurred_at"), value.get("competence")
        if not isinstance(instant, str) or not isinstance(competence, str):
            raise OlistReviewRequired("Olist snapshot stamp invalid")
        try:
            captured = datetime.fromisoformat(instant.replace("Z", "+00:00"))
        except ValueError:
            raise OlistReviewRequired("Olist snapshot stamp invalid") from None
        if captured.tzinfo is None or captured.utcoffset() is None:
            raise OlistReviewRequired("Olist snapshot stamp invalid")
        return {
            "facts_sha256": facts_sha256,
            "occurred_at": captured.astimezone(UTC).isoformat(),
            "competence": competence,
        }

    def _stable_snapshot(
        self, uow: FiscalUnitOfWork, validated: ValidatedErpEnvelope,
    ) -> dict[str, Any]:
        binding = self._resolved.selection.binding
        scope = binding.scope
        key = validated.semantic_key
        wire = validated.payload()
        source = wire["source"]
        first = self._stamp({
            "facts_sha256": validated.facts_sha256,
            "occurred_at": source["occurred_at"], "competence": wire["competence"],
        }, validated.facts_sha256)
        # The canonical semantic inbox is authoritative if this version was
        # already consumed (including by the existing direct sandbox ingress).
        semantic = uow.inbox.get(build_inbox_entry_id(
            scope=scope, producer=SEMANTIC_PRODUCER, event_id=key,
        ))
        if semantic is not None:
            previous = decode_olist_object(semantic.payload)
            if (
                semantic.scope.identity_partition_key != scope.identity_partition_key
                or semantic.scope.correlation_id != key
                or semantic.event_type != "erp.facts.v1"
                or previous.get("record") != wire["record"]
            ):
                raise OlistReviewRequired("Olist existing semantic identity differs")
            first = self._stamp(previous, validated.facts_sha256)
            if datetime.fromisoformat(first["occurred_at"]) != semantic.occurred_at:
                raise OlistReviewRequired("Olist existing semantic timestamp differs")
        stamp = uow.inbox.get(build_inbox_entry_id(
            scope=scope, producer=_STAMP_PRODUCER, event_id=key,
        ))
        if stamp is not None:
            if (
                stamp.scope.identity_partition_key != scope.identity_partition_key
                or stamp.scope.correlation_id != key
                or stamp.event_type != _STAMP_TYPE
                or stamp.occurred_at != _CAPTURE_EPOCH
            ):
                raise OlistReviewRequired("Olist snapshot stamp identity differs")
            stored = self._stamp(decode_olist_object(stamp.payload), validated.facts_sha256)
            if semantic is not None and stored != first:
                raise OlistReviewRequired("Olist snapshot stamp and semantic record differ")
            first = stored
        if (
            datetime.fromisoformat(first["occurred_at"])
            > datetime.fromisoformat(source["observed_at"].replace("Z", "+00:00"))
            or (validated.record_kind == "sale" and first["competence"] != wire["competence"])
        ):
            raise OlistReviewRequired("Olist snapshot observation or competence conflicts")
        source["occurred_at"] = first["occurred_at"]
        wire["competence"] = first["competence"]
        stable = validate_erp_ingress(canonical_erp_json(wire), binding)
        if stable.semantic_key != key or stable.delivery_key != validated.delivery_key:
            raise OlistReviewRequired("Olist snapshot stamp changed identity")
        if stamp is None:
            FiscalInboxService(uow.inbox).receive(
                scope=replace(scope, correlation_id=key),
                producer=_STAMP_PRODUCER, event_id=key, event_type=_STAMP_TYPE,
                payload=canonical_erp_json(first), occurred_at=_CAPTURE_EPOCH,
                received_at=self._clock(), idempotency_key=key,
            )
        return stable.payload()

    def _stabilize_packet(self, uow: FiscalUnitOfWork, candidate: bytes) -> bytes:
        packet = decode_olist_object(candidate)
        records = packet.get("records")
        if not isinstance(records, list) or len(records) > MAX_PAGE_RECORDS:
            raise OlistReviewRequired("Olist capture records invalid")
        binding = self._resolved.selection.binding
        packet["records"] = [
            self._stable_snapshot(
                uow, validate_erp_ingress(canonical_erp_json(record), binding),
            )
            for record in records
        ]
        stable = canonical_erp_json(packet)
        if not 0 < len(stable) <= MAX_ENVELOPE_BYTES:
            raise OlistReviewRequired("Olist stable capture exceeds ingress limit")
        return stable

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]:
        selected = self._resolved.selection
        scope = selected.binding.scope
        key = hashlib.sha256(canonical_erp_json([
            _CAPTURE_PRODUCER, *selected.binding.identity_material,
            selected.manifest_sha256, selected.configuration_reference,
            selected.configuration_revision, self._resolved.operation.operation_id,
            request.stream, request.sequence, request.cursor, self._limit,
        ])).hexdigest()
        with self._factory() as uow:
            self._assert_current(uow)
            existing = self._existing(uow, scope, key)
        if existing is None:
            candidate, _ = self._transport.fetch(request)
            if not 0 < len(candidate) <= MAX_ENVELOPE_BYTES:
                raise OlistReviewRequired("Olist capture exceeds ingress limit")
            with self._factory() as uow:
                self._assert_current(uow)
                existing = self._existing(uow, scope, key)
                if existing is None:
                    candidate = self._stabilize_packet(uow, candidate)
                    result = FiscalInboxService(uow.inbox).receive(
                        scope=replace(scope, correlation_id=key),
                        producer=_CAPTURE_PRODUCER, event_id=key,
                        event_type="erp.olist.projected-page.v1", payload=candidate,
                        occurred_at=_CAPTURE_EPOCH, received_at=self._clock(),
                        idempotency_key=key,
                    )
                    existing = result.entry.payload
                self._assert_current(uow)
                uow.commit()
        return existing, self._security.sign(existing, now=self._clock())


class OlistSandboxPull:
    """Compose the canonical coordinator; no second cursor, inbox, or outbox."""

    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress,
        source: OlistSnapshotSource, security: WebhookSecurity,
        clock: Callable[[], datetime], *, limit: int = 20,
        capture_factory: FiscalUnitOfWorkFactory | None = None,
    ) -> None:
        self._runtime = runtime
        self._capture_factory = capture_factory
        self._source = source
        self._security = security
        self._clock = clock
        self._limit = limit
        self._coordinator = ErpPullCoordinator(runtime, ingress, self, receipt_clock=clock)

    def transport(self, resolved: ResolvedErpConnector) -> ErpPullTransport | None:
        if _kind(resolved) is None:
            return None
        transport = OlistSandboxPageTransport(
            resolved, self._source, self._security, self._clock, limit=self._limit,
        )
        if self._capture_factory is None:
            return transport
        return OlistCapturedPageTransport(
            resolved, self._runtime, self._capture_factory, transport,
            self._security, self._clock, limit=self._limit,
        )

    def pull_next(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        stream: str, sequence: int, *, now: datetime,
    ) -> ErpPageReceipt | None:
        return self._coordinator.pull_next(
            scope, installation_id, operation_id, stream, sequence, now=now,
        )
