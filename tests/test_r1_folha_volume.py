"""R1-FOLHA volume checks: 1, 10, 100 and 500 synthetic employees.

Expected values are fixed figures worked out by hand from the official 2026
tables (INSS progressive bands, IRRF with the Lei 15.270 reduction), not values
produced by the engine. Every worker is synthetic.
"""

import time

import pytest

from kordena_fiscal.application.payroll import Contract
from kordena_fiscal.tax.monthly_payroll import Pay, Person, Terms, calculate

TERMS = Terms(review="r", cpp_bps=2000, rat_bps=200, fap_10000=10000, third_party_bps=580)
# 2026: 3.000,00 -> INSS 248,58, IRRF 0 (full reduction); 6.000,00 -> INSS 641,50, IRRF 385,11.
EXPECTED = {300000: (24858, 0), 600000: (64150, 38511)}


def roster(n: int) -> tuple[list[Pay], list[Person], dict[str, Contract]]:
    pay, people, links = [], [], {}
    for i in range(n):
        code, worker = f"C{i}", f"W{i}"
        links[code] = Contract.model_validate(
            dict(
                category="contract",
                code=code,
                name="Sintético",
                worker=worker,
                kind="clt",
                bases=["fixed"],
                start="2026-01-01",
            )
        )
        fixed = 300000 if i % 2 == 0 else 600000
        pay.append(Pay(contract=code, revision=1, rubric="R", rubric_revision=1, fixed=fixed))
        people.append(Person(worker=worker, revision=1, dependents=0, prior_social_base=0))
    return pay, people, links


@pytest.mark.parametrize("n", [1, 10, 100, 500])
def test_volume_totals_match_independent_figures(n: int) -> None:
    pay, people, links = roster(n)
    started = time.perf_counter()
    result = calculate(TERMS, pay, people, links)
    elapsed = time.perf_counter() - started
    low, high = (n + 1) // 2, n // 2
    totals = result["totals"]
    assert totals["gross"] == low * 300000 + high * 600000
    assert totals["inss"] == low * EXPECTED[300000][0] + high * EXPECTED[600000][0]
    assert totals["irrf"] == low * EXPECTED[300000][1] + high * EXPECTED[600000][1]
    assert totals["fgts"] == totals["gross"] * 8 // 100
    assert totals["cpp"] == totals["gross"] * 20 // 100
    assert len(result["workers"]) == n
    # Order of the roster never changes the result.
    assert calculate(TERMS, pay[::-1], people[::-1], links) == result
    assert elapsed < 5


def test_leap_year_leave_end_date_with_synthetic_2028() -> None:
    """Leap day counts as a calendar day; 2028 runs only on a synthetic, isolated version."""
    from dataclasses import replace
    from datetime import date

    from kordena_fiscal.tax import payroll_parameters as pp
    from kordena_fiscal.tax.payroll_events import Leave, leave

    base = pp.by_version("BR-2026.01")
    gap = replace(
        base,
        version="SYNTHETIC-2027.01",
        engine_label="SYNTHETIC-2027.01",
        valid_from=date(2027, 1, 1),
        valid_until=date(2027, 12, 31),
        synthetic=True,
        sources=(),
    )
    leap = replace(
        gap,
        version="SYNTHETIC-2028.01",
        engine_label="SYNTHETIC-2028.01",
        valid_from=date(2028, 1, 1),
        valid_until=date(2028, 12, 31),
    )
    e = Leave(kind="illness", start=date(2028, 2, 20), days=15, episode="e", medical_reference="m")
    with pytest.raises(ValueError):
        leave(e, 300000, 0)
    with pp.synthetic_registry((gap, leap)):
        s = leave(e, 300000, 0)
    # 20 to 29 February (10 days, leap year) plus 1 to 5 March.
    assert s.info["Fim"] == "2028-03-05"
    assert s.credits["Dias a cargo do empregador"] == 150000
    with pytest.raises(ValueError):
        pp.select(date(2028, 2, 29))
