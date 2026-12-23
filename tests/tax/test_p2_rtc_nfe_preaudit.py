"""Prompt 2 (22/12/2026) — pré-auditoria RTC de NF-e/NFC-e contra a cClassTrib v1.71.

Antes, o motor aceitava cClassTrib inexistente (000999), código da tabela que não vale
para NF-e (000002, 400003), redução de CST 200 diferente da oficial (200030 a 100%,
200003 a 60%) e alíquotas de 2026 diferentes da LC 214 (17/5/12, IBS municipal 0,1).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_nfe_preaudit import preaudit_nfe_rtc_line

DAY = date(2026, 12, 22)
TEST_RATES = {"uf_rate": Decimal("0.1"), "municipal_rate": Decimal("0"),
              "cbs_rate": Decimal("0.9")}
NO_REDUCTION = {"uf_reduction": None, "municipal_reduction": None, "cbs_reduction": None}


def _line(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "cst": "000", "classification": "000001", "operation_date": DAY,
        "document_kind": "nfe", "financial_mode": "informational_2026", "base_mode": "net",
        **TEST_RATES, **NO_REDUCTION,
    }
    values.update(overrides)
    return values


def _reduced(classification: str, ibs: str, cbs: str) -> dict[str, Any]:
    return _line(cst="200", classification=classification, uf_reduction=Decimal(ibs),
                 municipal_reduction=Decimal(ibs), cbs_reduction=Decimal(cbs))


@pytest.mark.parametrize("document_kind", ["nfe", "nfce"])
def test_regular_classification_and_2026_test_rates_pass(document_kind: str) -> None:
    preaudit_nfe_rtc_line(**_line(document_kind=document_kind))
    # Trailing zeros are the same rate (the XML carries four decimals).
    preaudit_nfe_rtc_line(**_line(uf_rate=Decimal("0.1000"), municipal_rate=Decimal("0.0000"),
                                  cbs_rate=Decimal("0.9000")))


def test_line_without_rtc_is_untouched() -> None:
    preaudit_nfe_rtc_line(**_line(cst=None, classification=None, financial_mode=None,
                                  base_mode=None, uf_rate=None, municipal_rate=None,
                                  cbs_rate=None))


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"classification": "000999"}, "CST incompatível com cClassTrib"),
        ({"classification": "200030"}, "CST incompatível com cClassTrib"),
        ({"classification": "000002"}, "documento incompatível com cClassTrib"),
        ({"cst": "400", "classification": "400003", "base_mode": "non_taxed",
          "uf_rate": None, "municipal_rate": None, "cbs_rate": None},
         "documento incompatível com cClassTrib"),
        ({"classification": None}, "RTC exige cClassTrib"),
        ({"document_kind": "nfse"}, "aceita só NF-e e NFC-e"),
        ({"operation_date": date(2025, 12, 31)}, "fora da vigência"),
    ],
)
def test_official_table_refuses_classification(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(FiscalValidationError, match=message):
        preaudit_nfe_rtc_line(**_line(**overrides))


def test_non_taxed_410_without_rates_passes() -> None:
    preaudit_nfe_rtc_line(**_line(cst="410", classification="410008", base_mode="non_taxed",
                                  uf_rate=None, municipal_rate=None, cbs_rate=None))


@pytest.mark.parametrize(
    ("classification", "ibs", "cbs"),
    [("200030", "60", "60"), ("200003", "100", "100"), ("200030", "60.0000", "60.0000")],
)
def test_cst200_reduction_equal_to_official_passes(classification: str, ibs: str, cbs: str) -> None:
    preaudit_nfe_rtc_line(**_reduced(classification, ibs, cbs))


@pytest.mark.parametrize(
    ("classification", "ibs", "cbs"),
    [
        ("200030", "100", "100"),   # 60% oficial: zeraria o tributo
        ("200030", "12.3456", "12.3456"),
        ("200003", "60", "60"),     # 100% oficial
        ("200030", "60", "100"),    # IBS e CBS divergentes da linha oficial
    ],
)
def test_cst200_reduction_diverging_from_official_is_refused(
    classification: str, ibs: str, cbs: str,
) -> None:
    with pytest.raises(FiscalValidationError, match="diverge da tabela oficial"):
        preaudit_nfe_rtc_line(**_reduced(classification, ibs, cbs))


def test_cst200_requires_all_three_reductions() -> None:
    line = _reduced("200030", "60", "60")
    line["municipal_reduction"] = None
    with pytest.raises(FiscalValidationError, match="três reduções"):
        preaudit_nfe_rtc_line(**line)


@pytest.mark.parametrize(
    "rates",
    [
        ("17", "5", "12"),
        ("0.1", "0.1", "0.9"),   # IBS municipal não existe em 2026
        ("0.1", "0", "0.8"),
        ("0", "0", "0"),
    ],
)
def test_2026_rates_diverging_from_lc214_are_refused(rates: tuple[str, str, str]) -> None:
    uf, municipal, cbs = (Decimal(value) for value in rates)
    with pytest.raises(FiscalValidationError, match="LC 214"):
        preaudit_nfe_rtc_line(**_line(uf_rate=uf, municipal_rate=municipal, cbs_rate=cbs))


def test_missing_rate_in_taxed_2026_mode_is_refused() -> None:
    with pytest.raises(FiscalValidationError, match="LC 214"):
        preaudit_nfe_rtc_line(**_line(cbs_rate=None))
