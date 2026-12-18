"""R1-RTC A10: ICMS-ST in 2029-2032 (EC 132/2023, ADCT art. 128).

The caput reduces "as alíquotas" of ICMS fixed in the state's law. The internal
rate used for ST is one of them, so the reviewed rule declares the ST rate fixed
in law and the engine requires exactly that rate times the year's factor, the same
check the own-ICMS rate already has. FCP and DIFAL stay blocked (see
test_r1_rtc_supervision_findings): no reviewed source settles them.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from test_r1_rtc_supervision_findings import icms_rule, resolve_at

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters
from kordena_fiscal.tax.rtc_transition import adct128_reduced_rate, adct128_tag

_MVA = {"st_mva_rate": Decimal("40"), "st_base_mode": "net_mva"}
_YEARS = [(2029, "16.2"), (2030, "14.4"), (2031, "12.6"), (2032, "10.8")]


def _st_rule(year: int, st_rate: Decimal, st_law: Decimal | None, **extra: object):
    icms = adct128_reduced_rate(Decimal("18"), "ICMS", date(year, 6, 1))
    return icms_rule(
        icms, year, law_rate=Decimal("18"), st_rate=st_rate,
        st_rtc_law_rate=st_law, **_MVA, **extra,
    )


@pytest.mark.parametrize(("year", "expected"), _YEARS)
def test_st_rate_reduced_from_the_rate_fixed_in_law_resolves(year, expected):
    rule = _st_rule(year, Decimal(expected), Decimal("18"))
    rates = resolve_at(rule, datetime(year, 6, 1, 12, tzinfo=UTC)).outcome.nfe_rates
    assert rates.st_rate == Decimal(expected)
    assert rates.icms_rtc_transition == adct128_tag(year)


@pytest.mark.parametrize(("year", "_"), _YEARS)
def test_st_at_full_rate_is_refused(year, _):
    rule = _st_rule(year, Decimal("18"), Decimal("18"))
    with pytest.raises(FiscalValidationError, match="difere de"):
        resolve_at(rule, datetime(year, 6, 1, 12, tzinfo=UTC))


def test_st_without_its_rate_fixed_in_law_is_refused():
    rule = _st_rule(2030, Decimal("14.4"), None)
    with pytest.raises(FiscalValidationError, match="ICMS-ST deve declarar"):
        resolve_at(rule, datetime(2030, 6, 1, 12, tzinfo=UTC))


def test_st_with_icms_free_own_operation_still_needs_the_declaration():
    """No own ICMS, ST only: the year's tag travels with the ST rate fixed in law."""
    base = icms_rule(Decimal("0"), 2031)
    rates = replace(
        base.outcome.nfe_rates, st_rate=Decimal("12.6000"), **_MVA,
        icms_rtc_transition=adct128_tag(2031), st_rtc_law_rate=Decimal("18.0000"),
    )
    rule = replace(base, outcome=replace(base.outcome, nfe_rates=rates))
    decided = resolve_at(rule, datetime(2031, 6, 1, 12, tzinfo=UTC)).outcome.nfe_rates
    assert decided.st_rate == Decimal("12.6") and decided.icms_rtc_law_rate is None
    wrong_year = replace(rates, icms_rtc_transition=adct128_tag(2030))
    rule = replace(base, outcome=replace(base.outcome, nfe_rates=wrong_year))
    with pytest.raises(FiscalValidationError, match="ICMS-ST deve declarar"):
        resolve_at(rule, datetime(2031, 6, 1, 12, tzinfo=UTC))


def test_st_law_rate_requires_st_and_the_factor():
    base = dict(
        icms_rate=Decimal("0"), pis_rate=Decimal("0"), cofins_rate=Decimal("0"),
        pis_base="net", cofins_base="net",
    )
    with pytest.raises(FiscalValidationError, match="fator e a alíquota"):
        NfeRateParameters(**base, st_rate=Decimal("16.2000"), **_MVA,
                          st_rtc_law_rate=Decimal("18.0000"))
    with pytest.raises(FiscalValidationError, match="ICMS-ST aprovado"):
        NfeRateParameters(**base, icms_rtc_transition=adct128_tag(2029),
                          st_rtc_law_rate=Decimal("18.0000"))


@pytest.mark.parametrize("year", [2028, 2033])
def test_st_reduction_declared_outside_2029_2032_is_refused(year):
    rule = icms_rule(
        Decimal("0"), year, st_rate=Decimal("16.2"), **_MVA,
    )
    # A plain positive ST rate is fine before 2029 and refused from 2033.
    instant = datetime(year, 6, 1, 12, tzinfo=UTC)
    if year == 2028:
        assert resolve_at(rule, instant).outcome.nfe_rates.st_rate == Decimal("16.2")
    else:
        with pytest.raises(FiscalValidationError, match="extinto"):
            resolve_at(rule, instant)


def test_fcp_st_stays_blocked_even_with_reduced_st():
    rule = _st_rule(2029, Decimal("16.2"), Decimal("18"), fcp_st_rate=Decimal("2"))
    with pytest.raises(FiscalValidationError, match="FCP"):
        resolve_at(rule, datetime(2029, 6, 1, 12, tzinfo=UTC))
