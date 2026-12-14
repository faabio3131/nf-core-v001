"""Omie catalogue scan through ERP-06 and the common durable capture."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from kordena_fiscal.connectors.omie_v1_api import (
    assert_change_detail,
    decode_omie_object,
    parse_change_page,
    parse_product_page,
    parse_receipt_page,
    product_id,
    read_contract,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_captured_page import ErpCapturedPageTransport
from kordena_fiscal.integrations.erp_contract import canonical_erp_json, validate_erp_ingress
from kordena_fiscal.integrations.erp_ingress import (
    MAX_PAGE_RECORDS,
    ErpDurableIngress,
    ErpPageReceipt,
    ErpPageRequest,
)
from kordena_fiscal.integrations.erp_pull import ErpPullCoordinator, ErpPullTransport
from kordena_fiscal.integrations.erp_registry import ErpConnectorRuntime, ResolvedErpConnector
from kordena_fiscal.integrations.omie_authenticated_source import OmieAuthenticatedCatalogue
from kordena_fiscal.integrations.omie_v1 import (
    OMIE_KEY,
    OMIE_SANDBOX_SHA256,
    OmieFactProof,
    OmieReviewRequired,
    project_omie_fact,
    project_omie_product,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import WebhookSecurity, WebhookSignature

_CURSOR = re.compile(r"omie-v1:([1-9][0-9]{0,2}):([1-9][0-9]{0,9}):([1-9][0-9]{0,9})")


class OmieCataloguePageTransport:
    def __init__(
        self, resolved: ResolvedErpConnector, source: OmieAuthenticatedCatalogue,
        security: WebhookSecurity, clock: Callable[[], datetime], *, limit: int,
    ) -> None:
        self._resolved = resolved
        self._source = source
        self._security = security
        self._clock = clock
        self._limit = limit

    def _page(self, request: ErpPageRequest) -> tuple[int, int | None]:
        if request.sequence == 0 and request.cursor is None:
            return 1, None
        match = _CURSOR.fullmatch(request.cursor or "")
        if match is None or request.sequence < 1:
            raise OmieReviewRequired("Omie page cursor invalid")
        limit, total, page = map(int, match.groups())
        if (
            limit != self._limit or page != request.sequence + 1
            or not 0 < total <= 2_147_483_647 or (page - 1) * limit >= total
        ):
            raise OmieReviewRequired("Omie cursor differs from committed scan")
        return page, total

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]:
        page, previous_total = self._page(request)
        raw, details = self._source.collect(self._resolved, page=page, limit=self._limit)
        parsed = parse_product_page(raw, page=page, limit=self._limit)
        if previous_total is not None and previous_total != parsed.total:
            raise OmieReviewRequired("Omie total changed; reconcile scan")
        if tuple(d.identifier for d in details) != parsed.ids:
            raise OmieReviewRequired("Omie collected identities differ")
        selected = self._resolved.selection
        binding = selected.binding
        now = self._clock()
        records = []
        for detail in details:
            if (
                now.tzinfo is None or now.utcoffset() is None
                or detail.observed_at.tzinfo is None or detail.observed_at.utcoffset() is None
                or detail.observed_at > now
            ):
                raise OmieReviewRequired("Omie observation clock invalid")
            delivery_id = hashlib.sha256(canonical_erp_json([
                "omie-page-delivery/v1", *binding.identity_material,
                selected.configuration_reference, selected.configuration_revision,
                request.stream, request.sequence, detail.identifier,
            ])).hexdigest()
            records.append(project_omie_product(
                binding, detail.raw, expected_product_id=detail.identifier,
                captured_at=detail.captured_at, observed_at=detail.observed_at,
                competence=detail.captured_at.strftime("%Y-%m"), request_id=delivery_id,
            ).payload())
        cursor = (
            f"omie-v1:{self._limit}:{parsed.total}:{parsed.next_page}"
            if parsed.next_page is not None else None
        )
        packet = canonical_erp_json({
            "scope": binding.scope_claims(), "source_identity": binding.source_claims(),
            "operation_id": "read-product", "stream": request.stream,
            "sequence": request.sequence, "cursor": request.cursor,
            "next_cursor": cursor, "records": records,
        })
        return packet, self._security.sign(packet, now=now)


class OmieFactEvidenceAuthority(Protocol):
    """Independent evidence for a specific source record and installation."""

    def current(
        self, resolved: ResolvedErpConnector, kind: str, raw: bytes, now: datetime,
    ) -> OmieFactProof | None: ...


_DETAIL_STREAM = re.compile(r"detail-([1-9][0-9]{0,15})-[A-Za-z0-9._-]{1,96}")
_CHANGE_STREAM = re.compile(r"changes-([0-9]{8})-([0-9]{8})-[A-Za-z0-9._-]{1,88}")
_CHANGE_CURSOR = re.compile(
    r"omie-changes-v1:([1-9][0-9]{0,2}):([1-9][0-9]{0,9}):"
    r"([1-9][0-9]{0,9}):([1-9][0-9]{0,15})",
)


_RECEIPT_STREAM = re.compile(r"receipts-([0-9]{8})-([0-9]{8})-[A-Za-z0-9._-]{1,88}")
_RECEIPT_CURSOR = re.compile(r"omie-receipts-v1:([1-9][0-9]{0,15})")


class OmieDetailPageTransport:
    def __init__(
        self, resolved: ResolvedErpConnector, source: OmieAuthenticatedCatalogue,
        evidence: OmieFactEvidenceAuthority | None, security: WebhookSecurity,
        clock: Callable[[], datetime], *, limit: int,
    ) -> None:
        self._resolved = resolved
        self._source = source
        self._evidence = evidence
        self._security = security
        self._clock = clock
        self._limit = limit

    def _changes(
        self, request: ErpPageRequest, match: re.Match[str],
    ) -> tuple[tuple[tuple[int, bytes], ...], str | None]:
        operation = self._resolved.operation.operation_id
        if operation not in {"read-partner", "read-sale"}:
            raise OmieReviewRequired("Omie change stream operation differs")
        try:
            start, end = (datetime.strptime(value, "%Y%m%d").date() for value in match.groups())
        except ValueError:
            raise OmieReviewRequired("Omie change period invalid") from None
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None or end >= now.date():
            raise OmieReviewRequired("Omie change window must end before the current day")
        page, total, previous_id = 1, None, 0
        if request.sequence != 0 or request.cursor is not None:
            marker = _CHANGE_CURSOR.fullmatch(request.cursor or "")
            if request.sequence < 1 or marker is None:
                raise OmieReviewRequired("Omie change cursor invalid")
            limit, total, page, previous_id = map(int, marker.groups())
            if (
                limit != self._limit or page != request.sequence + 1
                or (page - 1) * limit >= total
            ):
                raise OmieReviewRequired("Omie change checkpoint differs")
        raw = self._source.read_changes(
            self._resolved, start=start, end=end, page=page, limit=self._limit,
        )
        parsed = parse_change_page(
            raw, operation, start=start, end=end, page=page, limit=self._limit,
        )
        if (
            total is not None and parsed.total != total
            or parsed.ids and parsed.ids[0] <= previous_id
        ):
            raise OmieReviewRequired("Omie change scan drift; reconcile window")
        rows = []
        for identifier in parsed.ids:
            detail = self._source.read_detail(self._resolved, identifier)
            assert_change_detail(detail, operation, identifier, start=start, end=end)
            rows.append((identifier, detail))
        cursor = None
        if parsed.next_page is not None:
            cursor = (
                f"omie-changes-v1:{self._limit}:{parsed.total}:"
                f"{parsed.next_page}:{parsed.ids[-1]}"
            )
        return tuple(rows), cursor

    def _rows(
        self, request: ErpPageRequest,
    ) -> tuple[tuple[tuple[int, bytes], ...], str | None]:
        change_match = _CHANGE_STREAM.fullmatch(request.stream)
        if change_match is not None:
            return self._changes(request, change_match)
        if self._resolved.operation.operation_id != "read-payment":
            match = _DETAIL_STREAM.fullmatch(request.stream)
            if request.sequence != 0 or request.cursor is not None or match is None:
                raise OmieReviewRequired("Omie detail stream requires explicit identity")
            identifier = product_id(int(match.group(1)))
            return ((identifier, self._source.read_detail(self._resolved, identifier)),), None
        match = _RECEIPT_STREAM.fullmatch(request.stream)
        if match is None:
            raise OmieReviewRequired("Omie receipt stream requires a bounded period")
        try:
            start, end = (datetime.strptime(value, "%Y%m%d").date() for value in match.groups())
        except ValueError:
            raise OmieReviewRequired("Omie receipt period invalid") from None
        if request.sequence == 0 and request.cursor is None:
            cursor = 0
        else:
            marker = _RECEIPT_CURSOR.fullmatch(request.cursor or "")
            if request.sequence < 1 or marker is None:
                raise OmieReviewRequired("Omie receipt cursor invalid")
            cursor = product_id(int(marker.group(1)))
        raw = self._source.read_receipts(
            self._resolved, start=start, end=end, cursor=cursor, limit=self._limit,
        )
        page = parse_receipt_page(raw, start=start, end=end, cursor=cursor, limit=self._limit)
        next_cursor = None if page.next_cursor is None else f"omie-receipts-v1:{page.next_cursor}"
        return page.rows, next_cursor

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]:
        operation = self._resolved.operation.operation_id
        kind = operation.removeprefix("read-")
        rows, cursor = self._rows(request)
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise OmieReviewRequired("Omie observation clock invalid")
        selected = self._resolved.selection
        binding = selected.binding
        records = []
        for identifier, raw in rows:
            proof = (
                None if self._evidence is None
                else self._evidence.current(self._resolved, kind, raw, now)
            )
            competence = now.strftime("%Y-%m")
            if kind == "sale":
                try:
                    value = decode_omie_object(raw)["pedido_venda_produto"]["infoCadastro"]["dFat"]
                    competence = datetime.strptime(value, "%d/%m/%Y").strftime("%Y-%m")
                except (KeyError, ValueError, TypeError):
                    raise OmieReviewRequired("Omie billing date requires review") from None
            if kind == "payment":
                if proof is None or proof.received_at is None:
                    raise OmieReviewRequired("Omie receipt date evidence unavailable")
                competence = proof.received_at.strftime("%Y-%m")
            delivery_id = hashlib.sha256(canonical_erp_json([
                "omie-page-delivery/v1", *binding.identity_material,
                selected.configuration_reference, selected.configuration_revision,
                operation, request.stream, request.sequence, identifier,
            ])).hexdigest()
            records.append(project_omie_fact(
                binding, kind, raw, expected_id=identifier,
                captured_at=now, observed_at=now, competence=competence,
                request_id=delivery_id, proof=proof,
            ).payload())
        self._source.authorize(self._resolved)
        packet = canonical_erp_json({
            "scope": binding.scope_claims(), "source_identity": binding.source_claims(),
            "operation_id": operation, "stream": request.stream,
            "sequence": request.sequence, "cursor": request.cursor,
            "next_cursor": cursor, "records": records,
        })
        return packet, self._security.sign(packet, now=now)


@dataclass(frozen=True, slots=True)
class OmieWindowReconciliation:
    """Comparison of two complete committed scans, not proof of provider completeness."""

    unchanged_count: int
    appeared: tuple[str, ...]
    absent: tuple[str, ...]
    changed: tuple[str, ...]

    @property
    def matching(self) -> bool:
        return not (self.appeared or self.absent or self.changed)


class OmieSandboxPull:
    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress,
        source: OmieAuthenticatedCatalogue, factory: FiscalUnitOfWorkFactory,
        security: WebhookSecurity, clock: Callable[[], datetime], *,
        limit: int = 20, enabled: bool = False, runtime_environment: str,
        evidence: OmieFactEvidenceAuthority | None = None,
    ) -> None:
        if (
            enabled is not True or runtime_environment not in {"test", "development"}
            or type(limit) is not int or not 1 <= limit <= MAX_PAGE_RECORDS
        ):
            raise OmieReviewRequired("Omie pull disabled or invalid")
        self._runtime = runtime
        self._ingress = ingress
        self._factory = factory
        self._source = source
        self._security = security
        self._clock = clock
        self._limit = limit
        self._evidence = evidence
        self._coordinator = ErpPullCoordinator(runtime, ingress, self, receipt_clock=clock)

    def transport(self, resolved: ResolvedErpConnector) -> ErpPullTransport | None:
        if (
            resolved.descriptor.key != OMIE_KEY
            or resolved.descriptor.manifest_sha256 != OMIE_SANDBOX_SHA256
            or resolved.selection.binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or read_contract(resolved.operation.operation_id) is None
        ):
            return None
        if resolved.operation.operation_id in {"read-partner", "read-sale", "read-payment"}:
            if self._evidence is None:
                raise OmieReviewRequired("Omie independent fact evidence authority unavailable")
        self._source.authorize(resolved)
        transport: ErpPullTransport
        if resolved.operation.operation_id == "read-product":
            transport = OmieCataloguePageTransport(
                resolved, self._source, self._security, self._clock, limit=self._limit,
            )
        else:
            transport = OmieDetailPageTransport(
                resolved, self._source, self._evidence, self._security, self._clock,
                limit=self._limit,
            )
        return ErpCapturedPageTransport(
            resolved, self._runtime, self._factory, transport,
            self._security, self._clock, limit=self._limit,
            decode_object=decode_omie_object, error_type=OmieReviewRequired,
        )

    def _committed_scan(
        self, resolved: ResolvedErpConnector, stream: str, max_pages: int,
    ) -> dict[str, tuple[str, str]]:
        binding = resolved.selection.binding
        scope, installation = binding.scope, binding.installation_id
        operation = resolved.operation.operation_id
        transport = self.transport(resolved)
        if not isinstance(transport, ErpCapturedPageTransport):
            raise OmieReviewRequired("Omie capture authority unavailable")
        entries: dict[str, tuple[str, str]] = {}
        for sequence in range(max_pages):
            request = self._ingress.next_page_request(
                scope, installation, operation, stream, sequence,
            )
            if request is None:
                raise OmieReviewRequired("Omie scan terminal checkpoint inconsistent")
            raw = transport.captured_packet(request)
            cursor = self._ingress.assert_committed_packet(
                scope, installation, operation, request, raw, expected_resolution=resolved,
            )
            for record in decode_omie_object(raw)["records"]:
                validated = validate_erp_ingress(canonical_erp_json(record), binding)
                source = validated.payload()["source"]
                identifier = source["external_id"]
                if identifier in entries:
                    raise OmieReviewRequired("Omie committed scan contains duplicate identity")
                entries[identifier] = (source["source_version"], validated.facts_sha256)
            if cursor is None:
                return entries
        raise OmieReviewRequired("Omie committed scan exceeds reconciliation page bound")

    def reconcile_change_window(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        first_stream: str, second_stream: str, *, max_pages: int = 100,
    ) -> OmieWindowReconciliation:
        """Compare two terminal ERP-06 scans; never infer deletion or advance a watermark."""
        first = _CHANGE_STREAM.fullmatch(first_stream)
        second = _CHANGE_STREAM.fullmatch(second_stream)
        if (
            operation_id not in {"read-partner", "read-sale"}
            or first is None or second is None or first.groups() != second.groups()
            or first_stream == second_stream
            or type(max_pages) is not int or not 1 <= max_pages <= 1000
        ):
            raise OmieReviewRequired("Omie reconciliation requires distinct scans of one window")
        resolved = self._runtime.resolve_facts(scope, installation_id, operation_id)
        before = self._committed_scan(resolved, first_stream, max_pages)
        after = self._committed_scan(resolved, second_stream, max_pages)
        self._source.authorize(resolved)
        common = before.keys() & after.keys()
        changed = tuple(sorted(key for key in common if before[key] != after[key]))
        return OmieWindowReconciliation(
            len(common) - len(changed), tuple(sorted(after.keys() - before.keys())),
            tuple(sorted(before.keys() - after.keys())), changed,
        )

    def pull_next(
        self, scope: ExecutionScope, installation_id: str, stream: str,
        sequence: int, *, now: datetime, operation_id: str = "read-product",
    ) -> ErpPageReceipt | None:
        return self._coordinator.pull_next(
            scope, installation_id, operation_id, stream, sequence, now=now,
        )
