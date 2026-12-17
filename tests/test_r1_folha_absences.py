"""R1-FOLHA-012: licença-maternidade, licença-paternidade e licença não remunerada.

Expected amounts are worked out by hand: salary R$ 3.000,00, commercial month
of 30 days, FGTS 8% (2% for apprentices, Lei 8.036 art. 15 §7). Synthetic data.
"""

import pytest
from pydantic import ValidationError
from test_t25_events import IDENTITY, ILL, C, V, call, client, issue, pdf, result  # noqa: F401
from test_t25_events import database as db_fixture

from kordena_fiscal.application.payroll import Contract
from kordena_fiscal.tax.payroll_events import Absence

database = db_fixture

MATERNITY = dict(kind="maternity", start="2026-04-01", days=120, evidence="certidao")
PATERNITY = dict(kind="paternity", start="2026-04-01", days=5, evidence="certidao")
UNPAID = dict(kind="unpaid", start="2026-04-01", days=10, evidence="pedido")


def test_maternity_120_days_is_compensable_with_fgts():
    r = result(MATERNITY)
    # 3.000 x 120/30 = 12.000,00; FGTS 8% = 960,00.
    assert r["credits"] == {"Salário-maternidade (compensável)": 1200000}
    assert (r["gross"], r["fgts"]) == (1200000, 96000)
    assert r["details"]["Fim"] == "2026-07-29"
    assert "Tema 72" in r["details"]["Contribuição patronal"]


def test_maternity_empresa_cidada_extension_is_not_compensable():
    r = result(dict(MATERNITY, days=180, extension="adesao-empresa-cidada"))
    assert r["credits"] == {
        "Salário-maternidade (compensável)": 1200000,
        "Prorrogação Empresa Cidadã (não compensável)": 600000,
    }
    assert r["fgts"] == 144000


def test_paternity_with_and_without_extension():
    r = result(PATERNITY)
    assert (r["credits"], r["fgts"]) == ({"Licença-paternidade": 50000}, 4000)
    r = result(dict(PATERNITY, days=20, extension="adesao"))
    assert r["credits"]["Prorrogação Empresa Cidadã (não compensável)"] == 150000
    assert (r["gross"], r["fgts"]) == (200000, 16000)


def test_miscarriage_two_weeks_compensable():
    # 3.000 x 14/30 = 1.400,00; FGTS 8% = 112,00.
    r = result(dict(kind="miscarriage", start="2026-04-01", days=14, evidence="atestado"))
    assert r["gross"] == 140000 and r["fgts"] == 11200
    assert r["details"]["Fim"] == "2026-04-14"
    with pytest.raises(ValidationError):
        Absence.model_validate(
            dict(kind="miscarriage", start="2026-04-01", days=14, evidence="a", extension="x")
        )


def test_unpaid_leave_suspends_pay_and_fgts():
    r = result(UNPAID)
    assert (r["gross"], r["fgts"], r["net"]) == (0, 0, 0)
    assert r["details"]["Fim"] == "2026-04-10"


def test_apprentice_maternity_uses_two_percent_fgts():
    apprentice = Contract.model_validate(dict(C.model_dump(mode="json"), kind="apprentice"))
    assert result(MATERNITY, contract=apprentice)["fgts"] == 24000


@pytest.mark.parametrize(
    "event",
    [
        dict(MATERNITY, days=119),
        dict(MATERNITY, days=180),
        dict(MATERNITY, extension="adesao"),
        dict(PATERNITY, days=20),
        dict(UNPAID, extension="adesao"),
    ],
)
def test_reject_irregular_periods(event):
    with pytest.raises(ValidationError):
        Absence.model_validate(event)


def test_absence_overlaps_are_rejected():
    from kordena_fiscal.application.payroll import Conflict

    old = dict(facts=issue(MATERNITY)["facts"])
    with pytest.raises(Conflict, match="EVENT_OVERLAP"):
        result(dict(ILL, start="2026-05-01"), prior=[old])
    assert result(dict(ILL, start="2026-08-01"), prior=[old])["gross"] == 150000


def test_illness_event_facts_unchanged():
    """The certified illness event keeps its fields; the new kinds live in Absence."""
    assert set(issue(ILL)["facts"]["event"]) == {
        "kind",
        "start",
        "days",
        "episode",
        "medical_reference",
    }
    assert result(ILL)["fgts"] == 12000


@pytest.mark.parametrize(
    "event,heading",
    [
        (MATERNITY, "licença-maternidade"),
        (PATERNITY, "licença-paternidade"),
        (UNPAID, "licença não remunerada"),
    ],
)
def test_issue_absence_document_through_portal(client, database, event, heading):  # noqa: F811
    item = issue(event)
    for _ in range(2):
        r = call(client, item)
        assert r.status_code == 200, r.text
        assert heading in pdf(r.content)
    assert IDENTITY["cpf"] not in heading
