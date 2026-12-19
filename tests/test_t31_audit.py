from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from test_t23_department import client_for
from test_t23_department import database as db_fixture
from test_t24_payroll import FEB, JAN, MAR, URL, action, command
from test_t24_payroll import session as monthly_session
from test_t30_files import CPF, payload, sample

from kordena_fiscal.cognitive.payroll_advice import advise, overtime_limit

database = db_fixture
session = monthly_session


def review():
    return dict(
        esocial=dict(competence=JAN, deadline="2026-01-15", review="review", receipt="receipt"),
        factor_r=dict(
            scope="reviewed_single_establishment",
            review="book",
            uf="SP",
            opened_month=JAN,
            prior=[],
            months=[dict(competence=JAN, trade=0, services=1000000, evidence="book")],
        ),
    )


def test_injected_anomalies_and_clean_boundary(session):
    body = command()
    body["pay"][0]["fixed"] = 280000
    facts = review()

    def scan():
        res = action(session, dict(body, review=facts), "audit")
        assert res.status_code == 200, res.text[:100]
        assert res.headers["cache-control"] == "no-store"
        report = res.json()["audit"]
        assert report["status"] == "baseline_only" and not report["model_eligible"]
        assert all(s["evidence_ids"] == [report["evidence"]] for s in report["sections"])
        return report["codes"]

    assert scan() == []
    body["pay"][0]["fixed"] = 279999
    assert scan() == ["LOW_FACTOR_R"]
    del facts["esocial"]["receipt"]
    facts["esocial"]["deadline"] = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    body["pay"][0]["fixed"] = 0
    assert scan() == ["ZERO_PAY", "ESOCIAL_RISK", "LOW_FACTOR_R"]
    body["pay"][0].update(hourly_rate=1000, overtime_minutes=2401)
    assert scan() == ["UNUSUAL_OVERTIME", "ESOCIAL_RISK", "LOW_FACTOR_R"]
    assert session.get(URL + "?unit_id=unit").json() == {}


def test_history_and_close(session):
    for month in (JAN, FEB, MAR):
        assert action(session, command(month)).status_code == 200
    body = command("2026-04-01")
    body["pay"][0].update(hourly_rate=1000, overtime_minutes=121)
    row = action(session, body, "audit").json()
    assert row["audit"]["codes"] == ["UNUSUAL_OVERTIME"]
    assert row["audit"]["status"] == "insufficient_basis"
    assert row["digest"] == action(session, body, "preview").json()["digest"]
    saved = action(session, dict(request=body, digest=row["digest"]), "close-reviewed").json()
    assert "audit" not in saved and saved["result"] == row["result"]


def test_afd(session):
    body = payload(sample("A"))
    result = action(session, body, "afd-audit")
    assert result.status_code == 200 and CPF not in result.text and body["afd"] not in result.text
    assert result.json()["audit"]["codes"] == []
    assert result.json()["digest"] == action(session, body, "afd-preview").json()["digest"]


def test_invalid_scope_and_review(session, tmp_path, database):
    path = tmp_path / "limited"
    path.mkdir()
    assert (
        action(client_for(path, database, role="operator"), command(), "audit").status_code == 403
    )
    assert session.post(URL + "/audit?unit_id=unit", json=command()).status_code == 403
    assert (
        session.post(
            URL + "/audit?unit_id=other",
            json=command(),
            headers={"X-CSRF-Token": session.cookies.get("nfcore_csrf")},
        ).status_code
        == 403
    )
    for bad in (
        dict(tenant="other"),
        dict(esocial=dict(review()["esocial"], competence=FEB)),
        dict(esocial=dict(review()["esocial"], deadline="invalid")),
        dict(
            factor_r=dict(
                review()["factor_r"],
                months=[dict(competence=FEB, trade=0, services=1000, evidence="book")],
            )
        ),
    ):
        assert action(session, dict(command(), review=bad), "audit").status_code == 422


@pytest.mark.parametrize(
    "days,expected", [(4, []), (3, ["ESOCIAL_RISK"]), (0, ["ESOCIAL_RISK"]), (-1, ["ESOCIAL_RISK"])]
)
def test_preventive_window(days, expected):
    assert (
        advise([], pending_days=days, below_threshold=False, evidence="a" * 64, gaps=[])["codes"]
        == expected
    )
    assert overtime_limit([60, 60, 3000]) == 180
    assert overtime_limit([]) == 2400


def test_before_rollover(session):
    jan = command()
    jan["pay"][0]["fixed"] = 300000
    assert action(session, jan).status_code == 200
    facts = review()
    facts["esocial"]["competence"] = FEB
    facts["factor_r"]["months"].append(
        dict(competence=FEB, trade=0, services=1000000, evidence="feb")
    )
    row = action(session, dict(command(FEB), review=facts), "audit").json()["audit"]
    assert row["factor_r"] == {"current": "0.3", "following": "0.25"}
    assert row["codes"] == ["LOW_FACTOR_R"]
