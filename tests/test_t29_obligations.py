import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from zipfile import ZipFile

import psycopg
import pytest
from pypdf import PdfReader
from test_t23_department import client_for
from test_t23_department import database as db_fixture
from test_t24_payroll import FEB, JAN, MAR, action, command
from test_t24_payroll import session as monthly_session
from test_t25_events import FIRST, SECOND, call, issue
from test_t26_collective import A, month, run
from test_t27_provisions import close
from test_t28_portal import scope

from kordena_fiscal.application.payroll_obligations import _event

database = db_fixture
session = monthly_session
URL = "/v1/portal/payroll/obligations/"
ANNUAL = dict(worker="W", year=2026)


def facts(m=JAN):
    return dict(
        competence=m,
        review="dp",
        esocial=dict(receipt="s" + m, previdenciario=73168, irrf=0, fgts=16000),
        reinf=dict(
            cnpj="12345678000195",
            competence=m,
            receipt="r" + m,
            inss=100,
            irrf=20,
            entries=[
                dict(reference="contractor", kind="inss", cents=100),
                dict(reference="contractor", kind="irrf", cents=20),
            ],
        ),
    )


def post(c, body, op="preview", unit="unit"):
    return c.post(
        URL + op + "?unit_id=" + unit,
        json=body,
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )


def commit(c, request):
    preview = post(c, request)
    assert preview.status_code == 200, preview.text
    data = dict(request, preview_digest=preview.json()["digest"])
    response = post(c, data, "close")
    assert response.status_code == 200, response.text
    assert response.json() == dict(preview.json(), closed=True)
    return response.json()


def test_guides_and_concurrent_idempotence(session, database, tmp_path):
    data = facts()
    assert post(session, data).status_code == 409
    month(session)
    assert post(session, data).status_code == 409
    close(session)
    assert post(session, data, "guides").status_code == 409
    assert post(session, data, "close").status_code == 409
    preview = post(session, data)
    assert preview.status_code == 200, preview.text
    row = preview.json()
    assert row["dctfweb"] == 73288 and row["darf"] == dict(previdenciario=73268, irrf=20)
    assert not row["transmitted"] and not row["payment_authorized"]
    assert "income" not in row and preview.headers["cache-control"] == "no-store"
    locked = dict(data, preview_digest=row["digest"])
    assert post(session, dict(locked, review="changed"), "close").status_code == 409
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: post(session, locked, "close"), range(2)))
    assert results[0].json() == results[1].json() == dict(row, closed=True)
    response = post(session, data, "guides")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    with ZipFile(BytesIO(response.content)) as z:
        assert len(z.namelist()) == 5
        pix = json.loads(z.read("fgts-pix-sandbox.json"))
        assert pix["cents"] == 16000 and pix["qr_code"] is pix["copy_paste"] is None
        for name in z.namelist():
            if name.endswith(".pdf"):
                text = PdfReader(BytesIO(z.read(name))).pages[0].extract_text()
                assert "SEM VALOR FISCAL" in text and "12345678000195" in text
    assert post(session, ANNUAL, "income").status_code == 409
    assert post(session, data, unit="other").status_code == 403
    assert post(client_for(tmp_path / "other", database, tenant="other"), data).status_code == 409
    assert post(client_for(tmp_path / "op", database, role="operator"), data).status_code == 403
    assert session.post(URL + "preview?unit_id=unit", json=data).status_code == 403
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        database.payroll(scope(), "operator") as store,
    ):
        assert store.conn.execute("SELECT count(*) FROM fm_dp_obligations").fetchone() == (1,)
        store.conn.execute("DELETE FROM fm_dp_obligations")
    assert commit(session, dict(data, review="correction"))["revision"] == 2
    assert post(session, locked, "close").status_code == 409


def test_crosschecks(session):
    month(session)
    close(session)
    data = facts()
    r = data["reinf"]
    for change in [
        dict(inss=101),
        dict(irrf=19),
        dict(cnpj="11222333000181"),
        dict(competence=FEB),
        dict(entries=r["entries"] * 2, inss=200, irrf=40),
        dict(entries=[dict(r["entries"][0], reference="bank"), r["entries"][1]]),
    ]:
        assert post(session, dict(data, reinf=r | change)).status_code == 409
    for field in ("previdenciario", "irrf", "fgts"):
        assert post(session, dict(data, esocial=data["esocial"] | {field: 1})).status_code == 409
    for change in [
        dict(tenant="bad"),
        dict(payment_authorized=True),
        dict(reinf=r | dict(inss=True)),
        dict(reinf=r | dict(inss=-1)),
        dict(reinf=r | dict(irrf=20.0)),
        dict(darf=0),
    ]:
        assert post(session, data | change).status_code == 422
    saved = commit(session, data)
    assert (
        action(
            session, dict(command(), revision=1, terms=command()["terms"] | dict(review="new"))
        ).status_code
        == 200
    )
    assert post(session, data, "guides").status_code == 409
    close(session, revision=1)
    assert post(session, dict(data, preview_digest=saved["digest"]), "close").status_code == 409


def test_annual_cash_and_scope(session):
    for i in range(1, 13):
        m = f"2026-{i:02d}-01"
        q = command(m)
        if i == 12:
            q["wages_paid"]["month"] = "2027-01-01"
        assert action(session, q).status_code == 200
        close(session, m)
        data = facts(m)
        if i == 2:
            assert (
                post(session, dict(data, reinf=data["reinf"] | dict(receipt="r" + JAN))).status_code
                == 409
            )
        commit(session, data)
    assert post(session, dict(ANNUAL, worker="missing"), "income").status_code == 409
    response = post(session, ANNUAL, "income")
    assert response.status_code == 200
    text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
    assert "22.000,00" in text and "1.712,48" in text
    close(session, revision=1, review="changed")
    assert post(session, ANNUAL, "income").status_code == 409


def test_collective_settlement(session):
    for m in (JAN, FEB, MAR):
        month(session, m)
    assert run(session, A, run(session).json()["digest"]).status_code == 200
    for m in (JAN, FEB, MAR):
        close(session, m)
    data = facts(MAR)
    assert post(session, data).json()["detail"]["code"] == "SPECIAL_PAYMENT_MISSING"
    data["paid"] = {"cct.CCT-26": "paid"}
    data["esocial"].update(previdenciario=80728, fgts=17600)
    assert commit(session, data)["payroll"]["gross"] == 220000


def test_bonus(session):
    assert call(session, issue(FIRST)).status_code == 200
    assert call(session, issue(SECOND, key="second")).status_code == 200
    for i in range(1, 13):
        m = f"2026-{i:02d}-01"
        month(session, m)
        close(session, m)
        data = facts(m)
        if i == 11:
            data["paid"] = {"evt.evt": "paid1"}
            data["esocial"]["fgts"] += 11000
        if i == 12:
            data["paid"] = {"evt.second": "paid2"}
            data["esocial"]["fgts"] += 13000
            data["esocial"]["previdenciario"] += 24858 + 86400
        commit(session, data)
    text = PdfReader(BytesIO(post(session, ANNUAL, "income").content)).pages[0].extract_text()
    assert "24.000,00" in text and "2.751,42" in text


def test_payment_month_and_withheld_tax(session):
    january = command()
    january["pay"][0]["fixed"] = 600000
    january["wages_paid"] = dict(month=FEB, evidence="jan-settlement")
    assert action(session, january).status_code == 200
    close(session)
    month(session, FEB)
    close(session, FEB)
    jan = facts()
    jan["esocial"].update(previdenciario=236950, fgts=48000)
    assert commit(session, jan)["darf"]["irrf"] == 20
    feb = facts(FEB)
    assert post(session, feb).status_code == 409
    feb["esocial"]["irrf"] = 38511
    assert commit(session, feb)["darf"]["irrf"] == 38531


def test_income_requires_settlements(session):
    assert action(session, dict(command(), wages_paid=None)).status_code == 200
    close(session)
    assert post(session, facts()).json()["detail"]["code"] == "PAYROLL_PAYMENT_MISSING"


def test_zero_activity_and_separate_reinf(database, tmp_path):
    c = client_for(tmp_path, database)
    assert (
        action(
            c, dict(command(), pay=[], people=[], wages_paid=None, no_activity_review="none")
        ).status_code
        == 200
    )
    close(c, assignments=[])
    data = facts()
    data["esocial"].update(previdenciario=0, fgts=0)
    row = commit(c, data)
    assert row["dctfweb"] == 120 and row["fgts_digital"]["cents"] == 0


def test_overdue_vacation_income():
    credits = {"Férias": 300000, "Terço de férias": 100000, "Dobra e terço": 400000}
    row = _event({"credits": credits, "deductions": {}})
    assert row["gross"] == 800000
    assert row["exempt"] == 400000
    assert row["gross"] - row["exempt"] == 400000
    credits["Dobra e terço"] = 0
    assert _event({"credits": credits, "deductions": {}})["exempt"] == 0
