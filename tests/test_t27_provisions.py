import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest
from test_t23_department import ITEM, client_for, send
from test_t23_department import database as db_fixture
from test_t24_payroll import FEB, JAN, MAR, action, command
from test_t24_payroll import session as monthly_session
from test_t25_events import FIRST, SECOND, V, call, issue
from test_t25_events import client as event_client
from test_t26_collective import A, month, run

from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.tax.payroll_provisions import split

database = db_fixture
session = monthly_session
client = event_client
BASE = "/v1/portal/payroll/provisions/"
T = dict(
    competence=JAN,
    revision=0,
    review="dp",
    basis="payroll_excludes_events_and_supplements",
    assignments=[dict(contract="C", centers={"A": 6000, "B": 4000})],
)


def req(c, data=T, op="preview", unit="unit"):
    return c.post(
        BASE + op + "?unit_id=" + unit,
        json=data,
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )


def close(c, m=JAN, **kwargs):
    data = dict(T, competence=m, **kwargs)
    p = req(c, data)
    assert p.status_code == 200, p.text
    r = req(c, dict(data, preview_digest=p.json()["digest"]), "close")
    assert r.json() == dict(p.json(), closed=True)
    return r.json()


def real(c):
    facts = json.loads(
        (Path(__file__).parent / "tax/fixtures/t11_reviewed_example.json").read_text()
    )["facts"]
    return action(
        c, dict(scope="reviewed_single_establishment_before_payroll", quarter=facts), "lucro-real"
    ), facts["real_accounting_result"]


def test_dre_and_lucro_real(session):
    for m in (JAN, FEB, MAR):
        month(session, m)
    first = close(session)
    assert real(session)[0].status_code == 409
    for kind, amount in [("vacation", 16667), ("bonus", 16667)]:
        parts = first["balances"]["C"][kind]
        assert sum(p["principal"] for p in parts.values()) == amount
        assert sum(p["third"] for p in parts.values()) == (5556 if kind == "vacation" else 0)
        assert sum(p["fgts"] for p in parts.values()) == (1778 if kind == "vacation" else 1333)
    assert first["dre"]["A"]["payroll"] == 164160
    second = close(session, FEB)
    third = close(session, MAR)
    total = sum(row["expense"] for row in [first, second, third])
    resp, before = real(session)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    assert sum(r["dre_by_cost_center"].values()) == r["payroll_expense"] == total
    assert r["real_accounting_result"] == before - total
    assert r["simulation"]["advisory_only"]
    close(session, revision=1, review="updated")
    assert real(session)[0].status_code == 409
    assert req(session, dict(T, competence=MAR, revision=1)).status_code == 409
    close(session, FEB, revision=1)
    close(session, MAR, revision=1)
    assert real(session)[0].json()["real_accounting_result"] == before - total


def test_reversal_at_original_center(client):
    assert send(client, ITEM).status_code == 200
    for m in (JAN, FEB, MAR):
        month(client, m)
    assert call(client, issue(V)).status_code == 200
    opening = dict(
        contract="C",
        center="OLD",
        kind="vacation",
        principal=200000,
        third=66667,
        fgts=21333,
        cpp=53333,
        rat=8000,
        third_party=15467,
    )
    close(client, opening=[opening])
    close(client, FEB)
    r = close(client, MAR, assignments=[dict(contract="C", centers={"NEW": 10000})])
    assert r["dre"]["OLD"]["expense"] == -sum(v for v in opening.values() if isinstance(v, int))
    assert r["dre"]["NEW"]["events"] == 547200
    assert "vacation" not in r["balances"]["C"]
    assert "bonus" in r["balances"]["C"]
    assert sum(v["expense"] for v in r["dre"].values()) == r["expense"]


def test_christmas_first_then_second(client):
    assert send(client, ITEM).status_code == 200
    assert call(client, issue(FIRST)).status_code == 200
    assert call(client, issue(SECOND, key="second")).status_code == 200
    for i in range(1, 13):
        m = f"2026-{i:02d}-01"
        month(client, m)
        row = close(client, m)
        if i == 11:
            assert sum(v["events"] for v in row["dre"].values()) == 0
            assert "bonus" in row["balances"]["C"]
    assert sum(v["events"] for v in row["dre"].values()) == 410400
    assert "bonus" not in row["balances"]["C"]


def test_cct_reprice_and_settle(session):
    for m in (JAN, FEB, MAR):
        month(session, m)
    p = req(session).json()
    assert run(session, A, run(session).json()["digest"]).status_code == 200
    assert req(session, dict(T, preview_digest=p["digest"]), "close").status_code == 409
    first = close(session)
    assert sum(v["principal"] for v in first["balances"]["C"]["bonus"].values()) == 18333
    assert sum(v["supplements"] for v in first["dre"].values()) == 0
    close(session, FEB)
    last = close(session, MAR)
    assert sum(v["supplements"] for v in last["dre"].values()) == 27360


def test_concurrency_rls_and_scope(session, tmp_path, database):
    month(session)
    p = req(session)
    assert p.headers["cache-control"] == "no-store"
    data = dict(T, preview_digest=p.json()["digest"])
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: req(session, data, "close"), range(2)))
    assert results[0].json() == results[1].json() == dict(p.json(), closed=True)
    assert req(session, unit="other").status_code == 403
    assert req(client_for(tmp_path / "other", database, tenant="other")).status_code == 409
    assert req(client_for(tmp_path / "operator", database, role="operator")).status_code == 403
    assert session.post(BASE + "close?unit_id=unit", json=data).status_code == 403
    scope = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "read", "fm-nfcore")
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        database.payroll(scope, "operator") as store,
    ):
        assert store.conn.execute("SELECT count(*) FROM fm_dp_provisions").fetchone() == (1,)
        store.conn.execute("DELETE FROM fm_dp_provisions")


@pytest.mark.parametrize(
    "change",
    [
        dict(assignments=[]),
        dict(assignments=T["assignments"] * 2),
        dict(assignments=[dict(contract="C", centers={"A": 9999})]),
        dict(assignments=[dict(contract="C", centers={"A": 10001})]),
        dict(tenant="bad"),
        dict(review=""),
        dict(basis="included"),
        dict(revision=True),
        dict(expense=1),
    ],
)
def test_invalid(session, change):
    month(session)
    assert req(session, dict(T, **change)).status_code == 422


def test_missing_and_revision(session):
    assert req(session).status_code == 409
    month(session)
    assert req(session, op="close").status_code == 422
    assert req(session, op="wrong").status_code == 404
    data = dict(T, preview_digest=req(session).json()["digest"])
    cmd = dict(command(), revision=1)
    cmd["pay"][0]["fixed"] = 333333
    assert action(session, cmd).status_code == 200
    assert req(session, data, "close").status_code == 409


@pytest.mark.parametrize("n", [0, 1, 2, 99, 100, 10001, 999999999999])
def test_rounding(n):
    result = split(n, {"Z": 3333, "B": 3333, "A": 3334})
    assert sum(result.values()) == n
    assert split(n, {"B": 1, "A": 1})["A"] == (n + 1) // 2


def test_advance_supplement_is_not_a_second_expense(client):
    assert send(client, ITEM).status_code == 200
    for i in range(1, 13):
        month(client, f"2026-{i:02d}-01")
    assert call(client, issue(FIRST)).status_code == 200
    nov = "2026-11-01"
    a = dict(A, start=nov, end=nov, settlement=nov)
    assert run(client, a, run(client, a).json()["digest"]).status_code == 200
    assert call(client, issue(SECOND, key="final", salary=330000)).status_code == 200
    for i in range(1, 12):
        row = close(client, f"2026-{i:02d}-01")
    assert sum(v["supplements"] for v in row["dre"].values()) == 27360
    final = close(client, "2026-12-01")
    assert sum(v["events"] for v in final["dre"].values()) == 451440


def test_termination_clears_both_balances(client):
    from test_t25_events import TERM

    assert send(client, ITEM).status_code == 200
    for i in range(1, 7):
        month(client, f"2026-{i:02d}-01")
    assert call(client, issue(TERM)).status_code == 200
    for i in range(1, 7):
        row = close(client, f"2026-{i:02d}-01")
    assert not row["balances"]
    for v in row["entries"]["C"]["movements"].values():
        assert sum(c["principal"] for c in v["reversal"].values()) > 0


def test_read_explains_revision_chain(session, tmp_path, database):
    url = BASE.rstrip("/") + "?unit_id=unit"
    assert session.get(url).json() == {}
    for m in [JAN, FEB]:
        month(session, m)
        close(session, m)
    result = session.get(url)
    assert result.headers["cache-control"] == "no-store"
    assert result.json()[FEB]["status"] == "current"
    close(session, revision=1, review="updated")
    rows = session.get(url).json()
    assert rows[JAN]["revision"] == 2
    assert rows[JAN]["status"] == "current"
    assert rows[FEB]["status"] == "reconcile"
    assert client_for(tmp_path / "other", database, tenant="other").get(url).json() == {}
    assert session.get(url + "2").status_code == 403
