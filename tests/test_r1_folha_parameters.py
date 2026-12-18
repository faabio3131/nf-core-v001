"""R1-FOLHA-001..006: payroll parameters by validity, never locked to one exercise.

Expected amounts below were computed by hand from the official tables (RFB
"Tributação de 2025/2026", INSS "Tabela de contribuição mensal" 2025/2026 and
Lei 15.270/2025), not by calling the engine. Synthetic versions are used only
to exercise a year turn into an exercise whose official tables do not exist;
they are flagged SYNTHETIC- and can never enter the official registry.
"""

from dataclasses import replace
from datetime import date

import pytest
from test_t23_department import ITEM, LINK, WORKER, client_for, send
from test_t23_department import database as db_fixture

from kordena_fiscal.application.monthly_payroll import (
    Close,
    _openings,
    month_index,
    month_of,
)
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.tax import payroll_parameters as pp
from kordena_fiscal.tax.monthly_payroll import Person, employee_inss, withholding
from kordena_fiscal.tax.payroll_events import Christmas, Termination, christmas, termination

database = db_fixture

TERMS = dict(review="review-1", cpp_bps=2000, rat_bps=200, fap_10000=15000, third_party_bps=580)
PERSON = dict(worker="W", revision=1, prior_social_base=0, dependents=0)
LINE = dict(contract="C", revision=1, rubric="R", rubric_revision=1)
URL = "/v1/portal/payroll/monthly"
W = Person(**PERSON)


def synthetic_2027() -> pp.PayrollParameters:
    base = pp.by_version("BR-2026.01")
    return replace(
        base,
        version="SYNTHETIC-2027.01",
        engine_label="SYNTHETIC-2027.01",
        valid_from=date(2027, 1, 1),
        valid_until=date(2027, 12, 31),
        inss_bands=((170000, 750), (300000, 900), (450000, 1200), (880000, 1400)),
        synthetic=True,
        sources=(),
    )


# --- registry and selection -------------------------------------------------


def test_official_registry_is_contiguous_sourced_and_never_synthetic():
    versions = pp.OFFICIAL
    assert [p.version for p in versions] == ["BR-2025.01", "BR-2025.05", "BR-2026.01"]
    for before, after in zip(versions, versions[1:], strict=False):
        assert (after.valid_from - before.valid_until).days == 1
    for p in versions:
        assert not p.synthetic
        assert p.sources and all(s.url.startswith("https://") for s in p.sources)
        described = p.describe()
        assert described["version"] == p.version
        assert described["sources"]
    assert [c["version"] for c in pp.coverage()] == [p.version for p in versions]


@pytest.mark.parametrize(
    "day,version",
    [
        (date(2025, 1, 1), "BR-2025.01"),
        (date(2025, 4, 30), "BR-2025.01"),
        (date(2025, 5, 1), "BR-2025.05"),
        (date(2025, 12, 31), "BR-2025.05"),
        (date(2026, 1, 1), "BR-2026.01"),
        (date(2026, 12, 1), "BR-2026.01"),
    ],
)
def test_select_by_competence(day, version):
    assert pp.select(day).version == version


@pytest.mark.parametrize("day", [date(2024, 12, 1), date(2027, 1, 1), date(2030, 6, 1)])
def test_fail_closed_without_official_parameters(day):
    with pytest.raises(pp.ParametersUnavailable, match="PAYROLL_PARAMETERS_UNAVAILABLE"):
        pp.select(day)


def test_synthetic_versions_stay_isolated():
    syn = synthetic_2027()
    with pytest.raises(ValueError):
        with pp.synthetic_registry((pp.by_version("BR-2026.01"),)):
            pass
    with pytest.raises(ValueError, match="overlapping"):
        with pp.synthetic_registry((replace(syn, valid_from=date(2026, 12, 1)),)):
            pass
    with pp.synthetic_registry((syn,)):
        assert pp.select(date(2027, 3, 1)).version == "SYNTHETIC-2027.01"
        assert pp.select(date(2026, 3, 1)).version == "BR-2026.01"
    with pytest.raises(pp.ParametersUnavailable):
        pp.select(date(2027, 3, 1))
    assert not any(p.synthetic for p in pp.OFFICIAL)


def test_registry_rejects_unsourced_or_badly_named_versions():
    good = pp.by_version("BR-2026.01")
    with pytest.raises(ValueError):
        pp.select(date(2026, 1, 1), registry=(replace(good, sources=()),))
    with pytest.raises(ValueError):
        pp.select(date(2027, 1, 1), registry=(replace(synthetic_2027(), version="BR-2027.01"),))
    with pytest.raises(ValueError):
        pp.select(
            date(2026, 1, 1),
            registry=(replace(good, inss_bands=((300000, 750), (200000, 900))),),
        )


# --- independent expected values ---------------------------------------------


@pytest.mark.parametrize(
    "day,gross,inss,irrf",
    [
        # Jan-Apr/2025, Lei 14.848: simplified R$ 564,80, 7,5% band from R$ 2.259,21.
        (date(2025, 2, 1), 300000, 25340, 1320),
        (date(2025, 2, 1), 600000, 64958, 57537),
        # May-Dec/2025, Lei 15.191: simplified R$ 607,20, exempt up to R$ 2.428,80.
        (date(2025, 5, 1), 300000, 25340, 0),
        (date(2025, 5, 1), 600000, 64958, 56264),
        # 2026: new INSS bands and the Lei 15.270 reduction (R$ 978,62 - 13,3145%).
        (date(2026, 1, 1), 300000, 24858, 0),
        (date(2026, 1, 1), 600000, 64150, 38511),
    ],
)
def test_mid_year_and_year_change_tables(day, gross, inss, irrf):
    p = pp.select(day)
    assert employee_inss(gross, p) == inss
    assert withholding(gross, inss, W, p)["irrf"] == irrf


def test_ceiling_follows_the_version():
    assert pp.by_version("BR-2025.05").ceiling == 815741
    assert pp.by_version("BR-2026.01").ceiling == 847555
    # 2025 max contribution: 113,85 + 114,82 + 167,63 + 555,32 (truncated per band).
    assert employee_inss(10**7, pp.by_version("BR-2025.05")) == 95162


# --- month arithmetic across the year turn ------------------------------------


def test_month_arithmetic_crosses_december():
    assert month_index("2027-01-01") == month_index("2026-12-01") + 1
    assert month_of(month_index("2026-12-01") + 1) == "2027-01-01"
    assert month_of(month_index("2025-11-01") + 3) == "2026-02-01"
    for m in ("2025-01-01", "2025-12-01", "2028-02-01"):
        assert month_of(month_index(m)) == m


def _close(month: str) -> Close:
    return Close.model_validate(
        dict(competence=month, revision=0, terms=TERMS, pay=[LINE], people=[PERSON])
    )


def test_bank_hours_carry_from_december_to_january():
    rows = {
        "2026-12-01": {
            "result": {"lines": {"C": {"bank_balance": 120}}},
            "request": {"pay": [dict(LINE)]},
        }
    }
    with pp.synthetic_registry((synthetic_2027(),)):
        # Contiguous across the year: the gap check passes and the contract review applies.
        with pytest.raises(Conflict, match="BANK_CONTRACT_REVIEW"):
            _openings(rows, _close("2027-01-01"))
        rows["2026-11-01"] = rows.pop("2026-12-01")
        with pytest.raises(Conflict, match="BANK_MONTH_GAP"):
            _openings(rows, _close("2027-01-01"))


def test_close_contract_fails_closed_for_uncovered_exercise():
    _close("2025-06-01")
    _close("2026-06-01")
    with pytest.raises(ValueError, match="PAYROLL_PARAMETERS_UNAVAILABLE"):
        _close("2027-01-01")
    with pp.synthetic_registry((synthetic_2027(),)):
        assert _close("2027-01-01").competence == "2027-01-01"


# --- events use the event year ------------------------------------------------


def test_christmas_deadlines_follow_the_event_year():
    from types import SimpleNamespace

    c = SimpleNamespace(start=date(2024, 3, 1), end=None, kind=EngagementKind.CLT)
    first = Christmas.model_validate(dict(kind="first", start="2025-07-10", excluded_months=[]))
    s = christmas(first, 300000, c, W, 0)  # type: ignore[arg-type]
    assert s.info["Prazo"] == "2025-11-30"
    assert s.credits["1ª parcela 13º"] == 150000
    second = Christmas.model_validate(dict(kind="second", start="2025-12-15", excluded_months=[]))
    s = christmas(second, 300000, c, W, 150000)  # type: ignore[arg-type]
    assert s.info["Prazo"] == "2025-12-20"
    # 13º of R$ 3.000,00 in 2025: INSS 253,40 (2025 bands), IRRF on 3.000 - 253,40 vs 607,20.
    assert s.debits["INSS 13º"] == 25340
    assert s.debits["IRRF 13º"] == 0
    with pytest.raises(pp.ParametersUnavailable):
        christmas(  # type: ignore[arg-type]
            Christmas.model_validate(dict(kind="first", start="2027-07-10", excluded_months=[])),
            300000,
            c,
            W,
            0,
        )


def test_termination_projects_into_the_following_year():
    from types import SimpleNamespace

    c = SimpleNamespace(start=date(2020, 3, 1), end=None, kind=EngagementKind.CLT)
    e = Termination.model_validate(
        dict(
            kind="dismissal",
            start="2025-12-10",
            notice="indemnified",
            notice_date="2025-12-10",
            vacation_cycle="2025-03-01",
            balance_days=10,
            earned_days=0,
            overdue_days=0,
            absences=0,
            excluded_months=[],
            cause_code="02",
            fund_statement="fgts-statement",
            category_code="101",
            union="Sindicato sintético",
            fgts_termination_base=0,
            social_base_before=0,
            prior_taxable=0,
            prior_inss=0,
            prior_irrf=0,
            advances=0,
        )
    )
    s = termination(e, 300000, c, W, 0)  # type: ignore[arg-type]
    # 5 full years -> 45 days of notice -> projection 2026-01-24; 13º of 2025 is 12/12
    # and January/2026 counts one twelfth projected into the next year.
    assert s.info["Projeção"] == "2026-01-24"
    assert s.credits["13º salário"] == 300000
    assert s.credits["13º projetado no ano seguinte"] == 25000


# --- end to end through the Portal API ---------------------------------------


def _command(month: str) -> dict:
    return dict(
        competence=month,
        revision=0,
        terms=TERMS,
        pay=[dict(LINE, fixed=200000)],
        people=[PERSON],
        wages_paid=dict(month=month, evidence="bank"),
    )


def _action(c, body):
    return c.post(
        URL + "/close?unit_id=unit",
        json=body,
        headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")},
    )


def test_portal_closes_2025_and_2026_with_their_own_versions(database, tmp_path):
    c = client_for(tmp_path, database)
    for item in (WORKER, LINK, ITEM):
        assert send(c, item).status_code == 200
    # The certified fixtures start the contract in January/2026; 2025 has no contract,
    # so the 2025 close is a reviewed no-activity month that still records its version.
    empty = dict(
        competence="2025-12-01",
        revision=0,
        terms=TERMS,
        pay=[],
        people=[],
        no_activity_review="reviewed",
    )
    old = _action(c, empty)
    assert old.status_code == 200, old.text
    body = old.json()
    assert body["version"] == "nfcore.payroll/2025.05"
    assert body["parameters"]["version"] == "BR-2025.05"
    assert all(s["url"].startswith("https://") for s in body["parameters"]["sources"])
    assert _action(c, empty).json() == body
    new = _action(c, _command("2026-01-01"))
    assert new.status_code == 200, new.text
    assert new.json()["version"] == "nfcore.payroll/2026.1"
    assert "parameters" not in new.json()
    assert _action(c, _command("2027-01-01")).status_code == 422


# --- R1-FOLHA-007: apprentice events --------------------------------------------


def _termination(kind: str, notice: str) -> Termination:
    return Termination.model_validate(
        dict(
            kind=kind,
            start="2026-06-30",
            notice=notice,
            notice_date="2026-06-30",
            vacation_cycle="2026-01-01",
            balance_days=30,
            earned_days=0,
            overdue_days=0,
            absences=0,
            excluded_months=[],
            cause_code="03",
            fund_statement="fgts-statement",
            category_code="103",
            union="Sindicato sintético",
            fgts_termination_base=0,
        )
    )


def test_apprentice_events_use_two_percent_fgts_and_reviewed_terminations():
    from types import SimpleNamespace

    apprentice = SimpleNamespace(start=date(2026, 1, 1), end=None, kind=EngagementKind.APPRENTICE)
    clt = SimpleNamespace(start=date(2026, 1, 1), end=None, kind=EngagementKind.CLT)
    first = Christmas.model_validate(dict(kind="first", start="2026-07-10", excluded_months=[]))
    # 6/12 of R$ 1.518,00 / 2 = R$ 379,50; FGTS 2% = R$ 7,59 versus 8% = R$ 30,36.
    assert christmas(first, 151800, apprentice, W, 0).fund == 759  # type: ignore[arg-type]
    assert christmas(first, 151800, clt, W, 0).fund == 3036  # type: ignore[arg-type]
    end = termination(_termination("expiry", "none"), 151800, apprentice, W, 0)  # type: ignore[arg-type]
    # Saldo R$ 1.518,00 + 13º 6/12 R$ 759,00 -> FGTS 2% = R$ 30,36 + R$ 15,18.
    assert end.credits["50 Saldo salarial"] == 151800
    assert end.fund == 3036 + 1518
    assert end.fine == 0
    with pytest.raises(ValueError):
        termination(_termination("dismissal", "indemnified"), 151800, apprentice, W, 0)  # type: ignore[arg-type]


def test_batch_payment_date_follows_competence_across_years() -> None:
    """R1-FOLHA-008: December payroll paid in January is a valid simulation date."""
    from kordena_fiscal.application.payroll_batches import BatchQuery

    query = BatchQuery(competence="2026-12-01", payment_date="2027-01-05")
    assert query.payment_date == "2027-01-05"
    assert BatchQuery(competence="2025-11-01", payment_date="2025-12-05")


def test_provision_settlement_uses_apprentice_fgts_rate() -> None:
    """R1-FOLHA-009: realized 13th FGTS for an apprentice is 2%, not 8%."""
    from kordena_fiscal.tax.monthly_payroll import Terms
    from kordena_fiscal.tax.payroll_provisions import settlement

    terms = Terms(review="r", cpp_bps=2000, rat_bps=100, fap_10000=10000, third_party_bps=580)
    events = [
        {"facts": {"event": {"kind": "second"}}, "result": {"credits": {"13º salário": 300000}}}
    ]
    clt = settlement(events, terms)
    apprentice = settlement(events, terms, 200)
    # 13th 3000.00: FGTS 8% = 240.00, 2% = 60.00; every other charge is identical.
    assert clt["expense"] - apprentice["expense"] == 24000 - 6000
    assert clt["bonus"] == apprentice["bonus"] == 300000
