"""Reviewed receipt wire pagination, no network."""
from datetime import date

import pytest

from kordena_fiscal.connectors.omie_v1_api import (
    OmieReadError,
    decode_omie_object,
    parse_receipt_page,
    receipt_request,
    record_request,
)

START, END = date(2026, 12, 1), date(2026, 12, 13)
ROW = b'{"codigo_baixa":71,"data_baixa":"13/12/2026","valor":12.30}'
PAGE = (
    b'{"success":true,"dados":[' + ROW
    + b'],"quantidade":1,"valor_total":12.30,"proximo_codigo_baixa":71}'
)


def test_receipt_exact_row_and_cursor():
    body = receipt_request(START, END, 0, 10, app_key="synthetic", app_secret="synthetic")
    assert decode_omie_object(body)["call"] == "ListarRecebimentosRealizados"
    assert decode_omie_object(body)["param"][0]["data_de"] == "01/12/2026"
    result = parse_receipt_page(PAGE, start=START, end=END, cursor=0, limit=10)
    assert result.rows == ((71, ROW),)
    assert result.next_cursor == 71


@pytest.mark.parametrize("raw", [
    PAGE.replace(b"true", b"false"),
    PAGE.replace(b'"quantidade":1', b'"quantidade":2'),
    PAGE.replace(b'"valor_total":12.30', b'"valor_total":12.31'),
    PAGE.replace(b"13/12/2026", b"30/11/2026"),
    PAGE.replace(b'"codigo_baixa":71', b'"codigo_baixa":true'),
    PAGE.replace(ROW, ROW + b"," + ROW).replace(b'"quantidade":1', b'"quantidade":2'),
])
def test_receipt_invalid_page_denied(raw):
    with pytest.raises(OmieReadError):
        parse_receipt_page(raw, start=START, end=END, cursor=0, limit=10)


def test_receipt_cursor_cycle_and_invalid_window_denied():
    with pytest.raises(OmieReadError):
        parse_receipt_page(PAGE, start=START, end=END, cursor=71, limit=10)
    with pytest.raises(OmieReadError):
        receipt_request(
            START, date(2027, 1, 15), 0, 10, app_key="synthetic", app_secret="synthetic",
        )
    with pytest.raises(OmieReadError):
        record_request("read-payment", 71, app_key="synthetic", app_secret="synthetic")
