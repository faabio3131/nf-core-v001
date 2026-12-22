import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest
from test_t23_department import ITEM, LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture

from kordena_fiscal.application.payroll import Contract
from kordena_fiscal.tax.monthly_payroll import (
    Pay,
    Person,
    Terms,
    calculate,
    components,
    employee_inss,
    withholding,
)

database = db_fixture

TERMS = dict(review="review-1", cpp_bps=2000, rat_bps=200, fap_10000=15000, third_party_bps=580)
PERSON = dict(worker="W", revision=1, prior_social_base=0, dependents=0)
LINE = dict(contract="C", revision=1, rubric="R", rubric_revision=1)
POLICY = Terms(**TERMS)
JAN = "2026-01-01"
FEB = "2026-02-01"
MAR = "2026-03-01"
URL = "/v1/portal/payroll/monthly"


@pytest.mark.parametrize(
    "gross,due",
    [
        (0, 0),
        (1, 0),
        (10000, 750),
        (162099, 12157),
        (162100, 12157),
        (162101, 12157),
        (162200, 12166),
        (290284, 23693),
        (290384, 23705),
        (435427, 41110),
        (435527, 41124),
        (500000, 50150),
        (600000, 64150),
        (847555, 98807),
        (900000, 98807),
    ],
)
def test_progressive_truncated_bands(gross, due):
    assert employee_inss(gross) == due


@pytest.mark.parametrize(
    "gross,due",
    [
        (0, 0),
        (242880, 0),
        (400000, 0),
        (500000, 0),
        (510000, 3581),
        (600000, 38511),
        (700000, 75476),
        (735000, 88413),
        (735001, 88414),
        (800000, 103786),
        (1000000, 156955),
    ],
)
def test_irrf_2026(gross, due):
    assert withholding(gross, employee_inss(gross), Person(**PERSON))["irrf"] == due


@pytest.mark.parametrize(
    "kind,fgts,employee,individual,cpp,rat,third",
    [
        ("clt", 16000, 15568, 0, 40000, 6000, 11600),
        ("intermittent", 16000, 15568, 0, 40000, 6000, 11600),
        ("apprentice", 4000, 15568, 0, 40000, 6000, 11600),
        ("intern", 0, 0, 0, 0, 0, 0),
        ("rpa", 0, 0, 22000, 40000, 0, 0),
        ("pro_labore", 0, 0, 22000, 40000, 0, 0),
    ],
)
def test_kinds(kind, fgts, employee, individual, cpp, rat, third):
    c = Contract.model_validate(dict(LINK, kind=kind))
    r = calculate(POLICY, [Pay(**LINE, fixed=200000)], [Person(**PERSON)], {"C": c})
    t = r["totals"]
    assert (t["fgts"], t["cpp"], t["rat"], t["third_party"]) == (fgts, cpp, rat, third)
    assert r["workers"]["W"]["employee_inss"] == employee
    assert r["workers"]["W"]["individual_inss"] == individual
    assert t["net"] == 200000 - employee - individual
    assert t["qualifying_wages"] == (0 if kind == "intern" else 200000)


@pytest.mark.parametrize(
    "change,gross",
    [
        (dict(fixed=162100), 162100),
        (dict(hourly_rate=3000, regular_minutes=120), 6000),
        (dict(hourly_rate=1000, overtime_minutes=90), 2250),
        (dict(hourly_rate=1000, overtime_minutes=90, overtime_bps=10000), 3000),
        (dict(fixed=200000, hourly_rate=1000, night_minutes=60), 200200),
        (dict(additional=12345), 12345),
        (dict(commission=10000, working_days=20, rest_days=4), 12000),
        (dict(commission=10000, working_days=21, rest_days=4), 11905),
        (dict(hourly_rate=2010, regular_minutes=1), 34),
        (
            dict(
                hourly_rate=1000,
                overtime_minutes=120,
                night_minutes=60,
                working_days=20,
                rest_days=5,
            ),
            4000,
        ),
    ],
)
def test_components(change, gross):
    c = Contract.model_validate(dict(LINK, bases=["fixed", "hourly", "commission"]))
    assert components(Pay(**LINE, **change), c, POLICY)["gross"] == gross


@pytest.mark.parametrize("before,expected", [(0, 98807), (435427, 57697), (847555, 0)])
def test_multiple_links_one_cap_one_ir(before, expected):
    links = {k: Contract.model_validate(dict(LINK, code=k)) for k in ("C", "B")}
    pay = [Pay(**dict(LINE, contract=k), fixed=500000) for k in links]
    people = [Person(**dict(PERSON, prior_social_base=before))]
    r = calculate(POLICY, pay, people, links)
    assert r["totals"]["inss"] == expected
    assert r["totals"]["irrf"] == withholding(1000000, expected, people[0])["irrf"]
    assert calculate(POLICY, pay[::-1], people, links) == r


def test_deduction_choice_and_external_ceiling():
    w = Person(**dict(PERSON, dependents=2))
    assert withholding(800000, 92150, w)["deduction"] == 130068
    assert withholding(400000, 0, w)["deduction"] == 60720
    pay = [Pay(**LINE, fixed=800000), Pay(**dict(LINE, contract="B"), fixed=100000)]
    links = {
        "C": Contract.model_validate(LINK),
        "B": Contract.model_validate(dict(LINK, code="B", kind="rpa")),
    }
    r = calculate(POLICY, pay, [w], links)
    assert r["workers"]["W"]["individual_inss"] == 5231


def command(month=JAN):
    return dict(
        competence=month,
        revision=0,
        terms=TERMS,
        pay=[dict(LINE, fixed=200000)],
        people=[PERSON],
        wages_paid=dict(month=month, evidence="bank"),
    )


def action(c, body, op="close"):
    return c.post(
        URL + "/" + op + "?unit_id=unit",
        json=body,
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )


@pytest.fixture
def session(database, tmp_path):
    c = client_for(tmp_path, database)
    for item in (WORKER, LINK, ITEM):
        assert send(c, item).status_code == 200
    return c


def test_end_to_end_automatic_feed(session, database, tmp_path):
    c = session
    jan = dict(
        command(),
        fgts_paid=dict(month=FEB, evidence="fgts"),
        cpp_paid=dict(month=FEB, evidence="cpp"),
    )
    for body in [jan, command(FEB), command(MAR)]:
        result = action(c, body)
        assert result.status_code == 200, result.text
        assert action(c, body).json() == result.json()
    read = c.get(URL + "?unit_id=unit")
    assert read.headers["cache-control"] == "no-store"
    assert read.json()[JAN]["feed"]["payroll"] == 200000
    assert read.json()[FEB]["feed"]["payroll"] == 256000
    req = dict(
        scope="reviewed_single_establishment",
        review="attested",
        uf="SP",
        opened_month=JAN,
        prior=[],
        months=[
            dict(competence=m, trade=0, services=800000, evidence="book") for m in [JAN, FEB, MAR]
        ],
    )
    r = action(c, req, "factor-r")
    assert r.status_code == 200, r.text
    assert r.json()["factor_payroll_cents"] == 456000
    assert r.json()["annex"] == "III"
    assert r.json()["history"][1]["real_payroll_expense_excluding_employer"] == 216000
    q = json.loads((Path(__file__).parent / "tax/fixtures/t11_reviewed_example.json").read_text())[
        "facts"
    ]
    before = q["real_accounting_result"]
    r = action(
        c, dict(scope="reviewed_single_establishment_before_payroll", quarter=q), "lucro-real"
    )
    assert r.status_code == 200, r.text
    assert r.json()["real_accounting_result"] == before - 3 * 273600
    assert r.json()["simulation"]["advisory_only"]
    foreign = tmp_path / "other"
    foreign.mkdir()
    other = client_for(foreign, database, tenant="other")
    assert other.get(URL + "?unit_id=unit").json() == {}
    assert action(other, req, "factor-r").status_code == 409
    assert other.get(URL + "?unit_id=other").status_code == 403
    assert c.post(URL + "/close?unit_id=unit", json=jan).status_code == 403
    with database._raw_pool.connection() as db:
        assert db.execute("SELECT count(*) FROM fm_dp_monthly").fetchone() == (3,)


def test_reject_and_revise(session, database):
    from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment

    c = session
    for change in [
        dict(tenant="not-authority"),
        dict(competence="2027-01-01"),
        dict(revision=True),
        dict(pay=[dict(LINE, fixed=-1)]),
        dict(pay=[dict(LINE, fixed=12.3)]),
        dict(pay=[LINE, LINE]),
        dict(pay=[dict(LINE, commission=1)]),
        dict(people=[PERSON, PERSON]),
    ]:
        assert action(c, dict(command(), **change)).status_code == 422
    for key in ["revision", "rubric_revision"]:
        assert action(c, dict(command(), pay=[dict(LINE, **{key: 2})])).status_code == 409
    assert action(c, command()).json()["revision"] == 1

    def update(n):
        return action(c, dict(command(), revision=1, pay=[dict(LINE, fixed=n)])).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(update, [100000, 200000])) == [200, 409]
    scope = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "trace", "fm-nfcore")
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        database.payroll(scope, "operator") as store,
    ):
        store.conn.execute("DELETE FROM fm_dp_monthly")


@pytest.mark.parametrize(
    "bps,expected", [(1000, 16210), (2000, 32420), (4000, 64840), (3000, 48630)]
)
def test_risk_reviewed_base(bps, expected):
    line = Pay(**LINE, fixed=162100, risk_base=162100, risk_bps=bps)
    assert components(line, Contract.model_validate(LINK), POLICY)["gross"] == 162100 + expected


def test_combined_premiums():
    line = Pay(
        **LINE, hourly_rate=1000, night_minutes=60, overtime_minutes=60, night_overtime_minutes=60
    )
    assert components(line, Contract.model_validate(LINK), POLICY)["gross"] == 1800


def test_payment_evidence_and_scope(session, tmp_path, database):
    c = session
    assert (
        action(c, dict(command(FEB), cpp_paid=dict(month=JAN, evidence="prior"))).status_code == 409
    )
    assert action(c, dict(command(), wages_paid=None)).status_code == 200
    assert c.get(URL + "?unit_id=unit").json()[JAN]["feed"]["payroll"] == 0
    assert action(c, dict(command(), revision=1)).status_code == 200
    assert c.get(URL + "?unit_id=unit").json()[JAN]["feed"]["payroll"] == 200000
    assert action(c, dict(command(), pay=[dict(LINE, fixed=200001)])).status_code == 409
    sub = tmp_path / "limited"
    sub.mkdir()
    other = client_for(sub, database, role="operator")
    assert other.get(URL + "?unit_id=unit").status_code == 403
    assert action(other, command()).status_code == 403
    assert (
        action(
            c,
            dict(command(), terms=dict(TERMS, cpp_bps=0, rat_bps=0, third_party_bps=0), revision=2),
        ).json()["result"]["totals"]["employer"]
        == 0
    )


def test_preview_and_empty_month(database, tmp_path):
    c = client_for(tmp_path, database)
    body = dict(command(), pay=[], people=[], wages_paid=None)
    assert action(c, body).status_code == 409
    empty = dict(body, no_activity_review="checked")
    preview = action(c, empty, "preview").json()
    assert preview["result"]["totals"]["expense"] == 0
    assert c.get(URL + "?unit_id=unit").json() == {}
    assert action(c, empty).json()["digest"] == preview["digest"]


def test_day_and_worker_revisions(session):
    c = session
    assert action(c, dict(command(), people=[dict(PERSON, revision=2)])).status_code == 409
    assert (
        action(c, dict(command(), pay=[dict(LINE, working_days=28, rest_days=4)])).status_code
        == 422
    )
    assert action(c, dict(command(), no_activity_review="invalid")).status_code == 409
    assert (
        action(
            c,
            dict(
                command(),
                pay=[dict(LINE, working_days=26, rest_days=4)],
                competence=FEB,
                wages_paid=None,
            ),
        ).status_code
        == 409
    )


def test_year_boundary_cash_not_competence(session):
    dec = "2026-12-01"
    jan = "2027-01-01"
    body = command(dec)
    assert action(session, body).status_code == 200
    proof = dict(month=jan, evidence="bank-jan")
    change = dict(body, revision=1, wages_paid=proof, fgts_paid=proof, cpp_paid=proof)
    assert action(session, change).status_code == 200
    row = session.get(URL + "?unit_id=unit").json()[dec]
    assert row["feed"]["payroll"] == 0
    assert row["request"]["cpp_paid"] == proof
    assert action(session, command(jan)).status_code == 422
    for bad in ("2027-13-01", "2027-01-02", "2027-1-01", "2026-02-29"):
        assert action(session, dict(change, wages_paid=dict(proof, month=bad))).status_code == 422
