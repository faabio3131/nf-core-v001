"""Shared immutable ERP-06 pre-ingress capture and first-observation stamps."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from kordena_fiscal.domain import ExecutionScope
from kordena_fiscal.events.inbox import FiscalInboxService, build_inbox_entry_id
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpContractError,
    ValidatedErpEnvelope,
    canonical_erp_json,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_ingress import (
    MAX_PAGE_RECORDS,
    SEMANTIC_PRODUCER,
    ErpPageRequest,
)
from kordena_fiscal.integrations.erp_pull import ErpPullTransport
from kordena_fiscal.integrations.erp_registry import ErpConnectorRuntime, ResolvedErpConnector
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import WebhookSecurity, WebhookSignature

_CAPTURE_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class ErpCapturedPageTransport:
    """Stage the validated canonical packet, not a second raw ERP data store.

    A process restart or concurrent fetch reuses the first immutable capture
    for the same stream and revision. The ERP-06 checkpoint is still the sole
    authority for consumed pages. A minimal first-capture stamp in the same
    inbox preserves immutable semantic timestamps across scan identities.
    No token or raw provider payload is stored.
    """

    def __init__(
        self, resolved: ResolvedErpConnector, runtime: ErpConnectorRuntime,
        factory: FiscalUnitOfWorkFactory, transport: ErpPullTransport,
        security: WebhookSecurity, clock: Callable[[], datetime], *, limit: int,
        decode_object: Callable[[bytes], dict[str, Any]],
        error_type: type[ErpContractError],
    ) -> None:
        self._resolved = resolved
        namespace = resolved.descriptor.key.provider
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", namespace):
            raise ErpContractError("ERP capture namespace invalid")
        self._capture_producer = f"erp-{namespace}-projected-page-v1"
        self._stamp_producer = f"erp-{namespace}-snapshot-stamp-v1"
        self._stamp_type = f"erp.{namespace}.snapshot-stamp.v1"
        self._capture_type = f"erp.{namespace}.projected-page.v1"
        self._decode = decode_object
        self._error = error_type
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
            raise self._error("ERP capture installation changed")

    def _existing(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope, key: str,
    ) -> bytes | None:
        entry = uow.inbox.get(build_inbox_entry_id(
            scope=scope, producer=self._capture_producer, event_id=key,
        ))
        if entry is None:
            return None
        if (
            entry.scope.identity_partition_key != scope.identity_partition_key
            or entry.scope.correlation_id != key
            or entry.event_type != self._capture_type
            or not 0 < len(entry.payload) <= MAX_ENVELOPE_BYTES
        ):
            raise self._error("ERP capture identity invalid")
        return entry.payload

    def _stamp(
        self, value: dict[str, Any], facts_sha256: str,
    ) -> dict[str, str]:
        if value.get("facts_sha256") != facts_sha256:
            raise self._error("ERP snapshot facts differ from first capture")
        instant, competence = value.get("occurred_at"), value.get("competence")
        if not isinstance(instant, str) or not isinstance(competence, str):
            raise self._error("ERP snapshot stamp invalid")
        try:
            captured = datetime.fromisoformat(instant.replace("Z", "+00:00"))
        except ValueError:
            raise self._error("ERP snapshot stamp invalid") from None
        if captured.tzinfo is None or captured.utcoffset() is None:
            raise self._error("ERP snapshot stamp invalid")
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
            previous = self._decode(semantic.payload)
            if (
                semantic.scope.identity_partition_key != scope.identity_partition_key
                or semantic.scope.correlation_id != key
                or semantic.event_type != "erp.facts.v1"
                or previous.get("record") != wire["record"]
            ):
                raise self._error("ERP existing semantic identity differs")
            first = self._stamp(previous, validated.facts_sha256)
            if datetime.fromisoformat(first["occurred_at"]) != semantic.occurred_at:
                raise self._error("ERP existing semantic timestamp differs")
        stamp = uow.inbox.get(build_inbox_entry_id(
            scope=scope, producer=self._stamp_producer, event_id=key,
        ))
        if stamp is not None:
            if (
                stamp.scope.identity_partition_key != scope.identity_partition_key
                or stamp.scope.correlation_id != key
                or stamp.event_type != self._stamp_type
                or stamp.occurred_at != _CAPTURE_EPOCH
            ):
                raise self._error("ERP snapshot stamp identity differs")
            stored = self._stamp(self._decode(stamp.payload), validated.facts_sha256)
            if semantic is not None and stored != first:
                raise self._error("ERP snapshot stamp and semantic record differ")
            first = stored
        if (
            datetime.fromisoformat(first["occurred_at"])
            > datetime.fromisoformat(source["observed_at"].replace("Z", "+00:00"))
            or (validated.record_kind == "sale" and first["competence"] != wire["competence"])
        ):
            raise self._error("ERP snapshot observation or competence conflicts")
        source["occurred_at"] = first["occurred_at"]
        wire["competence"] = first["competence"]
        stable = validate_erp_ingress(canonical_erp_json(wire), binding)
        if stable.semantic_key != key or stable.delivery_key != validated.delivery_key:
            raise self._error("ERP snapshot stamp changed identity")
        if stamp is None:
            FiscalInboxService(uow.inbox).receive(
                scope=replace(scope, correlation_id=key),
                producer=self._stamp_producer, event_id=key, event_type=self._stamp_type,
                payload=canonical_erp_json(first), occurred_at=_CAPTURE_EPOCH,
                received_at=self._clock(), idempotency_key=key,
            )
        return stable.payload()

    def _stabilize_packet(self, uow: FiscalUnitOfWork, candidate: bytes) -> bytes:
        packet = self._decode(candidate)
        records = packet.get("records")
        if not isinstance(records, list) or len(records) > MAX_PAGE_RECORDS:
            raise self._error("ERP capture records invalid")
        binding = self._resolved.selection.binding
        packet["records"] = [
            self._stable_snapshot(
                uow, validate_erp_ingress(canonical_erp_json(record), binding),
            )
            for record in records
        ]
        stable = canonical_erp_json(packet)
        if not 0 < len(stable) <= MAX_ENVELOPE_BYTES:
            raise self._error("ERP stable capture exceeds ingress limit")
        return stable

    def _capture_key(self, request: ErpPageRequest) -> str:
        selected = self._resolved.selection
        return hashlib.sha256(canonical_erp_json([
            self._capture_producer, *selected.binding.identity_material,
            selected.manifest_sha256, selected.configuration_reference,
            selected.configuration_revision, self._resolved.operation.operation_id,
            request.stream, request.sequence, request.cursor, self._limit,
        ])).hexdigest()

    def captured_packet(self, request: ErpPageRequest) -> bytes:
        """Read only; never initiate collection or treat capture as consumed."""
        scope = self._resolved.selection.binding.scope
        with self._factory() as uow:
            self._assert_current(uow)
            existing = self._existing(uow, scope, self._capture_key(request))
        if existing is None:
            raise self._error("ERP immutable capture unavailable")
        return existing

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]:
        selected = self._resolved.selection
        scope = selected.binding.scope
        key = self._capture_key(request)
        with self._factory() as uow:
            self._assert_current(uow)
            existing = self._existing(uow, scope, key)
        if existing is None:
            candidate, _ = self._transport.fetch(request)
            if not 0 < len(candidate) <= MAX_ENVELOPE_BYTES:
                raise self._error("ERP capture exceeds ingress limit")
            with self._factory() as uow:
                self._assert_current(uow)
                existing = self._existing(uow, scope, key)
                if existing is None:
                    candidate = self._stabilize_packet(uow, candidate)
                    result = FiscalInboxService(uow.inbox).receive(
                        scope=replace(scope, correlation_id=key),
                        producer=self._capture_producer, event_id=key,
                        event_type=self._capture_type, payload=candidate,
                        occurred_at=_CAPTURE_EPOCH, received_at=self._clock(),
                        idempotency_key=key,
                    )
                    existing = result.entry.payload
                self._assert_current(uow)
                uow.commit()
        return existing, self._security.sign(existing, now=self._clock())


