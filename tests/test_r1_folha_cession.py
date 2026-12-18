"""R1-FOLHA-042: cessão em que o cessionário paga a remuneração (S-2231 respRemun N).

The cession is a T25 receipt (start and end). With the cessionary paying, the
monthly close (T24) refuses this employer's pay for the ceded days, salário-
família leaves them out and the S-2231 carries respRemun N bound to the receipt.
Synthetic data only; expected day counts are worked out by hand from the calendar.
"""

from datetime import date
from fractions import Fraction

import pytest
from pydantic import ValidationError
from test_r1_folha_esocial_dp import CPF, identity, portal, project, schema_ok, text
from test_t23_department import ITEM, LINK, WORKER
from test_t23_department import database as db_fixture
from test_t24_payroll import action, command
from test_t25_events import ILL, TERM, V, call, issue, pdf, result
from test_t28_portal import URL
from test_t28_reviewed_events import body

from kordena_fiscal.application.monthly_payroll import _active_share
from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.tax.payroll_events import CessionEnd, CessionStart, cession_periods

database = db_fixture
OTHER = "11222333000181"  # synthetic cessionary, another employer root
START = dict(
    kind="cession", start="2026-02-10", cessionary_cnpj=OTHER, payer="cessionary", agreement="t"
)
END = dict(kind="cession_end", start="2026-04-15", agreement="t")


def prior(*events):
    return [dict(facts=issue(e)["facts"]) for e in events]


def test_cession_receipts_carry_no_amount():
    r = result(START)
    assert (r["gross"], r["fgts"], r["net"]) == (0, 0, 0)
    assert "cessionário" in r["details"]["Remuneração durante a cessão"]
    kept = result(dict(START, payer="employer"))
    assert "cedente" in kept["details"]["Remuneração durante a cessão"]
    assert result(END, prior=prior(START))["details"] == {"Último dia da cessão": "2026-04-15"}


def test_cession_order_is_enforced():
    with pytest.raises(Conflict, match="CESSION_NOT_OPEN"):
        result(END)
    with pytest.raises(Conflict, match="CESSION_OPEN"):
        result(dict(START, start="2026-03-01"), prior=prior(START))
    with pytest.raises(Conflict, match="EVENT_ORDER"):  # the end cannot precede the start
        result(dict(END, start="2026-02-09"), prior=prior(START))
    # A new cession after the previous one ended.
    assert result(dict(START, start="2026-05-01"), prior=prior(START, END))["gross"] == 0


def test_events_wait_while_the_cessionary_pays():
    for event in (dict(ILL, start="2026-03-01"), dict(V, start="2026-03-02")):
        with pytest.raises(Conflict, match="CESSION_OPEN"):
            result(event, prior=prior(START))
    # With this employer paying, an illness leave is still calculated here.
    kept = dict(START, payer="employer")
    assert result(dict(ILL, start="2026-03-01"), prior=prior(kept))["gross"] > 0
    # A termination always waits for the end of the cession.
    for payer in ("employer", "cessionary"):
        with pytest.raises(Conflict, match="CESSION_OPEN"):
            result(TERM, prior=prior(dict(START, payer=payer)))
    assert result(TERM, prior=prior(START, dict(END, start="2026-05-31")))["gross"] > 0


def test_only_employees_take_a_cession():
    intern = Contract.model_validate(dict(LINK, kind="intern", start="2024-01-01"))
    with pytest.raises(ValueError):
        result(START, contract=intern)
    with pytest.raises(ValidationError):
        CessionStart.model_validate(dict(START, payer="both"))
    with pytest.raises(ValidationError):
        CessionStart.model_validate(dict(START, cessionary_cnpj="1122233300018"))


def test_cession_periods_pair_start_and_end():
    s = CessionStart.model_validate(START)
    e = CessionEnd.model_validate(END)
    assert cession_periods([s]) == [(s, None)]
    assert cession_periods([s, e]) == [(s, date(2026, 4, 15))]
    with pytest.raises(ValueError):
        cession_periods([s, s])


def test_family_allowance_share_leaves_ceded_days_out():
    c = Contract.model_validate(LINK)
    feb, end = date(2026, 2, 1), date(2026, 2, 28)
    assert _active_share({"C": c}, feb, end) == {"W": Fraction(1)}
    # Ceded from 10 February: 9 of 28 days are this employer's.
    assert _active_share({"C": c}, feb, end, {"C": set(range(10, 29))}) == {"W": Fraction(9, 28)}
    assert _active_share({"C": c}, feb, end, {"C": set(range(1, 29))}) == {"W": Fraction(0)}


def month(c, competence, **line):
    data = command(competence)
    data["pay"] = [dict(data["pay"][0], **line)]
    return action(c, data)


def test_monthly_close_stops_paying_the_ceded_days(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK, ITEM)
    # The employer's own root is refused as cessionary (409, nothing recorded).
    same = issue(dict(START, cessionary_cnpj="12345678000276"), key="same")
    assert call(c, same).status_code == 409
    r = call(c, issue(START, key="ces"))
    assert r.status_code == 200, r.text
    assert "Termo de cessão" in pdf(r.content)
    # February: paid days are 1 to 9 (the cession starts on the 10th).
    assert month(c, "2026-02-01", fixed=60000, working_days=10).status_code == 409
    assert month(c, "2026-02-01", fixed=60000, working_days=9).status_code == 200
    # March is ceded entirely: the contract's line must pay nothing.
    r = month(c, "2026-03-01", fixed=200000)
    assert r.status_code == 409 and "CEDED_CONTRACT" in r.text
    assert month(c, "2026-03-01", fixed=0, commission=1).status_code == 409
    r = month(c, "2026-03-01", fixed=0)
    assert r.status_code == 200, r.text
    # Leaves wait for the end of the cession.
    assert call(c, issue(dict(ILL, start="2026-04-01"), key="ill")).status_code == 409
    r = call(c, issue(END, key="end"))
    assert r.status_code == 200, r.text
    assert "encerramento da cessão" in pdf(r.content)
    # April: back on the 16th, 15 paid days.
    assert month(c, "2026-04-01", fixed=100000, working_days=16).status_code == 409
    assert month(c, "2026-04-01", fixed=100000, working_days=15).status_code == 200


def test_s2231_respremun_n_is_bound_to_the_receipt(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    view = c.get(URL).json()
    (src,) = view["cession_sources"]
    start = body(
        view["profile_sha256"],
        "S-2231",
        **identity(src),
        phase="start",
        start="2026-02-10",
        cessionary_cnpj=OTHER,
        employer_keeps_paying=False,
    )
    with pytest.raises(Conflict):  # no T25 receipt says the cessionary pays
        project(database, start)
    assert call(c, issue(START, key="ces")).status_code == 200
    xml = project(database, start)
    assert text(xml, "respRemun") == ["N"] and text(xml, "cnpjCess") == [OTHER]
    assert text(xml, "cpfTrab") == [CPF]
    for bad in (dict(employer_keeps_paying=True), dict(cessionary_cnpj="11444777000161")):
        with pytest.raises(Conflict):
            project(database, start | bad)
    schema_ok(c, start)
    end = {k: v for k, v in start.items() if k not in ("cessionary_cnpj", "employer_keeps_paying")}
    end |= dict(phase="end", end="2026-04-15")
    with pytest.raises(Conflict):  # the T25 cession is still open
        project(database, end)
    assert call(c, issue(END, key="end")).status_code == 200
    assert text(project(database, end), "dtTermCessao") == ["2026-04-15"]
    with pytest.raises(Conflict):
        project(database, end | dict(end="2026-04-30"))
    schema_ok(c, end)
