"""R1-FOLHA-013: período de convocação do intermitente (CLT art. 452-A §6º).

Hand-worked: remuneração 800,00 + DSR 160,00 + adicionais 40,00 = 1.000,00;
férias 1/12 = 83,33; terço = 27,78; 13º 1/12 = 83,33. Synthetic data.
"""

import pytest
from pydantic import ValidationError
from test_t23_department import LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture
from test_t25_events import C, V, call, issue, pdf, result

from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.tax.payroll_events import Convocation

INTERMITTENT = Contract.model_validate(dict(C.model_dump(mode="json"), kind="intermittent"))
CALL = dict(
    kind="convocation",
    start="2026-05-04",
    end="2026-05-15",
    remuneration=80000,
    weekly_rest=16000,
    additions=4000,
    method_review="dp-revisao-1",
    notice="convocacao-1",
)


def test_convocation_pays_the_452a_parcels():
    r = result(CALL, contract=INTERMITTENT)
    assert r["credits"] == {
        "Remuneração do período": 80000,
        "Repouso semanal remunerado": 16000,
        "Adicionais legais": 4000,
        "Férias proporcionais": 8333,
        "Terço constitucional": 2778,
        "13º proporcional": 8333,
    }
    assert r["gross"] == 119444
    assert (r["withheld"], r["fgts"]) == (0, 0)
    assert r["details"]["Prazo"] == "Ao final do período"


def test_period_crossing_the_month_is_paid_by_the_fifth_business_day():
    r = result(dict(CALL, start="2026-05-20", end="2026-06-10"), contract=INTERMITTENT)
    assert "5º dia útil" in r["details"]["Prazo"]


@pytest.mark.parametrize(
    "changes",
    [
        dict(end="2026-05-01"),
        dict(end="2026-06-15"),
        dict(method_review=""),
        dict(remuneration=0),
    ],
)
def test_reject_bad_convocations(changes):
    with pytest.raises(ValidationError):
        Convocation.model_validate(dict(CALL, **changes))


def test_categories_are_kept_apart():
    with pytest.raises(ValueError):
        result(CALL)  # CLT contract cannot take a convocation
    with pytest.raises(ValueError):
        result(V, contract=INTERMITTENT)  # vacation of the intermittent is not built


def test_convocations_cannot_overlap():
    old = dict(facts=issue(CALL)["facts"])
    with pytest.raises(Conflict, match="EVENT_OVERLAP"):
        result(dict(CALL, start="2026-05-10", end="2026-05-20"), contract=INTERMITTENT, prior=[old])
    later = result(
        dict(CALL, start="2026-05-18", end="2026-05-22"), contract=INTERMITTENT, prior=[old]
    )
    assert later["gross"] == 119444


database = db_fixture


@pytest.fixture
def portal(database, tmp_path):
    c = client_for(tmp_path, database)
    for obj in [WORKER, dict(LINK, start="2024-01-01", kind="intermittent")]:
        assert send(c, obj).status_code == 200
    return c


def test_issue_convocation_receipt_through_portal(portal):
    item = issue(CALL)
    for _ in range(2):
        r = call(portal, item)
        assert r.status_code == 200, r.text
        text = pdf(r.content)
        assert "convocação - intermitente" in text
    vacation = call(portal, issue(V, key="ferias"))
    assert vacation.status_code >= 400


REST = dict(
    kind="intermittent_vacation",
    start="2026-01-05",
    days=30,
    acquisition="2025-01-01",
    notice="aviso-1",
)


def test_intermittent_rest_month_is_unpaid_and_blocks_convocation():
    r = result(REST, contract=INTERMITTENT)
    assert (r["gross"], r["withheld"], r["fgts"]) == (0, 0, 0)
    assert r["details"]["Fim"] == "2026-02-03"
    assert r["details"]["Dias restantes"] == "0"
    old = dict(facts=issue(REST)["facts"])
    with pytest.raises(Conflict, match="EVENT_OVERLAP"):
        result(dict(CALL, start="2026-01-20", end="2026-01-25"), contract=INTERMITTENT, prior=[old])


def test_rest_split_in_three_periods_with_agreement():
    first = dict(REST, days=14, agreement="acordo-1")
    second = dict(first, start="2026-03-02", days=10)
    third = dict(first, start="2026-06-01", days=6)
    prior = []
    for event in (first, second, third):
        r = result(event, contract=INTERMITTENT, prior=prior)
        prior.insert(0, dict(facts=issue(event)["facts"]))
    assert r["details"]["Dias restantes"] == "0"
    with pytest.raises(ValueError):  # a fourth period
        result(dict(first, start="2026-08-03", days=5), contract=INTERMITTENT, prior=prior)


@pytest.mark.parametrize(
    "changes",
    [
        dict(days=14),  # split without prior agreement
        dict(days=26, agreement="acordo-1"),  # leaves 4 days, below the 5-day minimum
        dict(start="2025-12-15"),  # before twelve months
        dict(start="2026-12-15"),  # ends after the following twelve months
        dict(acquisition="2023-12-01"),  # before the contract
    ],
)
def test_reject_bad_rest(changes):
    with pytest.raises(ValueError):
        result(dict(REST, **changes), contract=INTERMITTENT)
