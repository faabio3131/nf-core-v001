"""Opt-in Omie catalogue pull; independent proof and injected pinned connection."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import date, datetime
from http.client import HTTPSConnection
from math import isfinite
from threading import Lock
from time import monotonic
from typing import Protocol
from urllib.parse import urlsplit

from kordena_fiscal.connectors.omie_v1_api import (
    OMIE_READ_CALLS,
    OmieReadError,
    decode_omie_object,
    parse_product_page,
    product_id,
    read_contract,
)
from kordena_fiscal.control_plane.webhook_policy import ApprovedWebhookConnection
from kordena_fiscal.domain import FiscalEnvironment, HostScope
from kordena_fiscal.integrations.erp_contract import canonical_erp_json
from kordena_fiscal.integrations.erp_credentials import (
    ErpCredentialGateway,
    ErpCredentialMethod,
    ErpPreparedCredential,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ResolvedErpConnector,
)
from kordena_fiscal.integrations.omie_v1 import OMIE_KEY, OMIE_SANDBOX_SHA256, OmieReviewRequired
from kordena_fiscal.security.s2s import AuthenticatedCaller

_MAX_BODY = 1_048_576


class OmieDispatchError(OmieReadError):
    def __init__(self, status: int | None) -> None:
        self.status = status
        super().__init__("Omie read unavailable; review or wait for governed retry")


class _AppWindow:
    def __init__(self) -> None:
        self.day: deque[float] = deque()
        self.methods: dict[str, deque[float]] = {}
        self.queries: dict[str, float] = {}
        self.blocked_until = 0.0
        self.disabled = False


class OmieSandboxReadBudget:
    """Conservative process-local budget shared by all installations.

    Global cap models one egress IP; per-app caps use ephemeral keyed
    digests, never tenant IDs or raw secrets. Serial dispatch is stricter
    than the documented concurrent limit. No proof of actual plan,
    multi-process quota, or provider availability.
    """

    def __init__(
        self, *, max_per_minute: int = 60, max_per_day: int = 100,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if (
            type(max_per_minute) is not int or not 1 <= max_per_minute <= 60
            or type(max_per_day) is not int or not 1 <= max_per_day <= 500
        ):
            raise OmieDispatchError(None)
        self._minute = max_per_minute
        self._day = max_per_day
        self._clock = clock
        self._last = 0.0
        self._key = secrets.token_bytes(32)
        self._lock = Lock()
        self._global: deque[float] = deque()
        self._apps: dict[str, _AppWindow] = {}

    @staticmethod
    def _prune(entries: deque[float], cutoff: float) -> None:
        while entries and entries[0] <= cutoff:
            entries.popleft()

    def _now(self) -> float:
        now = self._clock()
        if not isfinite(now) or now < self._last:
            raise OmieDispatchError(None)
        self._last = now
        return now

    def run(self, body: bytes, send: Callable[[], bytes]) -> bytes:
        value = decode_omie_object(body)
        app, call, param = value.get("app_key"), value.get("call"), value.get("param")
        if (
            not isinstance(app, str) or not isinstance(call, str)
            or call not in OMIE_READ_CALLS
            or not isinstance(param, list)
        ):
            raise OmieDispatchError(None)
        key = hmac.new(self._key, app.encode(), hashlib.sha256).hexdigest()
        query = hashlib.sha256(canonical_erp_json([call, param])).hexdigest()
        with self._lock:
            now = self._now()
            if key not in self._apps:
                if len(self._apps) >= 4096:
                    raise OmieDispatchError(None)
                self._apps[key] = _AppWindow()
            window = self._apps[key]
            minute = window.methods.setdefault(call, deque())
            self._prune(self._global, now - 60)
            self._prune(minute, now - 60)
            self._prune(window.day, now - 86_400)
            window.queries = {
                q: when for q, when in window.queries.items() if when > now - 60
            }
            if window.disabled:
                raise OmieDispatchError(406)
            if (
                now < window.blocked_until or len(self._global) >= 960
                or len(minute) >= self._minute or len(window.day) >= self._day
                or query in window.queries
            ):
                raise OmieDispatchError(429)
            self._global.append(now)
            minute.append(now)
            window.day.append(now)
            window.queries[query] = now
            try:
                return send()
            except OmieDispatchError as error:
                if error.status in {204, 406}:
                    window.disabled = True
                else:
                    window.blocked_until = self._now() + (1800 if error.status == 425 else 60)
                raise


@dataclass(frozen=True, slots=True)
class OmieIdentityProof:
    account_id: str
    company_id: str
    branch_id: str
    selection_revision: int
    credential_revision: int
    credential_version: str


class OmieIdentityAuthority(Protocol):
    def current(
        self, selection: ErpInstallationSelection, now: datetime,
    ) -> OmieIdentityProof | None: ...


@dataclass(frozen=True, slots=True, repr=False)
class OmieCollectedProduct:
    identifier: int
    raw: bytes
    captured_at: datetime
    observed_at: datetime


class OmieAuthenticatedCatalogue:
    """Fixed POST endpoint. No default connection, redirect or live wiring."""

    def __init__(
        self, runtime: ErpConnectorRuntime, gateway: ErpCredentialGateway,
        identity: OmieIdentityAuthority, budget: OmieSandboxReadBudget,
        caller: AuthenticatedCaller, host: HostScope, clock: Callable[[], datetime], *,
        connection_factory: Callable[[ApprovedWebhookConnection, float], HTTPSConnection],
        runtime_environment: str, enabled: bool = False,
    ) -> None:
        self._runtime = runtime
        self._gateway = gateway
        self._identity = identity
        self._budget = budget
        self._caller = caller
        self._host = host
        self._clock = clock
        self._factory = connection_factory
        self._enabled = enabled is True and runtime_environment in {"test", "development"}

    def _now(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise OmieReviewRequired("Omie clock invalid")
        return now

    def _check(self, resolved: ResolvedErpConnector) -> OmieIdentityProof:
        selected = resolved.selection
        binding = selected.binding
        if (
            not self._enabled or resolved.descriptor.key != OMIE_KEY
            or resolved.descriptor.manifest_sha256 != OMIE_SANDBOX_SHA256
            or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or read_contract(resolved.operation.operation_id) is None
            or self._runtime.resolve_facts(
                binding.scope, binding.installation_id, resolved.operation.operation_id,
            ) != resolved
        ):
            raise OmieReviewRequired("Omie source authorization changed")
        proof = self._identity.current(selected, self._now())
        if not isinstance(proof, OmieIdentityProof) or (
            proof.account_id, proof.company_id, proof.branch_id, proof.selection_revision,
        ) != (
            binding.external_account_id, binding.external_company_id,
            binding.external_branch_id, selected.configuration_revision,
        ):
            raise OmieReviewRequired("Omie independent identity proof unavailable")
        return proof

    def _assert_prepared(
        self, resolved: ResolvedErpConnector, proof: OmieIdentityProof,
        prepared: ErpPreparedCredential,
    ) -> None:
        if (
            prepared.method is not ErpCredentialMethod.OMIE_APP_PAIR
            or prepared.secret_revision != proof.credential_revision
            or prepared.canonical_version != proof.credential_version
            or prepared.selection != resolved.selection
            or self._check(resolved) != proof
        ):
            raise OmieReviewRequired("Omie proof or credential revision changed")
        prepared.assert_current()

    def authorize(self, resolved: ResolvedErpConnector) -> None:
        """Even reuse of a previously captured page requires current authority."""
        proof = self._check(resolved)
        binding = resolved.selection.binding
        with self._gateway.prepare(
            caller=self._caller, host_scope=self._host,
            correlation_id=binding.scope.correlation_id,
            installation_id=binding.installation_id, operation_id=resolved.operation.operation_id,
        ) as prepared:
            self._assert_prepared(resolved, proof, prepared)

    def _post(self, operation: str, target: ApprovedWebhookConnection, body: bytes) -> bytes:
        contract = read_contract(operation)
        if (
            contract is None or target.canonical_url != contract[0]
            or target.hostname != "app.omie.com.br"
            or target.path != urlsplit(contract[0]).path
        ):
            raise OmieDispatchError(None)
        connection = None
        try:
            connection = self._factory(target, 10)
            connection.request(
                "POST", target.path, body=body,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
            )
            response = connection.getresponse()
            if response.status != 200:
                raise OmieDispatchError(response.status)
            raw = response.read(_MAX_BODY + 1)
            decode_omie_object(raw)
            return raw
        except OmieDispatchError:
            raise
        except Exception:
            raise OmieDispatchError(None) from None
        finally:
            if connection is not None:
                with suppress(Exception):
                    connection.close()

    def _read(
        self, resolved: ResolvedErpConnector, *, page: int, limit: int,
        identifier: int | None = None,
        receipts: tuple[date, date, int] | None = None,
        changes: tuple[date, date] | None = None,
    ) -> bytes:
        proof = self._check(resolved)
        binding = resolved.selection.binding
        with self._gateway.prepare(
            caller=self._caller, host_scope=self._host,
            correlation_id=binding.scope.correlation_id,
            installation_id=binding.installation_id, operation_id=resolved.operation.operation_id,
        ) as prepared:
            self._assert_prepared(resolved, proof, prepared)
            operation = resolved.operation.operation_id
            if changes is not None:
                if (
                    operation not in {"read-partner", "read-sale"}
                    or identifier is not None or receipts is not None
                ):
                    raise OmieReviewRequired("Omie change operation differs")
                context = prepared.omie_change_page_body(operation, *changes, page, limit)
            elif receipts is not None:
                if operation != "read-payment" or identifier is not None:
                    raise OmieReviewRequired("Omie receipt operation differs")
                context = prepared.omie_receipt_page_body(*receipts, limit)
            elif identifier is not None:
                context = prepared.omie_record_body(operation, identifier)
            elif operation == "read-product":
                context = prepared.omie_product_page_body(page, limit)
            else:
                raise OmieReviewRequired("Omie page operation differs")
            with context as body:
                def send() -> bytes:
                    self._assert_prepared(resolved, proof, prepared)
                    return self._post(operation, prepared.connection, body.reveal())

                raw = self._budget.run(body.reveal(), send)
            self._assert_prepared(resolved, proof, prepared)
        return raw

    def read_detail(self, resolved: ResolvedErpConnector, identifier: int) -> bytes:
        return self._read(resolved, page=1, limit=1, identifier=identifier)

    def read_receipts(
        self, resolved: ResolvedErpConnector, *, start: date, end: date, cursor: int, limit: int,
    ) -> bytes:
        return self._read(resolved, page=1, limit=limit, receipts=(start, end, cursor))

    def read_changes(
        self, resolved: ResolvedErpConnector, *, start: date, end: date, page: int, limit: int,
    ) -> bytes:
        return self._read(resolved, page=page, limit=limit, changes=(start, end))

    def collect(
        self, resolved: ResolvedErpConnector, *, page: int, limit: int,
    ) -> tuple[bytes, tuple[OmieCollectedProduct, ...]]:
        if resolved.operation.operation_id != "read-product":
            raise OmieReviewRequired("Omie catalogue operation differs")
        proof = self._check(resolved)
        raw = self._read(resolved, page=page, limit=limit)
        parsed = parse_product_page(raw, page=page, limit=limit)
        records = []
        for identifier in parsed.ids:
            detail = self._read(resolved, page=page, limit=limit, identifier=identifier)
            if product_id(decode_omie_object(detail).get("codigo_produto")) != identifier:
                raise OmieReviewRequired("Omie detail differs from page")
            now = self._now()
            records.append(OmieCollectedProduct(identifier, detail, now, now))
        if self._check(resolved) != proof:
            raise OmieReviewRequired("Omie proof changed during collection")
        return raw, tuple(records)
