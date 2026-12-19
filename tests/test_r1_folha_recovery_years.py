"""R1-FOLHA-011: previdenciária review for 2025 competences, Sicalc tables pinned.

Hand-worked (Sicalc Nov/2026 accumulated, payment Jul/2025, valuation Oct/2026):
SELIC Aug/2025..Sep/2026 = 1804 - 207 = 1597 bp, plus 100 bp final month = 1697 bp.
Principal 46000 - 20900 = 25100; interest 25100 x 16.97% = 4259.47 -> 4259.
"""

import hashlib
import json
from datetime import date

import pytest

from kordena_fiscal.tax.payroll_recovery import Audit, evaluate

CNPJ = "12345678000195"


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
    assert (r["corrected_cents"], r["principal_cents"]) == (20900, 25100)
    assert sum(m["basis_points"] for m in r["rate_memory"]) == 1697
    assert r["adjustment_cents"] == 4259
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
