from io import BytesIO
from zipfile import ZipFile

from pypdf import PdfReader
from test_t23_department import LINK, client_for, send
from test_t23_department import database as db_fixture
from test_t24_payroll import JAN, action, command
from test_t24_payroll import session as monthly_session
from test_t29_obligations import post

database = db_fixture
session = monthly_session


def test_monthly_archive(session, database, tmp_path):
    query = dict(competence=JAN)
    assert post(session, query, "payslips").status_code == 409
    closed = action(session, command()).json()
    assert post(session, dict(query, net=1), "payslips").status_code == 422
    assert post(session, query, "payslips", unit="other").status_code == 403
    other = client_for(tmp_path / "other", database, tenant="other")
    assert post(other, query, "payslips").status_code == 409
    op = client_for(tmp_path / "op", database, role="operator")
    assert post(op, query, "payslips").status_code == 403
    for _ in range(2):
        response = post(session, query, "payslips")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        with ZipFile(BytesIO(response.content)) as z:
            assert z.namelist() == ["holerite-0001.pdf"]
            text = PdfReader(BytesIO(z.read(z.namelist()[0]))).pages[0].extract_text()
            assert "1.844,32" in text and "155,68" in text and "2.000,00" in text
            assert closed["digest"] in text and "Trabalhador W" in text
    assert send(session, dict(LINK, name="Alterado"), revision=1).status_code == 200
    assert post(session, query, "payslips").status_code == 409


def test_multiple_workers_and_contracts(session):
    from test_t23_department import WORKER

    for record in (
        dict(WORKER, code="W2"),
        dict(LINK, code="C2", worker="W2"),
        dict(LINK, code="C3"),
    ):
        assert send(session, record).status_code == 200
    body = command()
    body["people"].append(dict(body["people"][0], worker="W2"))
    body["pay"].extend(
        [
            dict(body["pay"][0], contract="C2", fixed=300000),
            dict(body["pay"][0], contract="C3", fixed=50000),
        ]
    )
    assert action(session, body).status_code == 200
    response = post(session, dict(competence=JAN), "payslips")
    assert response.status_code == 200
    with ZipFile(BytesIO(response.content)) as archive:
        assert len(archive.namelist()) == 2
        first, second = [
            PdfReader(BytesIO(archive.read(name))).pages[0].extract_text()
            for name in archive.namelist()
        ]
        assert "2.500,00" in first and "W2" not in first
        assert "3.000,00" in second and "Trabalhador W2" in second
