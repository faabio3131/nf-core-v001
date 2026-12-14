"""Omie catalogue scan through ERP-06 and the common durable capture."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from datetime import datetime

from kordena_fiscal.connectors.omie_v1_api import decode_omie_object, parse_product_page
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
from kordena_fiscal.integrations.omie_authenticated_source import OmieAuthenticatedCatalogue
from kordena_fiscal.integrations.omie_v1 import (
    OMIE_KEY,
    OMIE_SANDBOX_SHA256,
    OmieReviewRequired,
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


class OmieSandboxPull:
    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress,
        source: OmieAuthenticatedCatalogue, factory: FiscalUnitOfWorkFactory,
        security: WebhookSecurity, clock: Callable[[], datetime], *,
        limit: int = 20, enabled: bool = False, runtime_environment: str,
    ) -> None:
        if (
            enabled is not True or runtime_environment not in {"test", "development"}
            or type(limit) is not int or not 1 <= limit <= MAX_PAGE_RECORDS
        ):
            raise OmieReviewRequired("Omie pull disabled or invalid")
        self._runtime = runtime
        self._factory = factory
        self._source = source
        self._security = security
        self._clock = clock
        self._limit = limit
        self._coordinator = ErpPullCoordinator(runtime, ingress, self, receipt_clock=clock)

    def transport(self, resolved: ResolvedErpConnector) -> ErpPullTransport | None:
        if (
            resolved.descriptor.key != OMIE_KEY
            or resolved.descriptor.manifest_sha256 != OMIE_SANDBOX_SHA256
            or resolved.selection.binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or resolved.operation.operation_id != "read-product"
        ):
            return None
        self._source.authorize(resolved)
        return ErpCapturedPageTransport(
            resolved, self._runtime, self._factory,
            OmieCataloguePageTransport(
                resolved, self._source, self._security, self._clock, limit=self._limit,
            ),
            self._security, self._clock, limit=self._limit,
            decode_object=decode_omie_object, error_type=OmieReviewRequired,
        )

    def pull_next(
        self, scope: ExecutionScope, installation_id: str, stream: str,
        sequence: int, *, now: datetime,
    ) -> ErpPageReceipt | None:
        return self._coordinator.pull_next(
            scope, installation_id, "read-product", stream, sequence, now=now,
        )
