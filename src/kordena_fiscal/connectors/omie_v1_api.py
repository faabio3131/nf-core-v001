"""Reviewed Omie JSON POST product codec; no HTTP dispatch or credential authority."""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, NoReturn

from kordena_fiscal.integrations.erp_contract import (
    MAX_SAFE_JSON_INTEGER,
    canonical_erp_json,
)

OMIE_PRODUCT_URL = "https://app.omie.com.br/api/v1/geral/produtos/"
_MAX_BODY = 1_048_576
_READ_CONTRACTS = {
    "read-product": (OMIE_PRODUCT_URL, "products.read", "ConsultarProduto", "codigo_produto"),
    "read-company": (
        "https://app.omie.com.br/api/v1/geral/empresas/",
        "companies.read", "ConsultarEmpresa", "codigo_empresa",
    ),
    "read-partner": (
        "https://app.omie.com.br/api/v1/geral/clientes/",
        "partners.read", "ConsultarCliente", "codigo_cliente_omie",
    ),
    "read-sale": (
        "https://app.omie.com.br/api/v1/produtos/pedido/",
        "sales.read", "ConsultarPedido", "codigo_pedido",
    ),
}
OMIE_READ_CALLS = frozenset(item[2] for item in _READ_CONTRACTS.values()) | {"ListarProdutos"}


def read_contract(operation: str) -> tuple[str, str, str, str] | None:
    return _READ_CONTRACTS.get(operation)



class OmieReadError(RuntimeError):
    """Redacted failure; never echo provider responses or credentials."""


def _reject_constant(_value: str) -> NoReturn:
    raise OmieReadError("Omie response requires review")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise OmieReadError("Omie response requires review")
        result[key] = value
    return result


def decode_omie_object(raw: bytes) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= _MAX_BODY:
        raise OmieReadError("Omie response requires review")
    try:
        value = json.loads(
            raw.decode("utf-8"), parse_float=Decimal, parse_constant=_reject_constant,
            object_pairs_hook=_unique_object,
        )
    except (ValueError, UnicodeError, RecursionError):
        raise OmieReadError("Omie response requires review") from None
    if not isinstance(value, dict) or any(
        key in value for key in ("faultcode", "faultstring", "omie_fail", "status")
    ):
        raise OmieReadError("Omie response requires review")
    return value


def product_id(value: object) -> int:
    if type(value) is not int or not 0 < value <= MAX_SAFE_JSON_INTEGER:
        raise OmieReadError("Omie product identity invalid")
    return value


def _credential(value: str) -> bool:
    return (
        isinstance(value, str) and 0 < len(value) <= 4096
        and all(33 <= ord(char) <= 126 for char in value)
    )


def decode_omie_app_pair(material: bytes) -> tuple[str, str]:
    """Closed vault payload for the body-authentication credential method."""
    if not isinstance(material, bytes) or len(material) > 65_536:
        raise OmieReadError("Omie credential shape invalid")
    value = decode_omie_object(material)
    if set(value) != {"app_key", "app_secret"}:
        raise OmieReadError("Omie credential shape invalid")
    app_key, app_secret = value["app_key"], value["app_secret"]
    if not _credential(app_key) or not _credential(app_secret):
        raise OmieReadError("Omie credential shape invalid")
    if not isinstance(app_key, str) or not isinstance(app_secret, str):
        raise OmieReadError("Omie credential shape invalid")
    return app_key, app_secret


def _body(
    call: str, param: dict[str, object], *, app_key: str, app_secret: str,
) -> bytes:
    # Only fixed callers below can select an operation. No transport is provided.
    if not _credential(app_key) or not _credential(app_secret):
        raise OmieReadError("Omie credential shape invalid")
    return canonical_erp_json({
        "call": call, "app_key": app_key, "app_secret": app_secret, "param": [param],
    })


def detail_request(identifier: int, *, app_key: str, app_secret: str) -> bytes:
    """Build only ConsultarProduto for a trusted, later composed credential port."""
    return _body(
        "ConsultarProduto", {"codigo_produto": product_id(identifier)},
        app_key=app_key, app_secret=app_secret,
    )


def record_request(
    operation: str, identifier: int, *, app_key: str, app_secret: str,
) -> bytes:
    contract = read_contract(operation)
    if contract is None:
        raise OmieReadError("Omie detail operation requires review")
    return _body(
        contract[2], {contract[3]: product_id(identifier)},
        app_key=app_key, app_secret=app_secret,
    )


def _page_bounds(page: int, limit: int) -> None:
    if (
        type(page) is not int or not 1 <= page <= 2_147_483_647
        or type(limit) is not int or not 1 <= limit <= 100
    ):
        raise OmieReadError("Omie page bounds invalid")


def list_request(page: int, limit: int, *, app_key: str, app_secret: str) -> bytes:
    """Full catalogue, not PDV-only or API-imported-only, ordered by provider ID."""
    _page_bounds(page, limit)
    return _body("ListarProdutos", {
        "pagina": page, "registros_por_pagina": limit, "apenas_importado_api": "N",
        "filtrar_apenas_omiepdv": "N", "ordem_decrescente": "N",
    }, app_key=app_key, app_secret=app_secret)


@dataclass(frozen=True, slots=True, repr=False)
class OmieProductPage:
    ids: tuple[int, ...]
    page: int
    total: int
    next_page: int | None


def parse_product_page(raw: bytes, *, page: int, limit: int) -> OmieProductPage:
    _page_bounds(page, limit)
    value = decode_omie_object(raw)
    rows = value.get("produto_servico_cadastro")
    if not isinstance(rows, list) or any(
        type(value.get(key)) is not int
        for key in ("pagina", "total_de_paginas", "registros", "total_de_registros")
    ):
        raise OmieReadError("Omie pagination metadata invalid")
    total, pages = value["total_de_registros"], value["total_de_paginas"]
    if not 0 <= total <= 2_147_483_647:
        raise OmieReadError("Omie pagination total invalid")
    expected_pages = (total + limit - 1) // limit
    offset = (page - 1) * limit
    if (
        value["pagina"] != page or value["registros"] != len(rows)
        or (pages != expected_pages and not (total == 0 and pages == 1))
        or (total == 0 and page != 1)
        or (total > 0 and page > expected_pages)
        or len(rows) != min(limit, max(0, total - offset))
    ):
        raise OmieReadError("Omie page is incomplete or inconsistent")
    ids = tuple(
        product_id(row.get("codigo_produto") if isinstance(row, dict) else None)
        for row in rows
    )
    if tuple(sorted(set(ids))) != ids:
        raise OmieReadError("Omie page product identities are ambiguous")
    return OmieProductPage(ids, page, total, page + 1 if page < pages else None)
