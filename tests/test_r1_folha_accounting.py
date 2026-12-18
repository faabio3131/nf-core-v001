"""R1-FOLHA-023: closed payroll -> balanced entries for the ERP-16 exporter.

Totals are hand-built from the 2026 figures used across the R1-FOLHA tests
(3.000,00 -> INSS 248,58, IRRF 0). Account codes are synthetic.
"""

from datetime import date
from fractions import Fraction

import pytest
from pydantic import ValidationError
from test_r1_folha_deductions import P2026, TERMS, roster

from kordena_fiscal.integrations.accounting_export import ExportError
from kordena_fiscal.tax.monthly_payroll import calculate
from kordena_fiscal.tax.payroll_accounting import PayrollChart, payroll_entries
from kordena_fiscal.tax.worker_deductions import Obligations

CHART = PayrollChart(
    review="contador-1",
    remuneration="3.1.1",
    employer_expense="3.1.2",
    fgts_expense="3.1.3",
    net_payable="2.1.1",
    inss_payable="2.1.2",
    irrf_payable="2.1.3",
    fgts_payable="2.1.4",
    alimony_payable="2.1.5",
    consigned_payable="2.1.6",
    union_payable="2.1.7",
    benefits_recovery="2.1.8",
)
DAY = date(2026, 1, 31)


def by_group(entries):
    out: dict[str, dict[tuple[str, str], int]] = {}
    for e in entries:
        out.setdefault(e.group, {})[(e.account, e.side)] = e.cents
    return out


def test_plain_payroll_entries():
    pay, people, links = roster(300000)
    totals = calculate(TERMS, pay, people, links, params=P2026)["totals"]
    g = by_group(payroll_entries(totals, CHART, DAY))
    # Gross 3.000,00 = net 2.751,42 + INSS 248,58; employer 20% + 2% + 5,8% = 834,00; FGTS 240,00.
    assert g["FOLHA"] == {
        ("3.1.1", "D"): 300000,
        ("2.1.1", "C"): 275142,
        ("2.1.2", "C"): 24858,
    }
    assert g["ENCARGOS"] == {("3.1.2", "D"): 83400, ("2.1.2", "C"): 83400}
    assert g["FGTS"] == {("3.1.3", "D"): 24000, ("2.1.4", "C"): 24000}
    assert "SALFAM" not in g


def test_entries_with_deductions_and_family_allowance():
    pay, people, links = roster(150000)
    ob = Obligations.model_validate(
        dict(
            worker="W",
            family=dict(children=1, evidence="c"),
            alimony=[dict(order="p", beneficiary="b", mode="fixed", amount=20000)],
            consigned=[dict(contract="L", kind="loan", installment=10000, lender_notice="n")],
        )
    )
    totals = calculate(
        TERMS, pay, people, links, params=P2026, obligations={"W": ob}, active={"W": Fraction(1)}
    )["totals"]
    g = by_group(payroll_entries(totals, CHART, DAY))
    # 1.500,00: INSS 112,50; pensão 200,00; consignado 100,00; net excluding the
    # salário-família 67,54 = 1.500 - 112,50 - 200 - 100 = 1.087,50.
    assert g["FOLHA"] == {
        ("3.1.1", "D"): 150000,
        ("2.1.1", "C"): 108750,
        ("2.1.2", "C"): 11250,
        ("2.1.5", "C"): 20000,
        ("2.1.6", "C"): 10000,
    }
    assert g["SALFAM"] == {("2.1.2", "D"): 6754, ("2.1.1", "C"): 6754}


def test_unreconciled_totals_and_dates_fail_closed():
    pay, people, links = roster(300000)
    totals = calculate(TERMS, pay, people, links, params=P2026)["totals"]
    with pytest.raises(ValueError, match="reconcile"):
        payroll_entries(dict(totals, net=totals["net"] + 1), CHART, DAY)
    with pytest.raises(ExportError):
        payroll_entries(totals, CHART.model_copy(update={"inss_payable": "x"}), DAY)


def test_chart_requires_distinct_codes():
    with pytest.raises(ValidationError):
        PayrollChart.model_validate(dict(CHART.model_dump(), fgts_payable="2.1.1"))
