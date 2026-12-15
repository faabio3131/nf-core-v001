from concurrent.futures import ThreadPoolExecutor

import pytest
from test_t23_department import ITEM, client_for, send
from test_t23_department import database as db_fixture
from test_t24_payroll import FEB, JAN, MAR, action, command
from test_t24_payroll import session as monthly_session
from test_t25_events import FIRST, SECOND, V, call, issue
from test_t25_events import client as event_client

database = db_fixture
session = monthly_session
client = event_client
BASE = "/v1/portal/payroll/collective/"
A = dict(
    instrument="CCT-26",
    kind="cct",
    category="retail",
    event_basis="salary",
    union="local",
    review="dp",
    document_sha256="a" * 64,
    start=JAN,
    end=JAN,
    settlement=MAR,
    increase_bps=1000,
    contracts=["C"],
    components=["fixed"],
)


def run(c, a=A, token=None, op=None, unit="unit"):
    url = BASE + (op or ("close" if token else "preview"))
    return c.post(
        url + "?unit_id=" + unit,
        json=dict(agreement=a, preview_digest=token),
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )


def month(c, m=JAN):
    r = action(c, command(m))
    assert r.status_code == 200, r.text
    return r.json()


def test_preview_close_and_repeat(session):
    base = month(session)
    month(session, FEB)
    a = dict(A, end=FEB, kind="dissidio")
    preview = run(session, a)
    assert preview.status_code == 200, preview.text
    assert preview.headers["cache-control"] == "no-store"
    data = preview.json()
    assert not data["closed"] and not data["payment_authorized"] and not data["transmitted"]
    assert data["totals"] == dict(
        gross=40000,
        net=36400,
        inss=3600,
        irrf=0,
        fgts=3200,
        cpp=8000,
        rat=1200,
        third_party=2320,
        expense=54720,
    )
    assert [m["competence"] for m in data["months"]] == [JAN, FEB]
    token = data["digest"]
    assert run(session, a, "0" * 64).status_code == 409
    with ThreadPoolExecutor(2) as pool:
        for response in pool.map(lambda _: run(session, a, token), range(2)):
            assert response.json() == dict(data, closed=True)
    assert run(session, a).json()["closed"]
    assert run(session, dict(a, increase_bps=300)).status_code == 409
    assert run(session, dict(A, instrument="other")).status_code == 409
    assert month(session) == base


def test_stale_snapshot(session):
    month(session)
    token = run(session).json()["digest"]
    revised = dict(command(), revision=1)
    revised["pay"][0]["fixed"] = 300000
    assert action(session, revised).status_code == 200
    assert run(session, A, token).status_code == 409
    assert run(session).json()["totals"]["gross"] == 30000


def test_vacation_preview_and_stale_event(client):
    assert send(client, ITEM).status_code == 200
    month(client, MAR)
    a = dict(A, start=MAR, end=MAR)
    old = run(client, a).json()["digest"]
    assert call(client, issue(V)).status_code == 200
    assert run(client, a, old).status_code == 409
    data = run(client, a).json()
    delta = data["events"][0]["delta"]
    assert delta["credits"]["Férias"] == 30000
    assert delta["credits"]["Terço de férias"] == 10000
    assert (delta["fgts"], delta["cpp"], delta["rat"], delta["third_party"]) == (
        3200,
        8000,
        1200,
        2320,
    )
    assert data["totals"]["gross"] == 60000
    assert run(client, a, data["digest"]).status_code == 200


def test_christmas_advance_counted_once(client):
    assert send(client, ITEM).status_code == 200
    nov, dec = "2026-11-01", "2026-12-01"
    month(client, nov)
    month(client, dec)
    assert call(client, issue(FIRST)).status_code == 200
    assert call(client, issue(SECOND, key="second")).status_code == 200
    a = dict(A, start=nov, end=dec, settlement=dec)
    assert run(client, dict(a, end=nov)).status_code == 409
    data = run(client, a).json()
    first, second = data["events"]
    assert first["delta"]["gross"] == 15000
    assert second["delta"]["deductions"]["Adiantamento 13º"] == 15000
    assert data["totals"]["gross"] == 70000
    assert data["totals"]["fgts"] == 5600
    assert data["totals"]["cpp"] == 14000
    assert run(client, a, data["digest"]).status_code == 200


@pytest.mark.parametrize(
    "bad",
    [
        dict(contracts=[]),
        dict(contracts=["C", "C"]),
        dict(contracts=["Z"]),
        dict(start=FEB),
        dict(settlement="2025-12-01"),
        dict(increase_bps=True),
        dict(increase_bps=0),
        dict(increase_bps=10001),
        dict(components=["fixed", "fixed"]),
        dict(components=["net"]),
        dict(components=["commission"]),
        dict(document_sha256="x"),
        dict(tenant="x"),
        dict(totals={}),
        dict(review=""),
    ],
)
def test_reject(session, bad):
    month(session)
    assert run(session, dict(A, **bad)).status_code == 422


def test_permissions_missing_and_scope(session, database, tmp_path):
    assert run(session).status_code == 409
    month(session)
    assert run(session, op="close").status_code == 422
    assert run(session, op="delete").status_code == 404
    assert run(session, unit="other").status_code in (403, 404)
    assert run(client_for(tmp_path / "op", database, role="operator")).status_code == 403
    assert session.post(BASE + "close?unit_id=unit", json={"agreement": A}).status_code == 403


def test_later_second_uses_adjusted_first(client):
    from test_t25_events import pdf

    assert send(client, ITEM).status_code == 200
    nov = "2026-11-01"
    month(client, nov)
    assert call(client, issue(FIRST)).status_code == 200
    a = dict(A, start=nov, end=nov, settlement=nov)
    token = run(client, a).json()["digest"]
    assert run(client, a, token).status_code == 200
    second = call(client, issue(SECOND, key="dec", salary=330000))
    assert "Adiantamento 13º: R$ 1.650,00" in pdf(second.content)


def test_scope_and_immutable(session, database, tmp_path):
    import psycopg

    from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment

    month(session)
    token = run(session).json()["digest"]
    assert run(session, A, token).status_code == 200
    other = tmp_path / "other"
    other.mkdir()
    c = client_for(other, database, tenant="other")
    assert run(c, A, token).status_code == 409
    scope = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "read", "fm-nfcore")
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        database.payroll(scope, "operator") as store,
    ):
        store.conn.execute("DELETE FROM fm_dp_collective")


def test_category_selects_only_reviewed_contracts(session):
    from test_t23_department import LINK, WORKER
    from test_t24_payroll import LINE, PERSON

    assert send(session, dict(WORKER, code="Y")).status_code == 200
    assert send(session, dict(LINK, worker="Y", code="D")).status_code == 200
    body = command()
    body["people"].append(dict(PERSON, worker="Y"))
    body["pay"].append(dict(LINE, contract="D", fixed=300000))
    assert action(session, body).status_code == 200
    data = run(session).json()
    assert data["workers"] == ["W"]
    assert data["totals"]["gross"] == 20000
    assert run(session, A, data["digest"]).status_code == 200
    other = dict(A, category="other", contracts=["D"], instrument="other")
    assert run(session, other).json()["totals"]["gross"] == 30000
