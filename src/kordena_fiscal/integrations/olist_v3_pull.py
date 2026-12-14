"""Olist read snapshots through the existing ERP-06 atomic page checkpoint.

The source is a trusted in-process sandbox port, not a network credential
authority. Offset pagination alone cannot certify incremental completeness.
Capture metadata must be stable across replay; no provider time is invented.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from kordena_fiscal.connectors.olist_v3_api import (
    decode_olist_object,
    parse_page,
    positive_id,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_captured_page import ErpCapturedPageTransport
from kordena_fiscal.integrations.erp_contract import canonical_erp_json
from kordena_fiscal.integrations.erp_ingress import (
    MAX_PAGE_RECORDS,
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
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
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


class OlistCapturedPageTransport(ErpCapturedPageTransport):
    """Compatibility wrapper preserving all Olist capture identities."""

    def __init__(
        self, resolved: ResolvedErpConnector, runtime: ErpConnectorRuntime,
        factory: FiscalUnitOfWorkFactory, transport: OlistSandboxPageTransport,
        security: WebhookSecurity, clock: Callable[[], datetime], *, limit: int,
    ) -> None:
        super().__init__(
            resolved, runtime, factory, transport, security, clock, limit=limit,
            decode_object=decode_olist_object, error_type=OlistReviewRequired,
        )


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
