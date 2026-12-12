"""Deterministic in-process transport for connector certification.

This adapter has no network client, secret store, fiscal dispatch, or durable
provider state. Only a resolved sandbox operation can obtain a transport.
The existing runtime, ingress, signature verifier and UoW remain authoritative.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from types import MappingProxyType

from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import MAX_ENVELOPE_BYTES
from kordena_fiscal.integrations.erp_ingress import ErpPageRequest
from kordena_fiscal.integrations.erp_pull import ErpPullTransport
from kordena_fiscal.integrations.erp_registry import ResolvedErpConnector, ErpRegistryError
from kordena_fiscal.security.s2s import WebhookSecurity, WebhookSignature

MAX_FIXTURE_PAGES = 100
MAX_FIXTURE_BYTES = 16 * MAX_ENVELOPE_BYTES


class FixturePullTransport:
    """Replay exact fixture bytes, sign at delivery and optionally fail once.

    Explicitly bound to one selected installation/version/configuration and
    operation. Fixture authoring does not establish those authorities.
    """

    def __init__(
        self,
        resolved: ResolvedErpConnector,
        pages: Mapping[ErpPageRequest, bytes],
        security: WebhookSecurity,
        clock: Callable[[], datetime],
        *,
        fail_once: frozenset[ErpPageRequest] = frozenset(),
    ) -> None:
        if (
            resolved.selection.binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or not resolved.selection.active
            or resolved.descriptor.engine != "canonical_facts_sandbox"
            or resolved.operation.capability != "facts.validation"
            or resolved.operation.protocol != "in_process"
            or resolved.operation.delivery_mode not in {"api", "batch"}
            or resolved.operation.operation_id not in resolved.selection.enabled_operations
        ):
            raise ErpRegistryError("ERP SDK fixture transport requires a sandbox pull operation")
        if (
            not 0 < len(pages) <= MAX_FIXTURE_PAGES
            or any(not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ENVELOPE_BYTES
                   for raw in pages.values())
            or sum(len(raw) for raw in pages.values()) > MAX_FIXTURE_BYTES
            or not fail_once.issubset(pages)
        ):
            raise ErpRegistryError("ERP SDK fixture page bounds are invalid")
        self._resolved = resolved
        self._pages: Mapping[ErpPageRequest, bytes] = MappingProxyType(dict(pages))
        self._security = security
        self._clock = clock
        self._pending_failures = set(fail_once)
        self._attempts: dict[ErpPageRequest, int] = {}

    def transport(self, resolved: ResolvedErpConnector) -> ErpPullTransport | None:
        return self if resolved == self._resolved else None

    def attempts(self, request: ErpPageRequest) -> int:
        return self._attempts.get(request, 0)

    def fetch(self, request: ErpPageRequest) -> tuple[bytes, WebhookSignature]:
        raw = self._pages.get(request)
        if raw is None:
            raise ErpRegistryError("ERP SDK fixture does not declare this page")
        self._attempts[request] = self.attempts(request) + 1
        if request in self._pending_failures:
            self._pending_failures.remove(request)
            raise TimeoutError("ERP SDK simulated transport timeout")
        return raw, self._security.sign(raw, now=self._clock())
