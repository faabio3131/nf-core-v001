"""R1-FOLHA-011: previdenciária review for 2025 competences, Sicalc tables pinned.

Hand-worked (Sicalc Nov/2026 accumulated, payment Jul/2025, valuation Oct/2026):
SELIC Aug/2025..Sep/2026 = 1804 - 207 = 1597 bp, plus 100 bp final month = 1697 bp.
R1-FOLHA-053: 2025 CPRB payroll share is 25% of 20% = 5% (Lei 12.546 art. 9º-A, I, "b",
Lei 14.973/2024). Base 200.000 - 10.000 indemnity = 190.000; CPP 5% = 9.500, RAT 1% =
1.900 -> 11.400. Principal 46.000 - 11.400 = 34.600; interest 34.600 x 16.97% = 5.871,62
-> 5.872.
"""

import hashlib
import json
from datetime import date

import pytest

from kordena_fiscal.tax.payroll_recovery import Audit, evaluate

CNPJ = "12345678000195"
# Lei 14.973/2024 art. 4º: 2025 average (10,00) keeps 2024's (12,00) above 75%.
HEADCOUNT = dict(
    term="termo-compromisso",
    averages=[
        dict(year=2024, average_x100=1200, evidence="rais-2024"),
        dict(year=2025, average_x100=1000, evidence="esocial-2025"),
    ],
)


def audit(competence="2025-06-01", valuation="2026-10-15", paid_on="2025-07-10"):
    pay = dict(
        receipt="darf1", cnpj=CNPJ, competence=competence, paid_on=paid_on, employer_cents=46000
    )
    pay["proof_sha256"] = hashlib.sha256(
        json.dumps(pay, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return Audit.model_validate(
        dict(
            competence=competence,
            valuation=valuation,
            policy=dict(
                effective_from="2025-01-01",
                effective_to="2026-12-31",
                rat_bps=100,
                fap_10000=10000,
                fap_review="fap",
                legal_review="parecer",
                cprb_review="cprb",
                headcount=HEADCOUNT,
                exclusions=[dict(contract="C", rubric="R", amount=10000, evidence="review")],
            ),
            payment=pay,
        )
    )


def run(a):
    c = a.competence
    return evaluate(
        a,
        CNPJ,
        dict(
            request=dict(
                competence=c,
                terms=dict(cpp_bps=2000, rat_bps=200, fap_10000=15000),
                pay=[dict(contract="C", rubric="R")],
            ),
            result=dict(
                totals=dict(cpp=40000, rat=6000),
                lines={"C": dict(gross=200000, additional=10000)},
            ),
        ),
        dict(cnpj=CNPJ, competence=c, payroll=dict(cpp=40000, rat=6000)),
        {"C": "clt"},
        date(2026, 12, 15),
    )


def test_2025_competence_uses_the_november_sicalc_table():
    r = run(audit())
    assert (r["corrected_cents"], r["principal_cents"]) == (11400, 34600)
    assert r["cpp_bps"] == 500
    assert sum(m["basis_points"] for m in r["rate_memory"]) == 1697
    assert r["adjustment_cents"] == 5872
    assert r["selic"]["version"] == "sicalc-2026-11-01-v1"
    assert (r["simulation_only"], r["credit_recognized"]) == (True, False)


def test_valuation_beyond_the_pinned_tables_stays_unavailable():
    r = run(audit(valuation="2026-12-01"))
    assert r["status"] == "selic_unavailable"
    assert r["adjustment_cents"] is None


def test_2026_keeps_the_certified_december_table():
    r = run(audit(competence="2026-01-01", valuation="2026-12-01", paid_on="2026-02-10"))
    assert r["adjustment_cents"] == 2741
    assert r["selic"]["version"] == "sicalc-2026-12-01-v1"


@pytest.mark.parametrize("competence", ["2024-12-01"])
def test_competence_without_parameters_fails_closed(competence):
    with pytest.raises(ValueError):
        run(audit(competence=competence, paid_on="2025-01-10"))


def with_headcount(raw_audit, averages):
    data = raw_audit.model_dump(mode="json")
    data["policy"]["headcount"]["averages"] = averages
    return Audit.model_validate(data)


def test_cprb_schedule_and_end():
    from kordena_fiscal.tax.payroll_regimes import cprb_payroll_bps, cprb_revenue_bps

    assert [cprb_payroll_bps(y) for y in (2025, 2026, 2027, 2028, 2031)] == [
        500, 1000, 1500, 2000, 2000
    ]
    # CPRB share of the sector rate: 80% / 60% / 40%.
    assert [cprb_revenue_bps(450, y) for y in (2025, 2026, 2027)] == [360, 270, 180]


def test_2026_cprb_lost_when_2025_headcount_fell_below_75_percent():
    a = audit(competence="2026-01-01", valuation="2026-12-01", paid_on="2026-02-10")
    # 2025 average 8,99 < 75% of 12,00 (= 9,00): the CPRB is lost for 2026.
    lost = with_headcount(
        a,
        [
            dict(year=2024, average_x100=1200, evidence="a"),
            dict(year=2025, average_x100=899, evidence="b"),
        ],
    )
    with pytest.raises(ValueError, match="CPRB_LOST_HEADCOUNT"):
        run(lost)
    kept = with_headcount(
        a,
        [
            dict(year=2024, average_x100=1200, evidence="a"),
            dict(year=2025, average_x100=900, evidence="b"),
        ],
    )
    assert run(kept)["cpp_bps"] == 1000


def test_cprb_review_requires_headcount_evidence():
    data = audit().model_dump(mode="json")
    data["policy"]["headcount"] = None
    with pytest.raises(ValueError, match="CPRB_HEADCOUNT_EVIDENCE"):
        run(Audit.model_validate(data))
    a = audit(competence="2026-01-01", valuation="2026-12-01", paid_on="2026-02-10")
    with pytest.raises(ValueError, match="CPRB_HEADCOUNT_EVIDENCE"):
        run(with_headcount(a, [dict(year=2025, average_x100=900, evidence="b")]))
