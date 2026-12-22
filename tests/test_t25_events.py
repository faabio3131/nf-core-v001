from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from zipfile import ZipFile

import psycopg
import pytest
from pypdf import PdfReader
from test_t23_department import LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture

from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.application.payroll_events import evaluate
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.tax.payroll_events import Event, annual_months, entitlement, twelfths

database = db_fixture
BASE = "/v1/portal/payroll/events/"
PERSON = dict(worker="W", revision=1, dependents=0, prior_social_base=0)
IDENTITY = dict(
    employer="Empresa de teste",
    cnpj="12345678000195",
    address="Rua A, 1, SP",
    employee_address="Rua B, 2, SP",
    cpf="52998224725",
    ctps="digital",
    birth="1990-02-02",
    mother="Nome sintético",
    pis="123",
    cnae="1234567",
    location="São Paulo",
)
C = Contract.model_validate(dict(LINK, start="2024-01-01"))
V = dict(
    kind="individual",
    start="2026-03-02",
    days=30,
    acquisition="2025-01-01",
    absences=0,
    sell=0,
    notice="2026-01-15",
    calendar_review="calendar",
    rest_and_holidays=[],
)
FIRST = dict(kind="first", start="2026-11-30", excluded_months=[])
SECOND = dict(kind="second", start="2026-12-18", excluded_months=[])
ILL = dict(
    kind="illness", start="2026-03-01", days=20, episode="episode", medical_reference="review"
)
TERM = dict(
    kind="dismissal",
    start="2026-06-15",
    notice="indemnified",
    notice_date="2026-06-15",
    balance_days=15,
    vacation_cycle="2026-01-01",
    earned_days=30,
    overdue_days=0,
    absences=0,
    fgts_termination_base=1095000,
    fund_statement="fund",
    excluded_months=[],
    category_code="01",
    union="Sindicato exemplo",
    cause_code="SJ2",
)


def issue(event, key="evt", salary=300000, code="C", worker="W"):
    return dict(
        key=key,
        identity=IDENTITY,
        facts=dict(
            contract=code,
            contract_revision=1,
            person=dict(PERSON, worker=worker),
            review="checked",
            salary=salary,
            variable_average=0,
            event=event,
        ),
    )


def result(event, salary=300000, contract=C, prior=()):
    return evaluate(
        Event.model_validate(issue(event, salary=salary)["facts"]), contract, list(prior)
    )


@pytest.mark.parametrize(
    "absent,days",
    [(0, 30), (5, 30), (6, 24), (14, 24), (15, 18), (23, 18), (24, 12), (32, 12), (33, 0)],
)
def test_entitled(absent, days):
    assert entitlement(absent) == days


@pytest.mark.parametrize(
    "end,months",
    [
        ("2026-01-14", 0),
        ("2026-01-15", 1),
        ("2026-02-14", 1),
        ("2026-02-15", 2),
        ("2026-12-31", 12),
    ],
)
def test_fraction(end, months):
    start = date(2026, 1, 1)
    assert annual_months(start, date.fromisoformat(end), []) == months
    assert twelfths(start, date.fromisoformat(end)) == months


def test_reference_vacation_and_sale():
    assert result(V, 100000)["gross"] == 133333
    pay = result(dict(V, days=20, sell=10, agreement="request"))
    assert pay["gross"] == 400000 and pay["credits"]["Abono pecuniário"] == 100000
    assert pay["details"]["Saldo em dias"] == 0
    assert pay["details"]["Limite para pagamento"] == "2026-02-28"
    assert result(dict(V, acquisition="2024-01-01"))["gross"] == 800000


@pytest.mark.parametrize(
    "changes",
    [
        {"days": 4},
        {"days": 27},
        {"days": 20, "sell": 10},
        {"days": 21, "sell": 9, "agreement": "ok"},
        {"absences": 33},
        {"notice": "2026-02-28"},
        {"rest_and_holidays": ["2026-03-04"]},
        {"acquisition": "2026-01-01"},
        {"kind": "collective"},
        {"kind": "collective", "days": 9, "group": "g"},
    ],
)
def test_reject_bad_vacations(changes):
    with pytest.raises(ValueError):
        result(dict(V, **changes))


def test_split_and_collective():
    early = dict(V, days=14)
    later = dict(V, start="2026-07-01", days=16)
    row = dict(facts=issue(early)["facts"])
    assert result(later, prior=[row])["details"]["Saldo em dias"] == 0
    with pytest.raises(Conflict):
        result(early, prior=[row])
    new = Contract.model_validate(LINK)
    v = dict(V, start="2026-03-01", kind="collective", days=10, group="g", acquisition="2026-01-01")
    r = result(v, contract=new)
    assert r["credits"]["Licença remunerada"] == 50000
    assert r["details"]["Novo período aquisitivo"] == "2026-03-01"


@pytest.mark.parametrize("days,paid", [(1, 1), (14, 14), (15, 15), (16, 15), (60, 15)])
def test_leave(days, paid):
    r = result(dict(ILL, days=days))
    assert r["gross"] == paid * 10000
    assert r["details"]["Dias a encaminhar ao INSS"] == days - paid


def test_linked_leave_and_accident():
    old = dict(facts=issue(dict(ILL, days=10))["facts"])
    assert result(dict(ILL, start="2026-04-01"), prior=[old])["gross"] == 50000
    assert result(dict(ILL, start="2026-06-01"), prior=[old])["gross"] == 150000
    assert result(dict(ILL, kind="accident"))["fgts"] == 16000
    assert result(ILL)["fgts"] == 12000


def test_bonus():
    r = result(FIRST)
    assert r["net"] == 150000 and r["fgts"] == 12000
    old = dict(facts=issue(FIRST)["facts"], result=r)
    other = result(SECOND, prior=[old])
    assert other["gross"] == 300000 and other["net"] == 125142
    assert other["fgts"] == 12000
    with pytest.raises(Conflict):
        result(FIRST, prior=[old])
    with pytest.raises(ValueError):
        result(SECOND)
    with pytest.raises(ValueError):
        result(dict(SECOND, external_advance=150000))
    assert (
        result(dict(SECOND, external_advance=120000, advance_evidence="book", excluded_months=[5]))[
            "gross"
        ]
        == 275000
    )


@pytest.mark.parametrize(
    "kind,notice,fine,days,value",
    [
        ("dismissal", "indemnified", 438000, 36, 360000),
        ("agreement", "indemnified", 219000, 36, 180000),
        ("cause", "none", 0, 0, 0),
        ("resignation", "worked", 0, 0, 0),
        ("expiry", "none", 0, 0, 0),
        ("resignation", "unserved", 0, 0, 0),
        ("dismissal", "worked", 438000, 0, 0),
    ],
)
def test_trct(kind, notice, fine, days, value):
    r = result(dict(TERM, kind=kind, notice=notice))
    assert r["credits"]["50 Saldo salarial"] == 150000
    assert r["credits"]["69 Aviso indenizado"] == value
    assert r["details"]["Dias projetados"] == days and r["fgts_fine"] == fine
    assert r["net"] == r["gross"] - r["withheld"]
    assert r["details"]["Prazo rescisório"] == "2026-06-25"
    if kind == "cause":
        assert "13º salário" not in r["credits"]


def test_long_service_and_year_boundary():
    c = Contract.model_validate(dict(LINK, start="1998-01-01"))
    r = result(dict(TERM, start="2026-12-18"), contract=c)
    assert r["details"]["Dias projetados"] == 90
    assert r["credits"]["13º projetado no ano seguinte"] == 75000


@pytest.fixture
def client(database, tmp_path):
    c = client_for(tmp_path, database)
    for obj in [WORKER, dict(LINK, start="2024-01-01")]:
        assert send(c, obj).status_code == 200
    return c


def call(c, *items, op="issue"):
    return c.post(
        BASE + op + "?unit_id=unit",
        json={"events": items},
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )


def pdf(content):
    return " ".join(p.extract_text() for p in PdfReader(BytesIO(content)).pages)


@pytest.mark.parametrize(
    "event,heading",
    [
        (V, "Recibo de férias"),
        (FIRST, "primeira parcela"),
        (ILL, "Termo de afastamento"),
        (TERM, "TRCT"),
    ],
)
def test_issue_and_reprint(client, database, event, heading):
    item = issue(event)
    preview = call(client, item, op="preview")
    assert preview.status_code == 200, preview.text
    with database._raw_pool.connection() as db:
        assert db.execute("SELECT count(*) FROM fm_dp_events").fetchone() == (0,)
    for _ in range(2):
        r = call(client, item)
        assert r.status_code == 200
        assert r.headers["cache-control"] == "no-store"
        text = pdf(r.content)
        assert heading in text and "Trabalhador ou representante" in text
        assert preview.json()["rows"][0]["digest"] in text
    assert call(client, issue(event, salary=301000)).status_code == 409
    with database._raw_pool.connection() as db:
        payloads = db.execute("SELECT payload,actor FROM fm_dp_events").fetchall()
        assert len(payloads) == 1 and payloads[0][1] == "operator"
        assert IDENTITY["cpf"] not in str(payloads)


def test_collective_atomic(client, database):
    v = dict(V, kind="collective", group="north")
    first = issue(v)
    second = issue(v, key="second", code="D", worker="Y")
    assert call(client, first, second).status_code == 409
    with database._raw_pool.connection() as db:
        assert db.execute("SELECT count(*) FROM fm_dp_events").fetchone() == (0,)
    assert send(client, dict(WORKER, code="Y", name="Outro trabalhador")).status_code == 200
    assert send(client, dict(LINK, code="D", worker="Y", start="2024-01-01")).status_code == 200
    second["identity"] = dict(IDENTITY, cpf="11144477735")
    data = call(client, first, second)
    assert data.status_code == 200
    with ZipFile(BytesIO(data.content)) as z:
        assert len(z.namelist()) == 2
        assert "Outro trabalhador" not in pdf(z.read(z.namelist()[0]))
        assert "Outro trabalhador" in pdf(z.read(z.namelist()[1]))


def test_cross_tenant_concurrent_replay_and_permissions(client, database, tmp_path):
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(lambda _: call(client, issue(FIRST)).status_code, range(2))) == [
            200,
            200,
        ]
    assert call(client, issue(SECOND, key="dec")).status_code == 200
    other = tmp_path / "other"
    other.mkdir()
    c = client_for(other, database, tenant="other")
    assert call(c, issue(FIRST)).status_code == 409
    for unit in ["other", "unit"]:
        assert (
            client.post(BASE + "issue?unit_id=" + unit, json={"events": [issue(FIRST)]}).status_code
            == 403
        )
    scope = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "read", "fm-nfcore")
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        database.payroll(scope, "operator") as store,
    ):
        store.conn.execute("DELETE FROM fm_dp_events")
    other2 = tmp_path / "denied"
    other2.mkdir()
    assert call(client_for(other2, database, role="operator"), issue(FIRST)).status_code == 403


def test_december_termination_does_not_pay_bonus_twice(client):
    assert call(client, issue(FIRST)).status_code == 200
    assert call(client, issue(SECOND, key="second")).status_code == 200
    dec = dict(TERM, start="2026-12-22", notice_date="2026-12-22")
    item = issue(dec, key="exit")
    r = call(client, item, op="preview").json()["rows"][0]["result"]
    assert "13º salário" not in r["credits"]
    assert "INSS 13º" not in r["deductions"]
    assert call(client, item).status_code == 200
    records = client.get("/v1/portal/payroll?unit_id=unit").json()["records"]
    link = next(x for x in records if x["record"]["category"] == "contract")
    assert link["revision"] == 2 and link["record"]["end"] == dec["start"]
    assert call(client, item).status_code == 200


def test_december_hire():
    c = Contract.model_validate(dict(LINK, start="2026-12-01"))
    assert result(SECOND, contract=c)["gross"] == 25000


def test_employer_must_match_scope(client):
    for bad in ({"employer": "Outra"}, {"cnpj": "11222333000181"}, {"cnae": "7654321"}):
        item = issue(V)
        item["identity"] = dict(IDENTITY, **bad)
        assert call(client, item).status_code == 409


def test_no_repeated_or_overlapping_vacation(client):
    assert call(client, issue(V)).status_code == 200
    assert call(client, issue(V, key="dup")).status_code == 409
    assert call(client, issue(dict(V, start="2026-07-01"), key="next")).status_code == 422


def test_reference_trct_net_and_fund_separation():
    # R$ 1.500 + 3.600 + 1.750 + 1.750 + 3.000 + 1.583,33 less INSS on each base.
    r = result(TERM)
    assert r["credits"]["13º salário"] == r["credits"]["65 Férias proporcionais"] == 175000
    assert r["gross"] == 1318333
    assert r["deductions"]["112.1 INSS"] == 11250
    assert r["deductions"]["INSS 13º"] == 13318
    assert r["net"] == 1293765
    assert r["fgts"] == 54800
    assert r["fgts_fine"] == 438000


def test_overlapping_acquisitions_cannot_restore_used_days():
    row = dict(facts=issue(V)["facts"])
    with pytest.raises(ValueError):
        result(dict(V, acquisition="2025-02-01", start="2026-08-03"), prior=[row])


def test_historical_profile_reprint(client, monkeypatch):
    from test_t23_department import Units

    original = issue(FIRST)
    assert call(client, original).status_code == 200
    monkeypatch.setattr(
        Units, "payroll_employer", lambda self, scope: (IDENTITY["cnpj"], "Nova", "7654321")
    )
    assert call(client, original).status_code == 200
    assert call(client, issue(SECOND, key="dec")).status_code == 409
    changed = dict(original, identity=dict(IDENTITY, employer="Nova", cnae="7654321"))
    assert call(client, changed).status_code == 409
    monkeypatch.setattr(
        Units, "payroll_employer", lambda self, scope: ("11222333000181", "Nova", "7654321")
    )
    assert call(client, original).status_code == 409


def test_document_charset(client):
    bad = dict(issue(V), identity=dict(IDENTITY, address="Rua 東京"))
    for op in ("preview", "issue"):
        assert call(client, bad, op=op).status_code == 422
    good = dict(issue(V), identity=dict(IDENTITY, address="Rua O’Connor – 1"))
    assert call(client, good, op="preview").status_code == 200
    assert "O’Connor – 1" in pdf(call(client, good).content)
