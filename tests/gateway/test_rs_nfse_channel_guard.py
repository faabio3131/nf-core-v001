"""RS channel evidence never constitutes a provider grant."""

from datetime import UTC, date, datetime
from unittest import TestCase

from kordena_fiscal.domain import BrazilianJurisdiction, FiscalValidationError, TaxRegimeCode
from kordena_fiscal.gateway.rs_nfse_channel_guard import (
    RsChannel,
    require_rs_issuance_channel,
    rs_issuance_channel,
)

CACH = BrazilianJurisdiction("RS", "4303103")
LEO = BrazilianJurisdiction("RS", "4318705")
CUT = datetime(2027, 1, 4, 3, tzinfo=UTC)
BEFORE = datetime(2027, 1, 4, 2, 59, 59, tzinfo=UTC)
NORMAL = TaxRegimeCode.NORMAL
SIMPLES = TaxRegimeCode.SIMPLES_NACIONAL
NATIONAL = RsChannel.NATIONAL
REVIEW = RsChannel.REVIEW


class RsChannelTests(TestCase):
    def test_midnight_in_brasilia(self):
        self.assertIs(rs_issuance_channel(CACH, NORMAL, BEFORE, date(2027, 1, 3)), RsChannel.IPM)
        self.assertIs(rs_issuance_channel(CACH, NORMAL, CUT, date(2027, 1, 4)), NATIONAL)
        self.assertIs(rs_issuance_channel(CACH, NORMAL, CUT, date(2027, 1, 3)), REVIEW)
        self.assertIs(rs_issuance_channel(CACH, NORMAL, CUT, date(2026, 12, 30)), REVIEW)

    def test_competence_precedes_municipal_switch_for_simples(self):
        for regime in (SIMPLES, TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT):
            with self.subTest(regime=regime):
                self.assertIs(
                    rs_issuance_channel(CACH, regime, BEFORE, date(2026, 10, 31)), RsChannel.IPM,
                )
                self.assertIs(rs_issuance_channel(CACH, regime, CUT, date(2026, 10, 31)), REVIEW)
                for instant in (BEFORE, CUT):
                    self.assertIs(
                        rs_issuance_channel(CACH, regime, instant, date(2026, 11, 1)), NATIONAL,
                    )

    def test_mei_and_historical_uncertainty(self):
        for city in (CACH, LEO):
            for day, expected in ((date(2023, 8, 31), REVIEW), (date(2023, 9, 1), NATIONAL)):
                with self.subTest(city=city, day=day):
                    self.assertIs(rs_issuance_channel(city, TaxRegimeCode.MEI, CUT, day), expected)

    def test_leopoldo_national_only_without_backdating_confirmation(self):
        self.assertIs(rs_issuance_channel(LEO, NORMAL, CUT, date(2026, 12, 22)), NATIONAL)
        self.assertIs(rs_issuance_channel(LEO, NORMAL, CUT, date(2026, 12, 21)), REVIEW)
        self.assertIs(rs_issuance_channel(LEO, SIMPLES, CUT, date(2025, 12, 1)), NATIONAL)
        self.assertIs(rs_issuance_channel(LEO, SIMPLES, CUT, date(2025, 11, 30)), REVIEW)

    def test_municipal_hint_never_opens_an_adapter(self):
        for national in (True, False):
            with self.assertRaises(FiscalValidationError):
                require_rs_issuance_channel(
                    CACH, NORMAL, BEFORE, date(2027, 1, 3), national=national,
                )
            with self.assertRaises(FiscalValidationError):
                require_rs_issuance_channel(CACH, NORMAL, CUT, date(2027, 1, 3), national=national)

    def test_no_municipal_fallback_even_on_repetition(self):
        for city in (CACH, LEO):
            for _ in range(2):
                require_rs_issuance_channel(city, NORMAL, CUT, CUT.date(), national=True)
                with self.assertRaises(FiscalValidationError):
                    require_rs_issuance_channel(city, NORMAL, CUT, CUT.date(), national=False)

    def test_invalid_facts(self):
        for facts in (
            (BrazilianJurisdiction("SP", "4303103"), NORMAL, CUT, CUT.date()),
            (BrazilianJurisdiction("RS"), NORMAL, CUT, CUT.date()),
            (CACH, 3, CUT, CUT.date()),
            (LEO, NORMAL, CUT.replace(tzinfo=None), CUT.date()),
            (CACH, NORMAL, BEFORE, CUT.date()),
            (CACH, NORMAL, CUT, CUT),
        ):
            with self.subTest(facts=facts), self.assertRaises(FiscalValidationError):
                rs_issuance_channel(*facts)

    def test_no_change_to_other_cities(self):
        for city in (
            BrazilianJurisdiction("RS", "4314902"), BrazilianJurisdiction("SP", "3550308"),
        ):
            self.assertIsNone(rs_issuance_channel(city, NORMAL, BEFORE, BEFORE.date()))
            require_rs_issuance_channel(city, NORMAL, BEFORE, BEFORE.date(), national=False)
