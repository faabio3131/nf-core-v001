"""R1-FOLHA bloco D: INSS, férias, 13º, ASO, estabilidades, maternidade e CAT.

Synthetic data only. Day counts worked out by hand from the calendar.
"""

from datetime import date

import pytest
from pydantic import ValidationError
from test_r1_folha_esocial_dp import portal, project, schema_ok, text
from test_r1_folha_esocial_sst import CAT, bound
from test_t23_department import LINK, WORKER
from test_t23_department import database as db_fixture
from test_t25_events import FIRST, ILL, SECOND, TERM, V, issue, result

from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.tax import payroll_events as pe

database = db_fixture
RECEIPT = "1.1.0000000000000000001"


def row(event, key, prior=()):
    return dict(facts=issue(event, key=key)["facts"], result=result(event, prior=list(prior)))


# --- D1: CLT art. 133, IV --------------------------------------------------------------


def test_vacation_forfeited_after_more_than_six_months_of_inss_benefit():
    # Leave from 01/02/2025: the INSS pays from day 16, so 195 days -> 180 INSS days.
    kept = row(dict(ILL, start="2025-02-01", days=195), "l1")
    assert result(V, prior=[kept])["gross"] > 0
    lost = row(dict(ILL, start="2025-02-01", days=196), "l1")
    with pytest.raises(Conflict, match="VACATION_FORFEITED_INSS"):
        result(V, prior=[lost])


# --- D2: 13º pago pelo INSS (Lei 8.213 art. 40) ----------------------------------------


def test_benefit_months_follow_the_fifteen_day_rule():
    span = (date(2026, 3, 16), date(2026, 6, 28))
    # March: 15 employer days (counts); April and May: none; June: 2 employer days.
    assert pe.benefit_months(2026, [span]) == [4, 5, 6]
    assert pe.inss_days(pe.Leave(**ILL), 15) == (date(2026, 3, 16), date(2026, 3, 20))
    assert pe.inss_days(pe.Leave(**(ILL | dict(days=15))), 15) is None


def test_13th_leaves_out_the_months_paid_by_the_inss():
    leave = row(dict(ILL, days=120), "l1")
    first = row(FIRST, "f1", [leave])
    auto = result(SECOND, prior=[leave, first])
    assert auto["details"]["Meses do 13º pagos pelo INSS"] == "4,5,6"
    manual = result(dict(SECOND, excluded_months=[4, 5, 6]), prior=[first])
    assert auto["gross"] == manual["gross"] < result(SECOND, prior=[first])["gross"]


# --- D3: NR-7 item 7.5.9 ---------------------------------------------------------------


def test_return_exam_alert_from_thirty_days():
    assert "Exame de retorno (ASO)" not in result(dict(ILL, days=29))["details"]
    aso = result(dict(ILL, days=30))["details"]["Exame de retorno (ASO)"]
    assert "2026-03-31" in aso and "NR-7" in aso


# --- D4: Lei 8.213 art. 118 ------------------------------------------------------------


def test_accident_stability_blocks_dismissal_for_twelve_months():
    accident = row(dict(ILL, kind="accident", start="2026-01-05", days=60), "a1")
    # INSS pays 20/01 to 05/03; stability until 12 months after 06/03.
    assert accident["result"]["details"]["Estabilidade acidentária até"] == "2027-03-06"
    for kind in ("dismissal", "agreement"):
        with pytest.raises(Conflict, match="STABILITY_ACCIDENT"):
            result(dict(TERM, kind=kind), prior=[accident])
    resignation = dict(TERM, kind="resignation", notice="worked", cause_code="SJ1")
    assert result(resignation, prior=[accident])["gross"] > 0
    short = row(dict(ILL, kind="accident", start="2026-01-05", days=15), "a2")
    assert result(TERM, prior=[short])["gross"] > 0  # no INSS benefit, no stability


# --- D5: ADCT art. 10, II, b, e maternidade ---------------------------------------------

PREGNANT = dict(kind="pregnancy", start="2026-02-01", evidence="exame")
MATERNITY = dict(kind="maternity", start="2026-03-10", days=120, evidence="certidao",
                 birth="2026-03-10")


def test_pregnancy_stability_until_five_months_after_birth():
    pregnant = row(PREGNANT, "g1")
    assert pregnant["result"]["gross"] == 0
    with pytest.raises(Conflict, match="STABILITY_PREGNANCY"):
        result(TERM, prior=[pregnant])
    birth = row(MATERNITY, "m1", [pregnant])
    assert birth["result"]["details"]["Estabilidade gestante até"] == "2026-08-10"
    on_the_limit = dict(TERM, start="2026-08-10", notice_date="2026-08-10", balance_days=10)
    with pytest.raises(Conflict, match="STABILITY_PREGNANCY"):
        result(on_the_limit, prior=[pregnant, birth])
    after = dict(TERM, start="2026-08-11", notice_date="2026-08-11", balance_days=11)
    assert result(after, prior=[pregnant, birth])["gross"] > 0
    resignation = dict(TERM, kind="resignation", notice="worked", cause_code="SJ1")
    assert result(resignation, prior=[pregnant])["gross"] > 0


def test_a_recorded_birth_protects_without_the_pregnancy_event():
    # Codex review of PR #731: 10/03 birth, 120 days of leave, dismissal on 01/08.
    birth = row(MATERNITY, "m1")
    august = dict(TERM, start="2026-08-01", notice_date="2026-08-01", balance_days=1)
    with pytest.raises(Conflict, match="STABILITY_PREGNANCY"):
        result(august, prior=[birth])
    later = dict(TERM, start="2026-08-11", notice_date="2026-08-11", balance_days=11)
    assert result(later, prior=[birth])["gross"] > 0


def test_the_latest_pregnancy_is_the_protected_one():
    # Codex review of PR #731: confirmations in February and October, March birth.
    pregnant = row(PREGNANT, "g1")
    birth = row(MATERNITY, "m1", [pregnant])
    again = row(dict(PREGNANT, start="2026-10-01"), "g2", [pregnant, birth])
    november = dict(TERM, start="2026-11-16", notice_date="2026-11-16", balance_days=16,
                    vacation_cycle="2026-01-01")
    with pytest.raises(Conflict, match="STABILITY_PREGNANCY"):
        result(november, prior=[pregnant, birth, again])
    assert result(november, prior=[pregnant, birth])["gross"] > 0


@pytest.mark.parametrize(
    "fields,days",
    [
        (dict(), 120),
        (dict(discharge="2026-03-24"), 120),  # 14 days in hospital: no extension
        (dict(discharge="2026-03-25"), 135),  # Lei 15.222/2025: 15 days more
        (dict(medical_extension_days=14, medical_evidence="atestado"), 134),
        (dict(start="2026-02-24", medical_extension_days=28, medical_evidence="a"), 148),
    ],
)
def test_maternity_period_is_flexible(fields, days):
    absence = pe.Absence(**(MATERNITY | fields | dict(days=days)))
    assert absence.legal_days() == days
    assert pe.Absence(**(MATERNITY | fields | dict(days=days + 60, extension="cidada")))
    with pytest.raises(ValidationError):
        pe.Absence(**(MATERNITY | fields | dict(days=days + 1)))


@pytest.mark.parametrize(
    "fields",
    [
        dict(medical_extension_days=14),  # extension without the medical certificate
        dict(medical_evidence="atestado"),
        dict(discharge="2026-03-09"),  # discharge before the birth
        dict(start="2026-02-09"),  # more than 28 days before the birth
        dict(start="2026-03-11"),  # after the birth
    ],
)
def test_maternity_facts_are_checked(fields):
    with pytest.raises(ValidationError):
        pe.Absence(**(MATERNITY | fields))
    with pytest.raises(ValidationError):
        pe.Absence(kind="paternity", start="2026-03-10", days=5, evidence="x", birth="2026-03-10")


# --- D7: Lei 8.213 art. 86 -------------------------------------------------------------


def test_accident_allowance_is_recorded_without_payroll_amounts():
    r = result(dict(kind="accident_allowance", start="2026-05-01", inss_benefit="nb-sintetico",
                    evidence="carta"))
    assert (r["gross"], r["fgts"], r["net"]) == (0, 0, 0)
    assert "art. 86" in r["details"]["Pagamento"]


# --- D3: S-2210 CAT de reabertura e de óbito -------------------------------------------


def test_s2210_reopening_and_death_cats(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    initial = bound(c, "S-2210", **CAT)
    reopening = initial | dict(cat_type="2", original_receipt=RECEIPT)
    xml = project(database, reopening)
    assert text(xml, "tpCat") == ["2"] and text(xml, "nrRecCatOrig") == [RECEIPT]
    schema_ok(c, reopening)
    death = reopening | dict(cat_type="3", death=True, death_date="2026-05-06", away="N")
    xml = project(database, death)
    assert text(xml, "tpCat") == ["3"] and text(xml, "indCatObito") == ["S"]
    schema_ok(c, death)
    assert not text(project(database, initial), "nrRecCatOrig")
    for bad in (
        initial | dict(original_receipt=RECEIPT),  # initial CAT has no origin
        initial | dict(cat_type="2"),  # catOrigem mandatory for 2 and 3
        death | dict(original_receipt=None),
        reopening | dict(death=True, death_date="2026-05-06", away="N"),  # 2 needs N
        death | dict(death=False, death_date=None, away="S"),  # 3 needs S
    ):
        with pytest.raises(Conflict):
            project(database, bad)
    with pytest.raises(ValueError):
        project(database, initial | dict(original_receipt="1.1.123"))
