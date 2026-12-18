"""R1-FOLHA-014/015/016/017: pensão alimentícia, consignado, salário-família e
contribuição assistencial.

Every expected amount below was worked out by hand from the official 2026
tables (INSS progressive bands, IRRF with the Lei 15.270/2025 reduction,
Portaria Interministerial MPS/MF nº 13/2026 for salário-família, Lei
10.820/2003 with Lei 14.431/2022 for the consignado margin), not by calling the
engine. Every worker, order and contract is synthetic.
"""

from fractions import Fraction

import pytest
from pydantic import ValidationError
from test_t23_department import ITEM, LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture

from kordena_fiscal.application.monthly_payroll import Close, _facts
from kordena_fiscal.application.payroll import Contract
from kordena_fiscal.tax import payroll_parameters as pp
from kordena_fiscal.tax.monthly_payroll import Pay, Person, Terms, calculate
from kordena_fiscal.tax.worker_deductions import Obligations

database = db_fixture

TERMS = Terms(review="r", cpp_bps=2000, rat_bps=200, fap_10000=10000, third_party_bps=580)
P2026 = pp.by_version("BR-2026.01")


def roster(fixed: int, start: str = "2026-01-01"):
    link = Contract.model_validate(
        dict(
            category="contract",
            code="C",
            name="Sintético",
            worker="W",
            kind="clt",
            bases=["fixed"],
            start=start,
        )
    )
    pay = [Pay(contract="C", revision=1, rubric="R", rubric_revision=1, fixed=fixed)]
    people = [Person(worker="W", revision=1, dependents=0, prior_social_base=0)]
    return pay, people, {"C": link}


def run(fixed: int, ob: dict, active: Fraction = Fraction(1)):
    pay, people, links = roster(fixed)
    obligation = Obligations.model_validate(dict(worker="W", **ob))
    return calculate(
        TERMS,
        pay,
        people,
        links,
        params=P2026,
        obligations={"W": obligation},
        active={"W": active},
    )


def order(mode: str, **kw) -> dict:
    return dict(order=f"proc-{mode}", beneficiary="benef-1", mode=mode, **kw)


# --- R1-FOLHA-014: pensão alimentícia ----------------------------------------


def test_fixed_pension_is_a_legal_irrf_deduction():
    # 3.000,00: INSS 248,58. Deductions 248,58 + 500,00 = 748,58 > 607,20 simplified,
    # base 2.251,42 is within the exempt band -> IRRF 0. Net 3.000 - 248,58 - 500 = 2.251,42.
    w = run(300000, dict(alimony=[order("fixed", amount=50000)]))["workers"]["W"]
    assert (w["inss"], w["irrf"], w["alimony"], w["net"]) == (24858, 0, 50000, 225142)
    assert w["alimony_orders"] == {"proc-fixed": 50000}


def test_gross_percent_pension_lowers_irrf():
    # 6.000,00, 20% = 1.200,00. Deductions 641,50 + 1.200 = 1.841,50; base 4.158,50 at
    # 22,5% = 935,66 - 675,49 = 260,17; Lei 15.270 reduction 978,62 - 0,133145 x 6.000
    # = 179,75 -> IRRF 80,42. Net 6.000 - 641,50 - 80,42 - 1.200 = 4.078,08.
    w = run(600000, dict(alimony=[order("gross_percent", bps=2000)]))["workers"]["W"]
    assert (w["irrf"], w["alimony"], w["net"]) == (8042, 120000, 407808)


def test_minimum_wage_pension_follows_the_version():
    # 30% of the 2026 minimum wage R$ 1.621,00 = 486,30.
    w = run(300000, dict(alimony=[order("minimum_wage_percent", bps=3000)]))["workers"]["W"]
    assert (w["alimony"], w["irrf"], w["net"]) == (48630, 0, 300000 - 24858 - 48630)


def test_net_percent_pension_is_the_least_fixed_point():
    # 6.000,00, 30% of (gross - INSS - IRRF). Iterating from zero:
    # P0 = 0 -> IRRF 385,11 -> P1 = 1.492,02 -> IRRF 14,72 -> P2 = 1.603,13 -> IRRF 0
    # -> P3 = 30% x 5.358,50 = 1.607,55 -> base 3.750,95 at 15% = 562,64 - 394,16
    # = 168,48 < reduction 179,75 -> IRRF 0. Stable: pension 1.607,55, net 3.750,95.
    w = run(600000, dict(alimony=[order("net_percent", bps=3000)]))["workers"]["W"]
    assert (w["alimony"], w["irrf"], w["net"]) == (160755, 0, 375095)


def test_two_orders_add_up():
    w = run(
        300000,
        dict(
            alimony=[
                order("fixed", amount=30000),
                dict(order="proc-2", beneficiary="benef-2", mode="gross_percent", bps=1000),
            ]
        ),
    )["workers"]["W"]
    assert w["alimony_orders"] == {"proc-fixed": 30000, "proc-2": 30000}
    assert w["alimony"] == 60000


# --- R1-FOLHA-015: consignado -------------------------------------------------


def test_consigned_respects_35_5_and_40_percent_margins():
    # 3.000,00: remuneração disponível = 3.000 - 248,58 - 0 = 2.751,42.
    # Loans 35% = 963,00 (962,997 rounded), card 5% = 137,57, total 40% = 1.100,57.
    ob = dict(
        consigned=[
            dict(contract="L1", kind="loan", installment=80000, lender_notice="n1"),
            dict(contract="L2", kind="loan", installment=30000, lender_notice="n2"),
            dict(contract="K1", kind="card", installment=20000, lender_notice="n3"),
        ]
    )
    w = run(300000, ob)["workers"]["W"]
    assert w["consigned_margin_base"] == 275142
    assert w["consigned_contracts"] == {"L1": 80000, "L2": 16300, "K1": 13757}
    assert w["consigned_shortfall"] == {"L2": 13700, "K1": 6243}
    assert w["consigned"] == 110057
    assert w["net"] == 300000 - 24858 - 110057


def test_consigned_margin_is_after_the_judicial_pension():
    ob = dict(
        alimony=[order("fixed", amount=50000)],
        consigned=[dict(contract="L1", kind="loan", installment=200000, lender_notice="n")],
    )
    w = run(300000, ob)["workers"]["W"]
    # Available 3.000 - 248,58 - 0 - 500 = 2.251,42; 35% = 787,997 -> 788,00.
    assert w["consigned_margin_base"] == 225142
    assert w["consigned_contracts"] == {"L1": 78800}
    assert w["consigned_shortfall"] == {"L1": 121200}


# --- R1-FOLHA-016: salário-família ---------------------------------------------


def test_family_allowance_2026_quota_and_cpp_offset():
    # 1.500,00 <= limite 1.980,38: 2 x 67,54 = 135,08. INSS 7,5% x 1.500 = 112,50.
    result = run(150000, dict(family=dict(children=2, evidence="certidoes")))
    w = result["workers"]["W"]
    assert (w["family_allowance"], w["family_children"], w["inss"]) == (13508, 2, 11250)
    assert w["net"] == 150000 + 13508 - 11250
    assert result["totals"]["family_allowance"] == 13508
    assert result["totals"]["cpp_offset"] == 13508


def test_family_allowance_is_proportional_to_active_days():
    # Admission on 16/01: 16 of 31 days -> 135,08 x 16/31 = 69,72.
    w = run(150000, dict(family=dict(children=2, evidence="c")), Fraction(16, 31))["workers"]["W"]
    assert w["family_allowance"] == 6972


def test_family_allowance_above_the_limit_is_zero():
    w = run(200000, dict(family=dict(children=1, evidence="c")))["workers"]["W"]
    assert w["family_allowance"] == 0


def test_family_allowance_2025_uses_the_2025_portaria():
    p = pp.by_version("BR-2025.05")
    assert (p.family_quota, p.family_limit, p.minimum_wage) == (6500, 190604, 151800)
    assert (P2026.family_quota, P2026.family_limit, P2026.minimum_wage) == (6754, 198038, 162100)
    for version in (p, P2026):
        assert all(s.url.startswith("https://") for s in version.sources)


# --- R1-FOLHA-017: contribuição assistencial ------------------------------------


def test_union_due_fixed_and_percent():
    fixed = dict(
        agreement="cct-1", basis="express_authorization", evidence="e", mode="fixed", amount=2500
    )
    w = run(300000, dict(union=fixed))["workers"]["W"]
    assert (w["union_due"], w["net"]) == (2500, 300000 - 24858 - 2500)
    pct = dict(
        agreement="cct-1", basis="no_opposition", evidence="e", mode="gross_percent", bps=100
    )
    assert run(300000, dict(union=pct))["workers"]["W"]["union_due"] == 3000


# --- validation and preservation ----------------------------------------------


@pytest.mark.parametrize(
    "ob",
    [
        dict(),
        dict(alimony=[order("fixed")]),
        dict(alimony=[order("net_percent", amount=100)]),
        dict(alimony=[order("fixed", amount=1), order("fixed", amount=2)]),
        dict(consigned=[dict(contract="L", kind="loan", installment=0, lender_notice="n")]),
        dict(family=dict(children=0, evidence="c")),
        dict(union=dict(agreement="a", basis="silence", evidence="e", mode="fixed", amount=1)),
    ],
)
def test_invalid_obligations_are_rejected(ob):
    with pytest.raises(ValidationError):
        Obligations.model_validate(dict(worker="W", **ob))


def test_deductions_never_produce_a_negative_net():
    with pytest.raises(ValueError, match="exceed"):
        run(150000, dict(alimony=[order("fixed", amount=200000)]))


def test_without_obligations_the_certified_result_is_unchanged():
    pay, people, links = roster(300000)
    plain = calculate(TERMS, pay, people, links, params=P2026)
    assert calculate(TERMS, pay, people, links, params=P2026, obligations={}) == plain
    assert not {"alimony", "consigned", "family_allowance", "cpp_offset"} & set(plain["totals"])
    close = Close.model_validate(
        dict(
            competence="2026-01-01",
            revision=0,
            terms=dict(TERMS),
            pay=[dict(contract="C", revision=1, rubric="R", rubric_revision=1)],
            people=[dict(worker="W", revision=1, prior_social_base=0, dependents=0)],
        )
    )
    assert "obligations" not in _facts(close)


def test_obligations_must_name_workers_of_the_close():
    with pytest.raises(ValidationError):
        Close.model_validate(
            dict(
                competence="2026-01-01",
                revision=0,
                terms=dict(TERMS),
                pay=[dict(contract="C", revision=1, rubric="R", rubric_revision=1)],
                people=[dict(worker="W", revision=1, prior_social_base=0, dependents=0)],
                obligations=[dict(worker="X", family=dict(children=1, evidence="c"))],
            )
        )


# --- end to end through the Portal API (PostgreSQL) ------------------------------


def test_portal_close_with_family_and_consigned(database, tmp_path):
    c = client_for(tmp_path, database)
    for item in (WORKER, LINK, ITEM):
        assert send(c, item).status_code == 200
    body = dict(
        competence="2026-01-01",
        revision=0,
        terms=dict(TERMS),
        pay=[dict(contract="C", revision=1, rubric="R", rubric_revision=1, fixed=150000)],
        people=[dict(worker="W", revision=1, prior_social_base=0, dependents=0)],
        wages_paid=dict(month="2026-01-01", evidence="bank"),
        obligations=[
            dict(
                worker="W",
                family=dict(children=1, evidence="certidao"),
                consigned=[dict(contract="L1", kind="loan", installment=10000, lender_notice="n")],
            )
        ],
    )
    r = c.post(
        "/v1/portal/payroll/monthly/close?unit_id=unit",
        json=body,
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )
    assert r.status_code == 200, r.text
    text = r.text
    # 1 x 67,54 (full month, contract since 01/01); loan 100,00 within 35% of
    # 1.500 - 112,50 = 1.387,50 (485,63).
    assert '"family_allowance":6754' in text.replace(" ", "")
    assert '"consigned":10000' in text.replace(" ", "")
    again = c.post(
        "/v1/portal/payroll/monthly/close?unit_id=unit",
        json=body,
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )
    assert again.json() == r.json()
