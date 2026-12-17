"""R1-FOLHA-018: recesso de estágio (Lei 11.788/2008, art. 13). Synthetic data.

Hand-worked: cycle 2026-01-10 -> start 2026-08-03 = 6 completed months -> 15 days;
cycle 2025-03-01 -> start 2026-03-02 = 12 months -> 30 days.
"""

import pytest
from pydantic import ValidationError
from test_t23_department import LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture
from test_t25_events import C, V, call, issue, pdf, result

from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.tax.payroll_events import Recess, completed_months

database = db_fixture
INTERN = Contract.model_validate(dict(C.model_dump(mode="json"), kind="intern"))
RECESS = dict(
    kind="recess",
    start="2026-08-03",
    days=15,
    cycle="2026-01-10",
    method_review="dp-revisao-1",
    commitment="termo-1",
)


@pytest.mark.parametrize(
    "start,end,months",
    [
        ("2026-01-10", "2026-08-03", 6),
        ("2026-01-10", "2026-08-10", 7),
        ("2025-03-01", "2026-03-02", 12),
        ("2024-02-29", "2025-02-28", 11),
    ],
)
def test_completed_months(start, end, months):
    from datetime import date

    assert completed_months(date.fromisoformat(start), date.fromisoformat(end)) == months


def test_proportional_recess_under_one_year():
    r = result(RECESS, contract=INTERN)
    assert r["gross"] == 0 and r["fgts"] == 0
    assert r["details"]["Dias de direito"] == "15"
    assert r["details"]["Fim"] == "2026-08-17"
    assert "art. 13, §1º" in r["details"]["Remuneração"]
    with pytest.raises(ValueError):
        result(dict(RECESS, days=16), contract=INTERN)


def test_full_recess_after_one_year():
    r = result(dict(RECESS, start="2026-03-02", days=30, cycle="2025-03-01"), contract=INTERN)
    assert r["details"]["Dias de direito"] == "30"
    with pytest.raises(ValueError):  # one cycle at a time
        result(dict(RECESS, start="2027-03-02", days=30, cycle="2025-03-01"), contract=INTERN)


@pytest.mark.parametrize("changes", [dict(days=0), dict(days=31), dict(method_review="")])
def test_reject_bad_recess(changes):
    with pytest.raises(ValidationError):
        Recess.model_validate(dict(RECESS, **changes))


def test_categories_are_kept_apart():
    with pytest.raises(ValueError):
        result(RECESS)  # CLT contract has vacation, not recess
    with pytest.raises(ValueError):
        result(V, contract=INTERN)


def test_recesses_cannot_overlap():
    old = dict(facts=issue(RECESS)["facts"])
    with pytest.raises(Conflict, match="EVENT_OVERLAP"):
        result(dict(RECESS, start="2026-08-10", days=5), contract=INTERN, prior=[old])


@pytest.fixture
def portal(database, tmp_path):
    c = client_for(tmp_path, database)
    for obj in [WORKER, dict(LINK, start="2024-01-01", kind="intern")]:
        assert send(c, obj).status_code == 200
    return c


def test_issue_recess_notice_through_portal(portal):
    item = issue(RECESS)
    for _ in range(2):
        r = call(portal, item)
        assert r.status_code == 200, r.text
        assert "recesso de estágio" in pdf(r.content)
