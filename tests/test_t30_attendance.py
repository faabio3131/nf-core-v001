from io import BytesIO
from zipfile import ZipFile

import pytest
from pypdf import PdfReader
from test_t23_department import database as db_fixture
from test_t24_payroll import JAN, action, command
from test_t24_payroll import session as monthly_session
from test_t29_obligations import post

database = db_fixture
session = monthly_session


def data():
    body = command()
    days = [dict(day=i, scheduled=0, punches=[]) for i in range(1, 32)]
    days[0].update(scheduled=480, punches=[480, 720, 780, 1110], bank=30)
    days[1].update(scheduled=480, punches=[480, 720, 780, 990], compensate=30)
    days[2].update(scheduled=60)
    body["pay"][0].update(
        attendance=dict(review="review", rate=1200, days=days),
        benefits=dict(review="vt", vt=500, vr=200, va=100),
    )
    return body


def test_reviewed_month(session):
    body = data()
    preview = action(session, body, "preview")
    assert preview.status_code == 200
    result = preview.json()["result"]
    line = result["lines"]["C"]
    assert line["overtime"] == 1800 and line["absence"] == 1200
    assert line["bank_balance"] == 0 and line["gross"] == 200600
    totals = result["totals"]
    assert totals["net"] == 200600 - totals["inss"] - totals["irrf"] - 800
    assert totals["net"] == result["workers"]["W"]["net"]
    review = dict(request=body, digest=preview.json()["digest"])
    assert action(session, dict(review, digest="other"), "close-reviewed").status_code == 409
    saved = action(session, review, "close-reviewed").json()
    assert saved["digest"] == preview.json()["digest"]
    assert action(session, body).json() == saved
    with ZipFile(BytesIO(post(session, dict(competence=JAN), "payslips").content)) as batch:
        pdf = PdfReader(BytesIO(batch.read(batch.namelist()[0])))
        text = " ".join(p.extract_text() for p in pdf.pages)
        assert "Vale-transporte" in text and "5,00" in text and "2.006,00" in text


@pytest.mark.parametrize(
    "invalid",
    [
        dict(punches=[480]),
        dict(punches=[540, 510]),
        dict(punches=[1, 100, 99, 200]),
        dict(day=2),
        dict(bank=91),
        dict(compensate=1),
        dict(scheduled=True),
    ],
)
def test_invalid_day(session, invalid):
    body = data()
    body["pay"][0]["attendance"]["days"][0].update(invalid)
    assert action(session, body).status_code == 422


def test_manual_collision_and_overdraft(session):
    body = data()
    body["pay"][0].update(overtime_minutes=60, hourly_rate=1000)
    assert action(session, body).status_code == 422
    body = data()
    body["pay"][0]["benefits"]["vt"] = 200600
    assert action(session, body).status_code == 422
    body = data()
    body["pay"][0]["attendance"]["days"].pop()
    assert action(session, body).status_code == 422
    original = action(session, command()).json()
    assert "attendance" not in original["request"]["pay"][0]
    assert "benefits" not in original["request"]["pay"][0]


def carry(month, credit=0, debit=0):
    from calendar import monthrange

    body = command(f"2026-{month:02d}-01")
    days = [dict(day=i, scheduled=0, punches=[]) for i in range(1, monthrange(2026, month)[1] + 1)]
    days[0].update(
        scheduled=480, punches=[480, 960 + credit - debit], bank=credit, compensate=debit
    )
    body["pay"][0]["attendance"] = dict(review="dp", rate=1200, days=days)
    return body


def test_carry_and_rollback_guard(session):
    jan = carry(1, credit=90)
    feb = carry(2, debit=60)
    assert action(session, jan).status_code == 200
    assert action(session, command("2026-02-01")).status_code == 409
    assert action(session, carry(3)).status_code == 409
    preview = action(session, feb, "preview").json()
    assert preview["result"]["lines"]["C"]["bank_opening"] == 90
    saved = action(session, feb).json()
    assert saved["result"]["lines"]["C"]["bank_balance"] == 30
    assert action(session, feb).json() == saved
    assert action(session, dict(carry(1, credit=30), revision=1)).status_code == 409
    assert action(session, carry(3, debit=31)).status_code == 422
    assert action(session, carry(3, debit=30)).json()["result"]["lines"]["C"]["bank_balance"] == 0
    assert action(session, command("2026-04-01")).status_code == 200


def test_no_forged_opening_or_backfill(session):
    request = carry(2)
    request["pay"][0]["attendance"]["bank_opening"] = 80
    assert action(session, request).status_code == 422
    assert action(session, carry(2)).status_code == 200
    assert action(session, carry(1, credit=60)).status_code == 409


def test_slip_breakdown(session):
    assert action(session, data()).status_code == 200
    with ZipFile(BytesIO(post(session, dict(competence=JAN), "payslips").content)) as batch:
        pdf = PdfReader(BytesIO(batch.read(batch.namelist()[0])))
        text = " ".join(p.extract_text() for p in pdf.pages)
        assert "Horas extras" in text and "18,00" in text
        assert "Faltas" in text and "12,00" in text and "2.000,00" in text


def test_opening_change_invalidates_preview(session):
    assert action(session, carry(1, credit=90)).status_code == 200
    feb = carry(2, debit=30)
    token = action(session, feb, "preview").json()["digest"]
    assert action(session, dict(carry(1, credit=60), revision=1)).status_code == 200
    stale = action(session, dict(request=feb, digest=token), "close-reviewed")
    assert stale.status_code == 409
    assert action(session, feb).json()["result"]["lines"]["C"]["bank_balance"] == 30
