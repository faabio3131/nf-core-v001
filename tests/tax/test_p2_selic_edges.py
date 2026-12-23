"""Prompt 2 (22/12/2026) — bordas da SELIC federal (T17/T18/T19) sem regra nova.

Regra implementada (tax_recovery.federal_interest): soma simples das taxas mensais
fechadas do mês seguinte ao pagamento até o mês anterior à avaliação, mais 1% no mês
da avaliação; mesmo mês sem juros; arredondamento único no fim, em centavos inteiros;
tabela pinada sem projeção (fora dela, None).
"""

from __future__ import annotations

from datetime import date

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.tax_recovery import (
    DECEMBER_HORIZON,
    DECEMBER_VERSION,
    TABLE_VALUATION_MONTH,
    TABLE_VERSION,
    federal_interest,
    federal_interest_from_memory,
    monthly_selic,
)

PRINCIPAL = 1_000_000  # R$ 10.000,00 em centavos


def test_same_month_has_no_interest_and_no_memory() -> None:
    assert federal_interest(PRINCIPAL, date(2026, 3, 1), date(2026, 3, 31)) == (0, [])


def test_last_day_paid_first_day_valued_is_only_the_final_one_percent() -> None:
    interest, memory = federal_interest(PRINCIPAL, date(2026, 9, 30), date(2026, 10, 1)) or (
        None, None)
    assert interest == PRINCIPAL // 100
    assert memory == [{"competence": "2026-10-01", "basis_points": 100, "kind": "final_month"}]


def test_leap_day_payment_counts_by_month_not_by_day() -> None:
    valuation = date(2026, 11, 15)
    leap = federal_interest(PRINCIPAL, date(2024, 2, 29), valuation)
    assert leap is not None
    assert leap == federal_interest(PRINCIPAL, date(2024, 2, 1), valuation)
    assert leap[1][0]["competence"] == "2024-03-01"


def test_rounding_happens_once_on_the_summed_rates() -> None:
    result = federal_interest(33, date(2024, 2, 29), date(2026, 11, 15))
    assert result is not None
    total_bp = sum(item["basis_points"] for item in result[1])
    # 33 centavos x soma dos pontos-base, arredondado uma única vez.
    exact = 33 * total_bp / 10_000
    assert abs(result[0] - exact) <= 0.5
    per_month = sum(round(33 * item["basis_points"] / 10_000) for item in result[1])
    assert per_month != result[0]  # arredondar mês a mês daria outro valor


def test_result_is_integer_cents_never_float() -> None:
    result = federal_interest(PRINCIPAL, date(2025, 1, 10), date(2026, 11, 2))
    assert result is not None and type(result[0]) is int
    assert all(type(item["basis_points"]) is int for item in result[1])


@pytest.mark.parametrize(
    ("principal", "payment", "valuation"),
    [
        (-1, date(2026, 1, 1), date(2026, 2, 1)),
        (100, date(2026, 2, 1), date(2026, 1, 31)),
        (1.5, date(2026, 1, 1), date(2026, 2, 1)),
        (True, date(2026, 1, 1), date(2026, 2, 1)),
    ],
)
def test_invalid_principal_or_dates_fail_closed(principal: object, payment: date,
                                                valuation: date) -> None:
    with pytest.raises(FiscalValidationError):
        federal_interest(principal, payment, valuation)  # type: ignore[arg-type]


def test_no_projection_after_the_pinned_horizon() -> None:
    assert TABLE_VALUATION_MONTH == date(2026, 11, 1)
    assert federal_interest(PRINCIPAL, date(2026, 1, 5), date(2026, 12, 1)) is None
    assert federal_interest(PRINCIPAL, date(2026, 1, 5), date(2027, 1, 1)) is None
    assert federal_interest(
        PRINCIPAL, date(2026, 1, 5), date(2027, 1, 1), version=DECEMBER_VERSION
    ) is None


def test_december_table_covers_december_but_not_payments_before_its_series() -> None:
    assert DECEMBER_HORIZON == date(2026, 12, 1)
    assert federal_interest(
        PRINCIPAL, date(2026, 3, 10), date(2026, 12, 22), version=DECEMBER_VERSION
    ) is not None
    # A série de dezembro começa em 02/2026: pagamento de 2025 não é avaliado nela.
    assert federal_interest(
        PRINCIPAL, date(2025, 12, 10), date(2026, 12, 22), version=DECEMBER_VERSION
    ) is None


def test_both_pinned_versions_agree_where_they_overlap() -> None:
    november = federal_interest(PRINCIPAL, date(2026, 3, 10), date(2026, 11, 20))
    december = federal_interest(
        PRINCIPAL, date(2026, 3, 10), date(2026, 11, 20), version=DECEMBER_VERSION
    )
    assert november == december
    assert federal_interest(
        PRINCIPAL, date(2026, 3, 10), date(2026, 11, 20), version=TABLE_VERSION
    ) == november


def test_unknown_reference_version_fails_closed() -> None:
    with pytest.raises(FiscalValidationError, match="unknown SELIC reference"):
        federal_interest(PRINCIPAL, date(2026, 3, 10), date(2026, 11, 20), version="manual")


def test_monthly_rates_are_positive_integer_basis_points() -> None:
    rates = monthly_selic()
    assert rates and all(type(value) is int and 0 < value < 1_000 for value in rates.values())


def test_memory_replay_equals_the_table_and_rejects_tampering() -> None:
    payment, valuation = date(2025, 6, 10), date(2026, 11, 20)
    computed = federal_interest(PRINCIPAL, payment, valuation)
    assert computed is not None
    interest, memory = computed
    assert federal_interest_from_memory(PRINCIPAL, payment, valuation, memory) == interest
    gap = memory[:3] + memory[4:]
    assert federal_interest_from_memory(PRINCIPAL, payment, valuation, gap) is None
    wrong_final = [*memory[:-1], {**memory[-1], "basis_points": 99}]
    assert federal_interest_from_memory(PRINCIPAL, payment, valuation, wrong_final) is None
    float_rate = [{**memory[0], "basis_points": 83.0}, *memory[1:]]
    assert federal_interest_from_memory(PRINCIPAL, payment, valuation, float_rate) is None
