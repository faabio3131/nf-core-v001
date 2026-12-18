"""R1-FOLHA-035: T27 provisions with the receipts built in R1-FOLHA-012/013/018.

Before the fix any maternity, paternity, unpaid leave, convocation, intermittent
rest or intern recess receipt made the provisions close fail (KeyError, 503).
Synthetic data only.
"""

import pytest
from test_r1_folha_absences import MATERNITY
from test_r1_folha_intermittent import CALL
from test_r1_folha_internship import RECESS
from test_t23_department import ITEM, LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture
from test_t24_payroll import action, command
from test_t25_events import call, issue
from test_t27_provisions import close

database = db_fixture
JAN_CALL = dict(CALL, start="2026-01-12", end="2026-01-16")
JAN_LEAVE = dict(MATERNITY, start="2026-01-05")
JAN_RECESS = dict(RECESS, start="2026-01-19", days=10, cycle="2025-01-10")


@pytest.mark.parametrize(
    "kind,event,accrues",
    [
        ("clt", JAN_LEAVE, True),
        ("intermittent", JAN_CALL, False),
        ("intern", JAN_RECESS, False),
    ],
)
def test_provisions_close_with_the_new_receipts(database, tmp_path, kind, event, accrues):
    c = client_for(tmp_path, database)
    for record in (WORKER, dict(LINK, kind=kind, start="2024-01-02"), ITEM):
        assert send(c, record).status_code == 200
    r = call(c, issue(event, key="evt-1"))
    assert r.status_code == 200, r.text
    assert action(c, command()).status_code == 200
    row = close(c)
    entries = row["entries"]["C"]["movements"]
    added = sum(sum(v.values()) for kind_ in entries.values() for v in kind_["accrual"].values())
    # Intermittent parcels are paid in each period (CLT art. 452-A §6º) and
    # interns earn no vacation or 13º: nothing to provision for them.
    assert (added > 0) == accrues
