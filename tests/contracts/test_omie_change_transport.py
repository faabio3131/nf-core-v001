"""Documented Omie change windows and rejection of offset drift."""
from datetime import date

import pytest

from kordena_fiscal.connectors.omie_v1_api import (
    OmieReadError,
    assert_change_detail,
    change_request,
    decode_omie_object,
    parse_change_page,
)
from kordena_fiscal.integrations.erp_contract import canonical_erp_json

START, END = date(2026, 12, 1), date(2026, 12, 12)


def row(operation, identifier, day="12/12/2026"):
    info = {"dInc": "01/11/2026", "dAlt": day}
    if operation == "read-partner":
        return {"codigo_cliente_omie": identifier, "info": info}
    return {"cabecalho": {"codigo_pedido": identifier}, "infoCadastro": info}


def packet(operation, rows, *, page=1, total=2, limit=1):
    field = "clientes_cadastro" if operation == "read-partner" else "pedido_venda_produto"
    return canonical_erp_json({
        "pagina": page, "registros": len(rows),
        "total_de_paginas": (total + limit - 1) // limit,
        "total_de_registros": total, field: rows,
    })


@pytest.mark.parametrize(("operation", "call"), [
    ("read-partner", "ListarClientes"), ("read-sale", "ListarPedidos"),
])
def test_change_window_contract(operation, call):
    request = decode_omie_object(change_request(
        operation, START, END, 1, 1, app_key="synthetic", app_secret="synthetic",
    ))
    assert request["call"] == call
    assert request["param"] == [{
        "pagina": 1, "registros_por_pagina": 1, "apenas_importado_api": "N",
        "filtrar_por_data_de": "01/12/2026", "filtrar_por_data_ate": "12/12/2026",
        "filtrar_apenas_inclusao": "N", "filtrar_apenas_alteracao": "N",
    }]
    value = row(operation, 71)
    first = parse_change_page(
        packet(operation, [value]), operation, start=START, end=END, page=1, limit=1,
    )
    assert first.ids == (71,) and first.next_page == 2
    second = parse_change_page(
        packet(operation, [row(operation, 72)], page=2), operation,
        start=START, end=END, page=2, limit=1,
    )
    assert second.ids == (72,) and second.next_page is None
    detail = value if operation == "read-partner" else {"pedido_venda_produto": value}
    assert_change_detail(canonical_erp_json(detail), operation, 71, start=START, end=END)
    with pytest.raises(OmieReadError):
        assert_change_detail(canonical_erp_json(detail), operation, 72, start=START, end=END)


@pytest.mark.parametrize("operation", ["read-partner", "read-sale"])
@pytest.mark.parametrize("day", ["30/11/2026", "13/12/2026", "invalid", "1/12/2026"])
def test_change_dates_fail_closed(operation, day):
    with pytest.raises(OmieReadError):
        parse_change_page(
            packet(operation, [row(operation, 71, day)]), operation,
            start=START, end=END, page=1, limit=1,
        )


@pytest.mark.parametrize("ids", [(72, 71), (71, 71)])
def test_change_page_order_and_duplicates(ids):
    with pytest.raises(OmieReadError):
        parse_change_page(
            packet("read-partner", [row("read-partner", i) for i in ids], limit=2),
            "read-partner", start=START, end=END, page=1, limit=2,
        )
