"""Bounded signed page pull through an explicitly composed sandbox transport."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Protocol

from kordena_fiscal.contingency.outbox import FiscalRetryPolicy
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


class ProviderBusy(Exception):
    """Only a read-only adapter can signal a retryable provider response."""

    def __init__(self, status: int, retry_after: int = 0) -> None:
        if (
            type(status) is not int or status not in {429, 500, 502, 503, 504}
            or type(retry_after) is not int or not 0 <= retry_after <= 86400
        ):
            raise ErpIngressError("Invalid provider retry metadata")
        self.retry_after = retry_after
        self.status = status
        super().__init__("ERP provider unavailable")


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
        return self._read_page(
            scope, installation_id, operation_id, stream, sequence, now=now, expected=None,
        )

    def _read_page(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        stream: str, sequence: int, *, now: datetime, expected: ResolvedErpConnector | None,
    ) -> ErpPageReceipt | None:
        if self._receipt_clock is not None and (now.tzinfo is None or now.utcoffset() is None):
            raise ErpIngressError("ERP pull start clock must be timezone-aware")
        resolved = self._runtime.resolve_facts(scope, installation_id, operation_id)
        if expected is not None and expected != resolved:
            raise ErpIngressError("ERP selection changed during retry")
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
        try:
            raw, signature = transport.fetch(request)
        except TimeoutError:
            if expected is None:
                raise
            raise ProviderBusy(504) from None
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

    def pull_resilient(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        stream: str, sequence: int, *, policy: FiscalRetryPolicy,
        wait: Callable[[float], None],
    ) -> ErpPageReceipt | None:
        """Retry one read only. Never retry a write, validation failure or uncertain commit."""
        clock = self._receipt_clock
        if clock is None or policy.max_attempts > 5 or policy.max_delay_seconds > 300:
            raise ErpIngressError("Bounded retry and receipt clock required")
        original = self._runtime.resolve_facts(scope, installation_id, operation_id)
        for attempt in range(1, policy.max_attempts + 1):
            try:
                return self._read_page(
                    scope, installation_id, operation_id, stream, sequence,
                    now=clock(), expected=original,
                )
            except ProviderBusy as busy:
                if attempt == policy.max_attempts or busy.retry_after > policy.max_delay_seconds:
                    raise
                delay = max(policy.delay_for_attempt(attempt), timedelta(seconds=busy.retry_after))
                until = clock() + delay
                wait(delay.total_seconds())
                if clock() < until:
                    raise ErpIngressError("ERP retry interval incomplete") from None
        raise ErpIngressError("ERP retry exhausted")
