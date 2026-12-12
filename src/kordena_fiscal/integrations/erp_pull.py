"""Bounded signed page pull through an explicitly composed sandbox transport."""

from __future__ import annotations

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
        transports: ErpPullTransportAuthority,
    ) -> None:
        self._runtime = runtime
        self._ingress = ingress
        self._transports = transports

    def pull_next(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        stream: str, sequence: int, *, now: datetime,
    ) -> ErpPageReceipt | None:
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
        return self._ingress.receive_page(
            scope, installation_id, operation_id, raw, signature, now=now,
            expected_request=request, expected_resolution=resolved,
        )
