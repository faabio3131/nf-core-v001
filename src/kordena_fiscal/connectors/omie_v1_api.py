"""Reviewed Omie JSON POST product codec; no HTTP dispatch or credential authority."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, localcontext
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
    "read-payment": (
        "https://app.omie.com.br/api/v1/financas/contareceber/",
        "payments.read", "ListarRecebimentosRealizados", "",
    ),
}
_CHANGE_CALLS = {
    "read-partner": ("ListarClientes", "clientes_cadastro"),
    "read-sale": ("ListarPedidos", "pedido_venda_produto"),
}
OMIE_READ_CALLS = (
    frozenset(item[2] for item in _READ_CONTRACTS.values())
    | frozenset(item[0] for item in _CHANGE_CALLS.values())
    | {"ListarProdutos"}
)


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
    if contract is None or not contract[3]:
        raise OmieReadError("Omie detail operation requires review")
    return _body(
        contract[2], {contract[3]: product_id(identifier)},
        app_key=app_key, app_secret=app_secret,
    )


def change_request(
    operation: str, start: date, end: date, page: int, limit: int, *,
    app_key: str, app_secret: str,
) -> bytes:
    """Bounded inclusive inclusion/alteration window, never filter only API imports."""
    _receipt_bounds(start, end, 0, limit)
    _page_bounds(page, limit)
    contract = _CHANGE_CALLS.get(operation)
    if contract is None:
        raise OmieReadError("Omie change operation invalid")
    return _body(contract[0], {
        "pagina": page, "registros_por_pagina": limit, "apenas_importado_api": "N",
        "filtrar_por_data_de": start.strftime("%d/%m/%Y"),
        "filtrar_por_data_ate": end.strftime("%d/%m/%Y"),
        "filtrar_apenas_inclusao": "N", "filtrar_apenas_alteracao": "N",
    }, app_key=app_key, app_secret=app_secret)


def _receipt_bounds(start: date, end: date, cursor: int, limit: int) -> None:
    if (
        type(start) is not date or type(end) is not date
        or not 0 <= (end - start).days <= 30
        or type(cursor) is not int or not 0 <= cursor <= MAX_SAFE_JSON_INTEGER
        or type(limit) is not int or not 1 <= limit <= 100
    ):
        raise OmieReadError("Omie receipt window or cursor invalid")


def receipt_request(
    start: date, end: date, cursor: int, limit: int, *, app_key: str, app_secret: str,
) -> bytes:
    _receipt_bounds(start, end, cursor, limit)
    return _body("ListarRecebimentosRealizados", {
        "data_de": start.strftime("%d/%m/%Y"), "data_ate": end.strftime("%d/%m/%Y"),
        "ultimo_codigo_baixa": cursor, "registros_por_pagina": limit,
    }, app_key=app_key, app_secret=app_secret)


def _receipt_amount(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise OmieReadError("Omie receipt amount invalid")
    amount = Decimal(value)
    if not amount.is_finite() or not 0 <= amount <= Decimal("9999999999.99"):
        raise OmieReadError("Omie receipt amount invalid")
    with localcontext() as context:
        context.prec = 60
        scaled = amount * 100
        if scaled != scaled.to_integral_value():
            raise OmieReadError("Omie receipt precision invalid")
    return amount


@dataclass(frozen=True, slots=True, repr=False)
class OmieReceiptPage:
    rows: tuple[tuple[int, bytes], ...]
    next_cursor: int | None


def _raw_receipt_rows(raw: bytes) -> tuple[bytes, ...]:
    """Extract exact JSON row bytes only after strict full-page decoding."""
    source = raw.decode("utf-8")
    decoder = json.JSONDecoder(parse_float=Decimal)

    def skip(index: int) -> int:
        while index < len(source) and source[index] in " \t\r\n":
            index += 1
        return index

    index = skip(0) + 1
    while index < len(source):
        key, index = decoder.raw_decode(source, skip(index))
        index = skip(skip(index) + 1)
        if key == "dados":
            index = skip(index + 1)
            rows: list[bytes] = []
            while source[index] != "]":
                start = index
                _, index = decoder.raw_decode(source, index)
                rows.append(source[start:index].encode("utf-8"))
                index = skip(index)
                if source[index] == ",":
                    index = skip(index + 1)
                else:
                    break
            return tuple(rows)
        _, index = decoder.raw_decode(source, index)
        index = skip(index)
        if source[index] != ",":
            break
        index = skip(index + 1)
    raise OmieReadError("Omie receipt rows unavailable")


def parse_receipt_page(
    raw: bytes, *, start: date, end: date, cursor: int, limit: int,
) -> OmieReceiptPage:
    _receipt_bounds(start, end, cursor, limit)
    value = decode_omie_object(raw)
    rows, quantity, next_cursor = (
        value.get("dados"), value.get("quantidade"), value.get("proximo_codigo_baixa"),
    )
    if (
        value.get("success") is not True or not isinstance(rows, list)
        or type(quantity) is not int or quantity != len(rows) or quantity > limit
        or type(next_cursor) is not int or not 0 <= next_cursor <= MAX_SAFE_JSON_INTEGER
        or (next_cursor != 0 and (not rows or next_cursor == cursor))
    ):
        raise OmieReadError("Omie receipt page metadata invalid")
    ids: list[int] = []
    amounts: list[Decimal] = []
    try:
        for row in rows:
            if not isinstance(row, dict):
                raise OmieReadError("Omie receipt row invalid")
            identifier = product_id(row.get("codigo_baixa"))
            instant = row.get("data_baixa")
            if not isinstance(instant, str):
                raise OmieReadError("Omie receipt date invalid")
            day = datetime.strptime(instant, "%d/%m/%Y").date()
            if not start <= day <= end or day.strftime("%d/%m/%Y") != instant:
                raise OmieReadError("Omie receipt outside requested period")
            ids.append(identifier)
            amounts.append(_receipt_amount(row.get("valor")))
        with localcontext() as context:
            context.prec = 60
            if sum(amounts, Decimal(0)) != _receipt_amount(value.get("valor_total")):
                raise OmieReadError("Omie receipt page amount differs")
        slices = _raw_receipt_rows(raw)
        if len(set(ids)) != len(ids) or len(slices) != len(ids):
            raise OmieReadError("Omie receipt identities ambiguous")
        return OmieReceiptPage(tuple(zip(ids, slices, strict=True)), next_cursor or None)
    except (ValueError, TypeError, IndexError, InvalidOperation, RecursionError):
        raise OmieReadError("Omie receipt page requires review") from None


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


def _page_metadata(
    value: dict[str, Any], rows: object, *, page: int, limit: int,
) -> tuple[list[Any], int, int | None]:
    _page_bounds(page, limit)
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
    return rows, total, page + 1 if page < pages else None


def _ordered_ids(ids: tuple[int, ...]) -> tuple[int, ...]:
    if tuple(sorted(set(ids))) != ids:
        raise OmieReadError("Omie page identities are ambiguous")
    return ids


def parse_product_page(raw: bytes, *, page: int, limit: int) -> OmieProductPage:
    value = decode_omie_object(raw)
    rows, total, next_page = _page_metadata(
        value, value.get("produto_servico_cadastro"), page=page, limit=limit,
    )
    ids = _ordered_ids(tuple(
        product_id(row.get("codigo_produto") if isinstance(row, dict) else None)
        for row in rows
    ))
    return OmieProductPage(ids, page, total, next_page)


def _change_identity(
    value: dict[str, Any], operation: str, start: date, end: date,
) -> int:
    if operation == "read-partner":
        identifier = product_id(value.get("codigo_cliente_omie"))
        info = value.get("info")
    elif operation == "read-sale":
        header = value.get("cabecalho")
        if not isinstance(header, dict):
            raise OmieReadError("Omie sale identity missing")
        identifier = product_id(header.get("codigo_pedido"))
        info = value.get("infoCadastro")
    else:
        raise OmieReadError("Omie change operation invalid")
    if not isinstance(info, dict):
        raise OmieReadError("Omie change dates missing")
    dates: list[date] = []
    for field in ("dInc", "dAlt"):
        stamp = info.get(field)
        if stamp in (None, ""):
            continue
        if not isinstance(stamp, str):
            raise OmieReadError("Omie change date invalid")
        try:
            day = datetime.strptime(stamp, "%d/%m/%Y").date()
        except ValueError:
            raise OmieReadError("Omie change date invalid") from None
        if day.strftime("%d/%m/%Y") != stamp or day > end:
            raise OmieReadError("Omie change date outside frozen window")
        dates.append(day)
    if not dates or not start <= max(dates) <= end:
        raise OmieReadError("Omie record outside frozen change window")
    return identifier


def parse_change_page(
    raw: bytes, operation: str, *, start: date, end: date, page: int, limit: int,
) -> OmieProductPage:
    _receipt_bounds(start, end, 0, limit)
    contract = _CHANGE_CALLS.get(operation)
    if contract is None:
        raise OmieReadError("Omie change operation invalid")
    value = decode_omie_object(raw)
    rows, total, next_page = _page_metadata(
        value, value.get(contract[1]), page=page, limit=limit,
    )
    ids: list[int] = []
    for row in rows:
        if not isinstance(row, dict):
            raise OmieReadError("Omie change record invalid")
        ids.append(_change_identity(row, operation, start, end))
    return OmieProductPage(_ordered_ids(tuple(ids)), page, total, next_page)


def assert_change_detail(
    raw: bytes, operation: str, identifier: int, *, start: date, end: date,
) -> None:
    _receipt_bounds(start, end, 0, 1)
    value = decode_omie_object(raw)
    if operation == "read-sale":
        order = value.get("pedido_venda_produto")
        if not isinstance(order, dict):
            raise OmieReadError("Omie sale detail missing")
        value = order
    if _change_identity(value, operation, start, end) != product_id(identifier):
        raise OmieReadError("Omie change detail identity differs")
