"""Olist v3 fixed-origin wire adapter. No installation authority or live composition.

This low-level adapter accepts only an already-authorized token from its future
server-side composition. It does not enable a production route, webhook or write.
"""
from __future__ import annotations

import json
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from functools import partial
from http.client import HTTPException, HTTPResponse, HTTPSConnection
from math import isfinite
from threading import Lock
from time import monotonic
from typing import Any, NoReturn
from urllib.parse import urlencode

from kordena_fiscal.connectors.erp_pme import ConnectorValidationError, _document

_API_HOST = "api.tiny.com.br"
_API_PREFIX = "/public-api/v3"
_RESOURCES = {"order": "pedidos", "contact": "contatos", "product": "produtos"}
_MAX_BODY = 2_097_152


class OlistApiError(RuntimeError):
    """Redacted provider failure; never include remote payload or credentials."""

    def __init__(self, status: int | None, *, retryable: bool) -> None:
        super().__init__("Olist API unavailable or response invalid")
        self.status = status
        self.retryable = retryable


class _AccountReadWindow:
    def __init__(self) -> None:
        self.lock = Lock()
        self.attempts: deque[float] = deque()
        self.blocked_until = 0.0
        self.last = 0.0


class OlistSandboxAccountReadBudget:
    """Shared process-local GET budget, keyed by independently verified account.

    A configured ceiling is an internal safety cap, not the provider's plan.
    Serialize calls for the same account, consume attempts even on errors,
    and respect provider exhaustion and reset seconds. No automatic retry.
    This is not a distributed production quota authority.
    """

    def __init__(
        self, *, max_requests: int, clock: Callable[[], float] = monotonic,
    ) -> None:
        if type(max_requests) is not int or not 1 <= max_requests <= 10_000:
            raise OlistApiError(None, retryable=False)
        self._maximum = max_requests
        self._clock = clock
        self._windows: dict[str, _AccountReadWindow] = {}
        self._lock = Lock()

    def _now(self, window: _AccountReadWindow) -> float:
        now = self._clock()
        if not isfinite(now) or now < window.last:
            raise OlistApiError(None, retryable=False)
        window.last = now
        return now

    def _window(self, account: str) -> _AccountReadWindow:
        if not isinstance(account, str) or not account or len(account) > 256:
            raise OlistApiError(None, retryable=False)
        with self._lock:
            existing = self._windows.get(account)
            if existing is not None:
                return existing
            if len(self._windows) >= 4096:
                raise OlistApiError(None, retryable=False)
            window = _AccountReadWindow()
            self._windows[account] = window
            return window

    def _observe(self, window: _AccountReadWindow, response: HTTPResponse) -> None:
        now = self._now(window)
        names = ("x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset")
        values: dict[str, int] = {}
        valid = True
        for name, value in response.getheaders():
            key = name.lower()
            if key not in names:
                continue
            if (
                key in values or not value.isascii() or not value.isdecimal()
                or len(value) > 9
            ):
                valid = False
                break
            values[key] = int(value)
        if valid and set(values) == set(names):
            limit, remaining, reset = (values[key] for key in names)
            valid = limit > 0 and 0 <= remaining <= limit and 0 <= reset <= 60
        if not valid or set(values) != set(names):
            window.blocked_until = now + 60
            if response.status == 200:
                raise OlistApiError(200, retryable=False)
            return
        if response.status == 429 or values[names[1]] == 0:
            window.blocked_until = now + max(1, values[names[2]])

    def run(
        self, account: str,
        send: Callable[[Callable[[HTTPResponse], None]], bytes],
    ) -> bytes:
        window = self._window(account)
        with window.lock:
            now = self._now(window)
            while window.attempts and window.attempts[0] <= now - 60:
                window.attempts.popleft()
            if now < window.blocked_until or len(window.attempts) >= self._maximum:
                raise OlistApiError(429, retryable=True)
            window.attempts.append(now)
            try:
                return send(partial(self._observe, window))
            except OlistApiError as error:
                if error.status is None:
                    window.blocked_until = self._now(window) + 60
                raise


def _reject_constant(_value: str) -> NoReturn:
    raise OlistApiError(200, retryable=False)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise OlistApiError(200, retryable=False)
        result[key] = value
    return result


def decode_olist_object(raw: bytes) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= _MAX_BODY:
        raise OlistApiError(200, retryable=False)
    try:
        value = json.loads(
            raw, parse_float=Decimal, parse_constant=_reject_constant,
            object_pairs_hook=_unique_object,
        )
    except (ValueError, UnicodeError, RecursionError):
        raise OlistApiError(200, retryable=False) from None
    if not isinstance(value, dict):
        raise OlistApiError(200, retryable=False)
    return value


def safe_token(value: str) -> bool:
    return (
        isinstance(value, str) and 0 < len(value) <= 8192
        and all(33 <= ord(char) <= 126 for char in value)
    )


def positive_id(value: object) -> int:
    if type(value) is not int or not 0 < value <= 9_007_199_254_740_991:
        raise OlistApiError(200, retryable=False)
    return value


def _resource(kind: str) -> str:
    resource = _RESOURCES.get(kind)
    if resource is None:
        raise OlistApiError(None, retryable=False)
    return resource


@dataclass(frozen=True, slots=True, repr=False)
class OlistPage:
    raw: bytes
    ids: tuple[int, ...]
    offset: int
    total: int
    next_offset: int | None


def parse_page(raw: bytes, *, limit: int, offset: int) -> OlistPage:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise OlistApiError(None, retryable=False)
    if type(offset) is not int or not 0 <= offset <= 2_147_483_647:
        raise OlistApiError(None, retryable=False)
    value = decode_olist_object(raw)
    rows, page = value.get("itens"), value.get("paginacao")
    if not isinstance(rows, list) or not isinstance(page, dict):
        raise OlistApiError(200, retryable=False)
    if any(type(page.get(key)) is not int for key in ("limit", "offset", "total")):
        raise OlistApiError(200, retryable=False)
    total = page["total"]
    if (
        page["limit"] != limit or page["offset"] != offset
        or not 0 <= total <= 2_147_483_647
        or len(rows) > limit or offset > total or offset + len(rows) > total
        or (offset + len(rows) < total and len(rows) != limit)
    ):
        raise OlistApiError(200, retryable=False)
    ids = tuple(
        positive_id(row.get("id") if isinstance(row, dict) else None) for row in rows
    )
    if len(set(ids)) != len(ids):
        raise OlistApiError(200, retryable=False)
    next_offset = offset + len(ids) if offset + len(ids) < total else None
    return OlistPage(raw, ids, offset, total, next_offset)


class OlistV3ReadClient:
    """Only seven documented read operations; caller cannot supply a URL."""

    def __init__(
        self, *, connection_factory: Callable[..., HTTPSConnection] | None = None,
        budget: OlistSandboxAccountReadBudget | None = None, account_id: str | None = None,
        before_send: Callable[[], None] | None = None,
    ) -> None:
        if (budget is None) != (account_id is None):
            raise OlistApiError(None, retryable=False)
        self._connection_factory = connection_factory
        self._budget = budget
        self._account_id = account_id
        self._before_send = before_send

    def _get(self, path: str, token: str) -> bytes:
        if not safe_token(token):
            raise OlistApiError(None, retryable=False)
        if self._budget is not None and self._account_id is not None:
            return self._budget.run(self._account_id, partial(self._send, path, token))
        return self._send(path, token)

    def _send(
        self, path: str, token: str, observe: Callable[[HTTPResponse], None] | None = None,
    ) -> bytes:
        if self._before_send is not None:
            self._before_send()
        try:
            connection = (self._connection_factory or HTTPSConnection)(_API_HOST, timeout=10)
        except (OSError, HTTPException):
            raise OlistApiError(None, retryable=True) from None
        try:
            connection.request(
                "GET", _API_PREFIX + path,
                headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            )
            response = connection.getresponse()
            if observe is not None:
                observe(response)
            if response.status != 200:
                raise OlistApiError(
                    response.status,
                    retryable=response.status == 429 or 500 <= response.status <= 599,
                )
            raw = response.read(_MAX_BODY + 1)
        except (OSError, HTTPException):
            raise OlistApiError(None, retryable=True) from None
        finally:
            connection.close()
        decode_olist_object(raw)
        return raw

    def company(self, token: str, *, expected_cnpj: str) -> bytes:
        raw = self._get("/info", token)
        try:
            cnpj = _document(decode_olist_object(raw).get("cpfCnpj"))
            if len(cnpj) != 14 or cnpj != expected_cnpj:
                raise ConnectorValidationError("company mismatch")
        except ConnectorValidationError:
            raise OlistApiError(200, retryable=False) from None
        return raw

    def detail(self, kind: str, record_id: int, token: str) -> bytes:
        record_id = positive_id(record_id)
        raw = self._get(f"/{_resource(kind)}/{record_id}", token)
        if positive_id(decode_olist_object(raw).get("id")) != record_id:
            raise OlistApiError(200, retryable=False)
        return raw

    def page(self, kind: str, token: str, *, limit: int, offset: int) -> OlistPage:
        if type(limit) is not int or not 1 <= limit <= 100:
            raise OlistApiError(None, retryable=False)
        if type(offset) is not int or not 0 <= offset <= 2_147_483_647:
            raise OlistApiError(None, retryable=False)
        query = urlencode({"limit": limit, "offset": offset})
        raw = self._get(f"/{_resource(kind)}?{query}", token)
        return parse_page(raw, limit=limit, offset=offset)
