"""Bounded signed page pull through an explicitly composed sandbox transport."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from kordena_fiscal.domain import ExecutionScope
from kordena_fiscal.integrations.erp_ingress import (
    ErpDurableIngress,
    ErpIngressError,
    ErpPageReceipt,
    ErpPageRequest,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ResolvedErpConnector,
)
from kordena_fiscal.security.s2s import WebhookSignature


class ErpPullTransport(Protocol):
    """Return a signed, contract-bound page. No caller URL or raw credentials."""

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]: ...


class ErpPullTransportAuthority(Protocol):
    def transport(self, resolved: ResolvedErpConnector) -> ErpPullTransport | None: ...


class ErpPullCoordinator:
    """One bounded page per invocation; resume strictly from committed cursor.

    A real REST/SOAP/GraphQL/file transport must later be explicitly declared,
    egress-authorized and separately homologated. The only executable runtime
    currently resolves an in-process sandbox manifest.
    """

    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress,
        transports: ErpPullTransportAuthority, *,
        receipt_clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._runtime = runtime
        self._ingress = ingress
        self._transports = transports
        self._receipt_clock = receipt_clock

    def pull_next(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        stream: str, sequence: int, *, now: datetime,
    ) -> ErpPageReceipt | None:
        if self._receipt_clock is not None and (now.tzinfo is None or now.utcoffset() is None):
            raise ErpIngressError("ERP pull start clock must be timezone-aware")
        resolved = self._runtime.resolve_facts(scope, installation_id, operation_id)
        request = self._ingress.next_page_request(
            scope, installation_id, operation_id, stream, sequence,
        )
        if request is None:
            return None
        transport = self._transports.transport(resolved)
        if transport is None:
            raise ErpIngressError("ERP pull transport is not declared")
        if self._runtime.resolve_facts(scope, installation_id, operation_id) != resolved:
            raise ErpIngressError("ERP installation changed before pull")
        raw, signature = transport.fetch(request)
        if self._runtime.resolve_facts(scope, installation_id, operation_id) != resolved:
            raise ErpIngressError("ERP installation changed after pull")
        received_at = now
        if self._receipt_clock is not None:
            # A bounded collection can outlast the signature's future-skew
            # allowance. Verify against trusted receipt time, not start time.
            received_at = self._receipt_clock()
            if (
                received_at.tzinfo is None or received_at.utcoffset() is None
                or received_at < now
            ):
                raise ErpIngressError("ERP pull receipt clock invalid or regressed")
        return self._ingress.receive_page(
            scope, installation_id, operation_id, raw, signature, now=received_at,
            expected_request=request, expected_resolution=resolved,
        )
