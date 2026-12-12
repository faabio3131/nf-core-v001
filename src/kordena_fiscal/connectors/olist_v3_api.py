"""Olist v3 fixed-origin wire adapter. No installation authority or live composition.

This low-level adapter accepts only an already-authorized token from its future
server-side composition. It does not enable a production route, webhook or write.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from http.client import HTTPException, HTTPSConnection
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

    @staticmethod
    def _get(path: str, token: str) -> bytes:
        if not safe_token(token):
            raise OlistApiError(None, retryable=False)
        connection = HTTPSConnection(_API_HOST, timeout=10)
        try:
            connection.request(
                "GET", _API_PREFIX + path,
                headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            )
            response = connection.getresponse()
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
