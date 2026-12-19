"""R1-RTC A5: returns, reversals and prior-period adjustments keep their competence.

Synthetic data only. The prompt asks to separate new facts from returns,
reversals and adjustments of earlier periods, and to cover "devolução de venda
anterior à mudança". These tests were written before the change and failed on
commit 7aeca27 (the engine resolved a 2027 return of a 2026 sale at 2027).
"""
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from kordena_fiscal.documents.serialization import _tax_decision
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalProductProfile,
    FiscalUnitCode,
    FiscalValidationError,
    Gtin,
    NcmCode,
    ProductOrigin,
    TaxRegimeCode,
)
from kordena_fiscal.tax import (
    RecipientTaxProfile,
    TaxFactKind,
    TaxOperationType,
    TaxRule,
    TaxRuleContext,
    TaxRuleEngine,
    TaxRuleNotFoundError,
    TaxRuleOutcome,
    TaxRuleSelector,
)
from kordena_fiscal.tax.engine import transition_crossings
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters

SP = ZoneInfo("America/Sao_Paulo")


def _scope():
    return ExecutionScope(
        tenant_id="tenant-r1-rtc", unit_id="unit-r1-rtc",
        environment=FiscalEnvironment.HOMOLOGATION, correlation_id="corr-a5",
    )


def _product(scope):
    return FiscalProductProfile(
        profile_id="a5-product", product_id="a5-product", scope=scope,
        commercial_code="SKU-A5", description="Produto sintético A5",
        ncm=NcmCode("21069090"), commercial_unit=FiscalUnitCode("UN"),
        taxable_unit=FiscalUnitCode("UN"), origin=ProductOrigin.NATIONAL,
        effective_from=datetime(2025, 1, 1, tzinfo=UTC), gtin=Gtin("SEM GTIN"),
    )


def _rule(year: int, *, pis: str, cofins: str, icms: str = "18",
          law_rate: str | None = None, tag: str | None = None) -> TaxRule:
    return TaxRule(
        rule_id=f"a5-{year}", version=1,
        selector=TaxRuleSelector(state_code="SP"),
        outcome=TaxRuleOutcome(
            cfop="1202", icms_code="00", pis_cst="01", cofins_cst="01",
            nfe_rates=NfeRateParameters(
                Decimal(icms), Decimal(pis), Decimal(cofins), "net", "net",
                icms_rtc_transition=tag,
                icms_rtc_law_rate=None if law_rate is None else Decimal(law_rate),
            ),
        ),
        source_normative="SINTETICO-A5",
        effective_from=datetime(year, 1, 1, tzinfo=SP),
        effective_to=datetime(year + 1, 1, 1, tzinfo=SP),
    )


RULES = [
    _rule(2026, pis="1.65", cofins="7.6"),
    _rule(2027, pis="0", cofins="0"),
    _rule(2029, pis="0", cofins="0", icms="16.2", law_rate="18", tag="adct128-2029-9/10"),
]


def _context(instant, *, kind=TaxFactKind.NEW_FACT, origin=None,
             operation=TaxOperationType.RETURN):
    scope = _scope()
    return TaxRuleContext(
        scope=scope, instant=instant,
        jurisdiction=BrazilianJurisdiction("SP", "3550308"),
        tax_regime=TaxRegimeCode.NORMAL, document_kind=FiscalDocumentKind.NFE,
        operation_type=operation,
        recipient_profile=RecipientTaxProfile.CONSUMER_FINAL,
        product=_product(scope), fact_kind=kind, origin_instant=origin,
    )


SALE_2026 = datetime(2026, 12, 20, 15, tzinfo=UTC)
RETURN_2027 = datetime(2027, 1, 15, 15, tzinfo=UTC)


def test_return_in_2027_of_a_2026_sale_uses_the_2026_rule_and_flags_pis_cofins():
    decision = TaxRuleEngine().resolve(
        _context(RETURN_2027, kind=TaxFactKind.RETURN, origin=SALE_2026), RULES,
    )
    assert decision.rule_id == "a5-2026"
    assert decision.outcome.nfe_rates.pis_rate == Decimal("1.65")
    assert decision.origin_competence == date(2026, 12, 20)
    assert decision.event_competence == date(2027, 1, 15)
    assert decision.transition_crossings == ("PIS_COFINS:2026=full->2027=extinct",)
    assert decision.requires_transition_review is True


def test_new_fact_in_2027_still_uses_2027_and_carries_no_fact_marker():
    decision = TaxRuleEngine().resolve(
        _context(RETURN_2027, operation=TaxOperationType.SALE), RULES,
    )
    assert decision.rule_id == "a5-2027"
    assert decision.fact_kind is TaxFactKind.NEW_FACT
    assert decision.transition_crossings == ()
    assert "fact" not in _tax_decision(decision)


def test_return_within_the_same_regime_has_no_crossing():
    decision = TaxRuleEngine().resolve(
        _context(datetime(2026, 12, 28, 15, tzinfo=UTC), kind=TaxFactKind.RETURN,
                 origin=datetime(2026, 3, 1, 15, tzinfo=UTC)),
        RULES,
    )
    assert decision.rule_id == "a5-2026"
    assert decision.transition_crossings == ()
    assert decision.requires_transition_review is False


def test_adjustment_in_2030_of_a_2029_fact_keeps_the_2029_icms_reduction():
    decision = TaxRuleEngine().resolve(
        _context(datetime(2030, 2, 1, 15, tzinfo=UTC),
                 kind=TaxFactKind.PRIOR_PERIOD_ADJUSTMENT,
                 origin=datetime(2029, 11, 1, 15, tzinfo=UTC),
                 operation=TaxOperationType.OTHER),
        RULES,
    )
    assert decision.rule_id == "a5-2029"
    assert decision.outcome.nfe_rates.icms_rate == Decimal("16.2")
    assert decision.transition_crossings == ("ICMS:2029=reduced->2030=reduced",
                                             "ISS:2029=reduced->2030=reduced")


def test_reversal_in_2033_of_a_2032_fact_flags_the_icms_extinction():
    crossings = transition_crossings(date(2032, 12, 30), date(2033, 1, 2))
    assert "ICMS:2032=reduced->2033=extinct" in crossings
    assert "ISS:2032=reduced->2033=extinct" in crossings


def test_return_without_origin_or_with_future_origin_is_refused():
    with pytest.raises(FiscalValidationError, match="data do fato original"):
        _context(RETURN_2027, kind=TaxFactKind.RETURN)
    with pytest.raises(FiscalValidationError, match="posterior"):
        _context(SALE_2026, kind=TaxFactKind.RETURN, origin=RETURN_2027)
    with pytest.raises(FiscalValidationError, match="fato novo"):
        _context(RETURN_2027, origin=SALE_2026, operation=TaxOperationType.SALE)
    with pytest.raises(FiscalValidationError, match="operation_type RETURN"):
        _context(RETURN_2027, kind=TaxFactKind.RETURN, origin=SALE_2026,
                 operation=TaxOperationType.SALE)


def test_return_of_a_fact_before_any_rule_never_borrows_a_later_rule():
    with pytest.raises(TaxRuleNotFoundError):
        TaxRuleEngine().resolve(
            _context(RETURN_2027, kind=TaxFactKind.RETURN,
                     origin=datetime(2025, 12, 1, 15, tzinfo=UTC)),
            RULES,
        )


def test_fact_fingerprint_records_both_competences_and_crossings():
    decision = TaxRuleEngine().resolve(
        _context(RETURN_2027, kind=TaxFactKind.RETURN, origin=SALE_2026), RULES,
    )
    payload = _tax_decision(decision)
    assert payload["fact"] == {
        "kind": "return_of_prior_fact", "origin_competence": "2026-12-20",
        "event_competence": "2027-01-15",
        "transition_crossings": ["PIS_COFINS:2026=full->2027=extinct"],
    }
    plain = replace(decision, fact_kind=TaxFactKind.NEW_FACT, origin_competence=None,
                    event_competence=None, transition_crossings=())
    assert "fact" not in _tax_decision(plain)


def test_brasilia_date_decides_the_competence_near_new_year():
    # 31 Dec 2026 23:30 in Brasília is already 1 Jan 2027 in UTC.
    origin = datetime(2027, 1, 1, 2, 30, tzinfo=UTC)
    decision = TaxRuleEngine().resolve(
        _context(RETURN_2027, kind=TaxFactKind.RETURN, origin=origin), RULES,
    )
    assert decision.origin_competence == date(2026, 12, 31)
    assert decision.rule_id == "a5-2026"
