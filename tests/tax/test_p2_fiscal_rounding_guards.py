"""Prompt 2 (22/12/2026) — arredondamento fiscal sem float (bordas e guarda estática).

O repositório não adota a NBR 5891 (meio para par) como regra: cada campo usa o modo
de regra documentada (NF-e/NFS-e: meio para cima, decisão a confirmar com a NT pinada,
ver docs/checkpoints/NFCORE_RTC_04_ART12_BASE_2026-11-01.md). Estes testes garantem o
que vale para qualquer modo: só Decimal/inteiro, empate exato (sem erro binário) e um
único arredondamento por valor.
"""

from __future__ import annotations

import ast
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from kordena_fiscal.compliance.nfse_preaudit import iss_within_statutory_band
from kordena_fiscal.domain import FiscalValidationError, Money
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters
from kordena_fiscal.tax.rtc_reductions import compute_effective_rate

SRC = Path(__file__).resolve().parents[2] / "src" / "kordena_fiscal"
MONETARY_MODULES = sorted(
    {
        *SRC.glob("tax/rtc_*.py"),
        SRC / "tax" / "nfe_calculation.py",
        SRC / "tax" / "tax_recovery.py",
        SRC / "tax" / "selic_residual.py",
        SRC / "tax" / "selic_revaluation.py",
        SRC / "tax" / "credit_ledger.py",
        SRC / "issuance" / "nfe_builder.py",
        SRC / "issuance" / "nfse_dps_builder.py",
        SRC / "compliance" / "rtc_calculation_preview.py",
        SRC / "compliance" / "nfse_preaudit.py",
    }
)


@pytest.mark.parametrize("module", MONETARY_MODULES, ids=lambda path: path.name)
def test_monetary_modules_never_compute_with_float(module: Path) -> None:
    offending = []
    for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {
            "float", "round",
        }:
            offending.append((node.lineno, node.func.id))
        elif isinstance(node, ast.Constant) and type(node.value) is float:
            offending.append((node.lineno, "float literal"))
        elif isinstance(node, ast.ImportFrom) and node.module == "math":
            offending.append((node.lineno, "math"))
        elif isinstance(node, ast.Import) and any(alias.name == "math" for alias in node.names):
            offending.append((node.lineno, "math"))
    assert offending == []


def test_money_refuses_float() -> None:
    with pytest.raises(FiscalValidationError):
        Money(1.005)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "overrides",
    [
        {"icms_rate": 18.0},
        {"icms_rate": Decimal("NaN")},
        {"icms_rate": Decimal("Infinity")},
        {"rtc_uf_rate": 0.1, "rtc_municipal_rate": Decimal("0"), "rtc_cbs_rate": Decimal("0.9"),
         "rtc_base_mode": "net", "rtc_financial_mode": "informational_2026"},
    ],
)
def test_rate_parameters_refuse_float_and_non_finite(overrides: dict[str, object]) -> None:
    values: dict[str, object] = {
        "icms_rate": Decimal("18"), "pis_rate": Decimal("1.65"), "cofins_rate": Decimal("7.6"),
        "pis_base": "net", "cofins_base": "net", **overrides,
    }
    with pytest.raises((FiscalValidationError, TypeError)):
        NfeRateParameters(**values)  # type: ignore[arg-type]


def test_decimal_ties_are_exact_unlike_binary_float() -> None:
    # 1,005 em float é 1,00499999...: round() daria 1,00. Em Decimal o empate é exato.
    assert round(1.005, 2) == 1.0
    assert Decimal("1.005").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal("1.01")
    assert Decimal("1.005").quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN) == Decimal("1.00")


@pytest.mark.parametrize(
    ("nominal", "reduction", "expected"),
    [
        (Decimal("0.0125"), Decimal("50"), Decimal("0.0063")),  # empate em 4 casas
        (Decimal("0.1"), Decimal("60"), Decimal("0.0400")),
        (Decimal("0.9"), Decimal("60"), Decimal("0.3600")),
        (Decimal("0.9"), Decimal("100"), Decimal("0.0000")),
    ],
)
def test_effective_rate_is_rounded_once_to_four_places(
    nominal: Decimal, reduction: Decimal, expected: Decimal,
) -> None:
    result = compute_effective_rate(nominal, reduction)
    assert result == expected and result.as_tuple().exponent == -4


@pytest.mark.parametrize(
    ("taxable", "iss", "accepted"),
    [
        ("1000.00", "19.95", False),  # 1,995%: arredondar a alíquota antes aceitava
        ("1000.00", "20.00", True),
        ("1000.00", "50.00", True),
        ("1000.00", "50.01", False),
        ("0.30", "0.02", True),       # 5% legítimo em base pequena (0,015 -> 0,02)
        ("0.70", "0.01", True),       # 2% legítimo em base pequena (0,014 -> 0,01)
        ("0.10", "0.01", True),       # teto 0,005 -> 0,01: 5% legítimo
        ("0.10", "0.02", False),      # 20%
        ("0.25", "0.01", True),       # piso 0,005 -> 0,01; teto 0,0125 -> 0,01
    ],
)
def test_iss_statutory_band_is_checked_in_money(taxable: str, iss: str, accepted: bool) -> None:
    assert iss_within_statutory_band(Decimal(taxable), Decimal(iss)) is accepted
