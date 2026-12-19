"""R1-RTC: regression tests for the six supervision findings (synthetic data only).

Each test names the finding it reproduces. They were written before the fix and
failed on main 10330c5 (see docs/NFCORE_R1_RTC_CONFORMIDADE.md for the record).
"""
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from kordena_fiscal.application.opportunity_radar import ISS_FACTS, ISS_RULE, municipal_search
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
    TaxOperationType,
    TaxRule,
    TaxRuleContext,
    TaxRuleEngine,
    TaxRuleOutcome,
    TaxRuleSelector,
)
from kordena_fiscal.tax.federal_benefits import (
    FACTS_SCHEMA,
    PROGRAMS,
    RULE_SCHEMA,
    ReviewedFederalIssuer,
    assess_federal_program,
    decode_facts,
    decode_lc224,
    decode_policy,
)
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters
from kordena_fiscal.tax.quarterly_simulation import simulate
from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime
from kordena_fiscal.tax.rtc_transition import (
    adct128_reduced_rate,
    adct128_tag,
    legacy_tax_position,
)
from kordena_fiscal.tax.state_benefits import (
    _COMMON_EVIDENCE,
    _ROUTE_EVIDENCE,
    ReviewedStateIssuer,
    assess_state_rule,
    decode_rule,
)
from kordena_fiscal.tax.state_benefits import FACTS_SCHEMA as STATE_FACTS
from kordena_fiscal.tax.state_benefits import RULE_SCHEMA as STATE_RULE
from kordena_fiscal.tax.state_benefits import decode_facts as decode_state_facts

CNPJ = "12345678000195"


# ---------------------------------------------------------------- federal ---
def lc224_block(program_code: str) -> dict:
    if PROGRAMS[program_code].tax_code == "IBS_CBS":
        return {}
    return {"lc224": {"applies": True, "modality": "reducao_base",
                      "effective_from": "2026-01-01",
                      "review_reference": "synthetic-lc224-review"}}


def federal(code, period, *, lc224=None, regime=FederalIncomeTaxRegime.LUCRO_REAL):
    item = PROGRAMS[code]
    rule = {
        "schema_version": RULE_SCHEMA, "program_code": code, "review_status": "reviewed",
        "review_reference": "synthetic-review", "operation": item.operation,
        "allowed_regimes": ["lucro_real"], "cnae_scope": "reviewed_any",
        "allowed_cnaes": [], "ncm_scope": "reviewed_any", "allowed_ncms": [],
        "required_evidence": [], "valid_from": "2020-01-01", "valid_until": None,
        "legal_citations": [],
        **(lc224_block(code) if lc224 is None else lc224),
    }
    row = {
        "schema_version": FACTS_SCHEMA, "review_status": "reviewed",
        "review_reference": "synthetic-facts", "activity_cnae": "4211101",
        "operation_ncm": None, "operation": item.operation,
        "evidence": {key: "proof-" + key for key in item.minimum_evidence},
    }
    program, allowed, cs, cnaes, ns, ncms, required = decode_policy(rule)
    cnae, ncm, operation, evidence = decode_facts(row)
    return assess_federal_program(
        program=program, competence=period,
        issuer=ReviewedFederalIssuer(CNPJ, "4211101", regime,
                                     ("fm-nfcore", "tenant-a", "unit-a", "homologation"),
                                     ibs_cbs_regular_authorized=True),
        activity_cnae=cnae, operation_ncm=ncm, operation=operation,
        allowed_regimes=allowed, cnae_scope=cs, allowed_cnaes=cnaes, ncm_scope=ns,
        allowed_ncms=ncms, required_evidence=required, evidence=evidence,
        lc224=decode_lc224(rule, program, period),
    )


def test_finding1_reidi_open_end_dec_2026_is_still_a_legacy_candidate():
    result = federal("REIDI", date(2026, 12, 1))
    assert result["status"] == "potential"
    assert result["rtc_successor"] is None


@pytest.mark.parametrize("period", [date(2027, 1, 1), date(2033, 1, 1)])
def test_finding1_reidi_no_legacy_suggestion_after_pis_cofins_extinction(period):
    result = federal("REIDI", period)
    assert result["status"] == "not_applicable"
    assert "pis_cofins_extinct_from_2027_adct_126" in result["reason_codes"]
    successor = result["rtc_successor"]
    assert successor["legal_act"] == "LC 214/2025, art. 106"
    assert successor["automatic_migration"] is False
    assert successor["status"] == "review_required"
    assert "§ 4º" in successor["note"]
    assert result["dirbi_review_required"] is False


@pytest.mark.parametrize("code", ["RECAP", "REINTEGRA"])
def test_finding2_recap_and_reintegra_are_candidates_in_2026(code):
    assert federal(code, date(2026, 12, 1))["status"] == "potential"


def test_finding2_recap_and_reintegra_are_closed_individually_in_2027():
    recap = federal("RECAP", date(2027, 1, 1))
    reintegra = federal("REINTEGRA", date(2027, 1, 1))
    assert recap["status"] == reintegra["status"] == "not_applicable"
    assert "recap_successor_not_established_in_primary_source" in recap["reason_codes"]
    assert "reintegra_pis_cofins_credit_basis_extinct" in reintegra["reason_codes"]
    assert recap["reason_codes"] != reintegra["reason_codes"]
    assert recap["rtc_successor"]["status"] == "not_established"
    assert reintegra["rtc_successor"]["status"] == "not_established"
    assert "art. 542, XXXIV, d" in recap["rtc_successor"]["legal_act"]
    assert "art. 28-A" in reintegra["rtc_successor"]["legal_act"]


def test_finding2_ipi_exporter_suspension_is_not_closed_in_bloc_with_pis_cofins():
    result = federal("IPI_EXPORTADOR", date(2027, 1, 1))
    assert result["status"] == "insufficient_basis"
    assert result["reason_codes"] == ["ipi_zero_rate_from_2027_adct_126_review_required"]


def test_finding6_lc224_modality_specific_mechanism_without_linear_discount():
    reduced = federal("LEI_DO_BEM", date(2026, 11, 1))
    assert reduced["status"] == "potential"
    assert reduced["lc224"] == {
        "applies": True, "effective": True, "modality": "reducao_base",
        "provision": "LC 224/2025, art. 4º, § 4º, III",
        "mechanism": "base_reduction_kept_at_90pct_of_specific_law",
        "exception": None, "review_reference": "synthetic-lc224-review",
        "source": "https://legis.senado.leg.br/norma/41886467/publicacao/41889674",
    }
    credit = federal("LEI_DO_BEM", date(2026, 11, 1), lc224={"lc224": {
        "applies": True, "modality": "credito", "effective_from": "2026-04-01",
        "review_reference": "synthetic-lc224-review"}})
    assert credit["lc224"]["mechanism"] == "credit_use_capped_at_90pct_remainder_cancelled"
    assert reduced["lc224"]["mechanism"] != credit["lc224"]["mechanism"]
    for result in (reduced, credit):
        assert result["estimated_cents"] is None
        assert result["approved_cents"] is None


def test_finding6_lc224_exception_keeps_benefit_unreduced_with_provision():
    excepted = federal("REIDI", date(2026, 11, 1), lc224={"lc224": {
        "applies": False, "exception": "IV", "review_reference": "synthetic-lc224-review"}})
    assert excepted["status"] == "potential"
    assert excepted["lc224"]["applies"] is False
    assert excepted["lc224"]["exception"] == "IV"
    assert excepted["lc224"]["provision"] == "LC 224/2025, art. 4º, § 8º, IV"
    assert excepted["lc224"]["mechanism"] is None


def test_finding6_lc224_before_its_effects_and_missing_classification():
    early = federal("LEI_DO_BEM", date(2026, 2, 1), lc224={"lc224": {
        "applies": True, "modality": "credito", "effective_from": "2026-04-01",
        "review_reference": "synthetic-lc224-review"}})
    assert early["lc224"]["effective"] is False
    missing = federal("LEI_DO_BEM", date(2026, 11, 1), lc224={})
    assert missing["status"] == "insufficient_basis"
    assert missing["reason_codes"] == ["lc224_classification_required"]


@pytest.mark.parametrize("bad", [
    {"applies": True, "modality": "desconto_linear_10pct", "effective_from": "2026-01-01",
     "review_reference": "x-review"},
    {"applies": True, "modality": "credito", "effective_from": "2026-02-01",
     "review_reference": "x-review"},
    {"applies": False, "exception": "XIV", "review_reference": "x-review"},
    {"applies": True, "modality": "credito", "exception": "IV",
     "effective_from": "2026-01-01", "review_reference": "x-review"},
])
def test_finding6_lc224_rejects_generic_or_inconsistent_classification(bad):
    with pytest.raises(FiscalValidationError):
        federal("LEI_DO_BEM", date(2026, 11, 1), lc224={"lc224": bad})


def test_finding6_lc224_is_refused_on_ibs_cbs_programs():
    with pytest.raises(FiscalValidationError):
        federal("IBS_CBS_RURAL", date(2027, 1, 1), lc224={"lc224": {
            "applies": False, "exception": "I", "review_reference": "x-review"}})


# ------------------------------------------------------------------ state ---
def state(period):
    rule = {
        "schema_version": STATE_RULE, "review_status": "reviewed",
        "review_reference": "synthetic-review-R1RTC", "uf": "SP",
        "benefit_kind": "presumed_credit", "legal_path": "state_statute",
        "state_normative_reference": "Decreto Estadual Sintetico 999/2026",
        "state_official_source_url": "https://www.gov.br/testes/sintetico/ato-estadual",
        "valid_from": "2026-01-01", "valid_until": "2035-01-01",
        "legal_valid_until_inclusive": "2034-12-31",
        "allowed_regimes": ["lucro_real"], "cnae_scope": "allowlist",
        "allowed_cnaes": ["6201501"], "ncm_scope": "allowlist",
        "allowed_ncms": ["84713012"], "allowed_cfops": ["5102"],
        "allowed_operations": ["domestic_sale"], "required_evidence": [],
        "individual_concession_required": True, "confaz_normative_reference": None,
        "legal_citations": [],
    }
    facts = {
        "schema_version": STATE_FACTS, "review_status": "reviewed",
        "review_reference": "synthetic-facts-R1RTC", "uf": "SP",
        "activity_cnae": "6201501", "operation_ncm": "84713012",
        "operation_cfop": "5102", "operation": "domestic_sale",
        "evidence": {k: "reviewed-synthetic-" + k
                     for k in (*_COMMON_EVIDENCE, *_ROUTE_EVIDENCE["state_statute"])},
        "individual_concession": {
            "status": "active", "competence": period.isoformat(),
            "review_reference": "synthetic-review-R1RTC",
            "document_reference": "synthetic-individual-grant",
            "issuer_cnpj": CNPJ, "uf": "SP",
            "valid_from": "2026-01-01", "valid_until": "2035-01-01",
        },
    }
    issuer = ReviewedStateIssuer(CNPJ, "SP", "6201501", FederalIncomeTaxRegime.LUCRO_REAL,
                                 True, ("fm-nfcore", "tenant-a", "unit-a", "homologation"))
    return assess_state_rule(decode_rule(rule), decode_state_facts(facts), issuer, period)


def test_finding3_sp_concession_until_2034_in_2029_carries_adct128_factor():
    result = state(date(2029, 3, 1))
    assert result["status"] == "potential"
    assert result["rtc_transition"]["status"] == "reduced"
    assert result["rtc_transition"]["factor"] == "9/10"
    assert result["rtc_transition"]["rate_reference"] == "aliquota_fixada_em_lei"
    assert "icms_benefit_reduced_same_proportion_review_adct_128_s1" in result["reason_codes"]
    assert result["estimated_cents"] is None


def test_finding3_sp_concession_until_2034_blocks_new_operations_in_2033():
    result = state(date(2033, 1, 1))
    assert result["status"] == "not_applicable"
    assert result["reason_codes"] == ["icms_extinct_from_2033_adct_129"]


def test_finding3_historical_rectification_of_2032_competence_stays_assessable():
    result = state(date(2032, 12, 1))
    assert result["status"] == "potential"
    assert result["rtc_transition"]["factor"] == "6/10"


def test_finding3_2026_has_no_transition_effect():
    result = state(date(2026, 11, 1))
    assert result["status"] == "potential"
    assert result["rtc_transition"]["status"] == "full"


class IssStore:
    def __init__(self, assessment):
        self.assessment = assessment

    def municipal_benefit_candidates(self, *, jurisdiction, competence, schema_version):
        rule = {"schema_version": ISS_RULE, "modality": "rate_reduction",
                "review_status": "reviewed", "review_reference": "fixture-review",
                "citation": {"act": "Lei Municipal Sintetica", "provision": "Art. 1",
                             "review_reference": "fixture-review",
                             "published_on": "2020-01-01", "valid_from": "2020-01-01",
                             "valid_until": None,
                             "source_url": "https://example.gov.br/fixture",
                             "source_sha256": "a" * 64}}
        return [{"record_id": "iss", "version": 1, "digest": "d", "tax_code": "ISS",
                 "jurisdiction": "3509205", "content": rule, "valid_from": "2020-01-01",
                 "valid_until": None, "normative_reference": "Lei Municipal Sintetica"}], False


def iss(period, **extra):
    assessment = {"criteria_verified": True, "iss_incidence_ibge_code": "3509205",
                  "rule_digest": "d", "modality": "rate_reduction",
                  "review_reference": "rev-test", "ordinary_iss_cents": 2000,
                  "incentivized_iss_cents": 1000, **extra}
    snapshot = {"record_id": "f", "version": 1, "digest": "s",
                "content": {"schema_version": ISS_FACTS, "review_status": "reviewed",
                            "municipality_ibge_code": "3509205",
                            "assessments": {"iss": assessment}}}
    return municipal_search(IssStore(assessment), snapshot, "3509205", period)


def test_finding3_iss_open_ended_benefit_is_blocked_from_2033():
    report = iss(date(2033, 1, 1))
    assert report["status"] == "not_applicable"
    assert report["reason_codes"] == ["iss_extinct_from_2033_adct_129"]
    assert report["results"] == []


def test_finding4_iss_amounts_in_2030_must_declare_single_adct128_reduction():
    assert iss(date(2030, 5, 1))["status"] == "review_required"
    ok = iss(date(2030, 5, 1), rtc_transition=adct128_tag(2030))
    assert ok["status"] == "advisory"
    assert ok["results"][0]["rtc_transition"]["factor"] == "8/10"
    assert ok["results"][0]["estimated_cents"] == 1000
    wrong_year = iss(date(2030, 5, 1), rtc_transition=adct128_tag(2029))
    assert wrong_year["status"] == "review_required"


# ------------------------------------------------- finding 4: rate math ---
@pytest.mark.parametrize(("year", "rate", "tax_cents"), [
    (2028, None, 18000), (2029, "16.2000", 16200), (2030, "14.4000", 14400),
    (2031, "12.6000", 12600), (2032, "10.8000", 10800),
])
def test_finding4_icms_reduction_uses_rate_fixed_in_law_each_year(year, rate, tax_cents):
    base = Decimal("1000.00")
    if rate is None:
        with pytest.raises(FiscalValidationError):
            adct128_reduced_rate(Decimal("18"), "ICMS", date(year, 6, 1))
        effective = Decimal("18")
    else:
        effective = adct128_reduced_rate(Decimal("18"), "ICMS", date(year, 6, 1))
        assert str(effective) == rate
    assert int(base * effective) == tax_cents  # cents: 1000.00 * rate% * 100


def test_finding4_reducing_an_already_reduced_rate_is_detectable():
    once = adct128_reduced_rate(Decimal("18"), "ICMS", date(2030, 1, 1))
    twice = adct128_reduced_rate(once, "ICMS", date(2030, 1, 1))
    assert once == Decimal("14.4000") and twice == Decimal("11.5200")
    assert twice != once  # the engine guard below refuses the second application


def test_finding4_engine_refuses_icms_rule_without_or_with_double_reduction():
    at_2029 = datetime(2029, 6, 1, 12, tzinfo=UTC)
    with pytest.raises(FiscalValidationError, match="ADCT art. 128"):
        resolve_at(icms_rule(Decimal("18"), 2029), at_2029)
    ok = resolve_at(icms_rule(Decimal("16.2"), 2029, law_rate=Decimal("18")), at_2029)
    assert ok.outcome.nfe_rates.icms_rate == Decimal("16.2")
    with pytest.raises(FiscalValidationError, match="dupla redução|fixada em lei"):
        resolve_at(icms_rule(Decimal("14.58"), 2029, law_rate=Decimal("18")), at_2029)
    with pytest.raises(FiscalValidationError, match="ADCT art. 129"):
        resolve_at(icms_rule(Decimal("18"), 2033), datetime(2033, 2, 1, 12, tzinfo=UTC))


def test_finding4_icms_free_rule_still_resolves_in_2033():
    decision = resolve_at(icms_rule(Decimal("0"), 2033), datetime(2033, 2, 1, 12, tzinfo=UTC))
    assert decision.outcome.nfe_rates.icms_rate == Decimal("0")


_ST = {"st_rate": Decimal("18"), "st_mva_rate": Decimal("40"), "st_base_mode": "net_mva"}
_DIFAL = {
    "difal_destination_rate": Decimal("18"), "difal_interstate_rate": Decimal("12"),
    "difal_destination_share": Decimal("100"),
}


@pytest.mark.parametrize(("extra", "match"), [
    ({"fcp_rate": Decimal("2")}, "FCP"),
    (_ST, "ICMS-ST deve declarar"),
    ({**_ST, "fcp_st_rate": Decimal("2")}, "FCP"),
    (_DIFAL, "DIFAL fica bloqueado"),
    ({**_DIFAL, "fcp_destination_rate": Decimal("2")}, "FCP"),
], ids=["fcp", "st_unreduced", "fcp_st", "difal", "fcp_destination"])
@pytest.mark.parametrize("year", [2029, 2032])
def test_a10_st_fcp_difal_rates_are_blocked_in_reduction_years(extra, match, year):
    """FCP and DIFAL stay fail-closed; ST without the year's reduction is refused."""
    rate = adct128_reduced_rate(Decimal("18"), "ICMS", date(year, 6, 1))
    rule = icms_rule(rate, year, law_rate=Decimal("18"), **extra)
    with pytest.raises(FiscalValidationError, match=match):
        resolve_at(rule, datetime(year, 6, 1, 12, tzinfo=UTC))


def test_a10_st_fcp_difal_rates_still_resolve_before_2029_and_zero_is_allowed():
    before = icms_rule(Decimal("18"), 2028, fcp_rate=Decimal("2"))
    assert resolve_at(before, datetime(2028, 6, 1, 12, tzinfo=UTC)).outcome.nfe_rates.fcp_rate
    zero = icms_rule(Decimal("16.2"), 2029, law_rate=Decimal("18"), fcp_rate=Decimal("0"))
    assert resolve_at(zero, datetime(2029, 6, 1, 12, tzinfo=UTC))


# ------------------------------------------------ synthetic engine fixtures ---
def _scope():
    return ExecutionScope(
        tenant_id="tenant-r1-rtc",
        unit_id="unit-r1-rtc",
        environment=FiscalEnvironment.HOMOLOGATION,
        correlation_id="corr-r1-rtc",
    )


def resolve_at(rule: TaxRule, instant: datetime):
    scope = _scope()
    product = FiscalProductProfile(
        profile_id="r1-rtc-product",
        product_id="r1-rtc-product",
        scope=scope,
        commercial_code="SKU-RTC",
        description="Produto sintético R1-RTC",
        ncm=NcmCode("21069090"),
        commercial_unit=FiscalUnitCode("UN"),
        taxable_unit=FiscalUnitCode("UN"),
        origin=ProductOrigin.NATIONAL,
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        gtin=Gtin("SEM GTIN"),
    )
    context = TaxRuleContext(
        scope=scope,
        instant=instant,
        jurisdiction=BrazilianJurisdiction("SP", "3550308"),
        tax_regime=TaxRegimeCode.NORMAL,
        document_kind=FiscalDocumentKind.NFE,
        operation_type=TaxOperationType.SALE,
        recipient_profile=RecipientTaxProfile.CONSUMER_FINAL,
        product=product,
    )
    return TaxRuleEngine().resolve(context, [rule])


def icms_rule(
    rate: Decimal, year: int, law_rate: Decimal | None = None, **extra: object
) -> TaxRule:
    reduced = 2029 <= year <= 2032 and law_rate is not None
    rates = NfeRateParameters(
        icms_rate=rate.quantize(Decimal("0.0001")),
        pis_rate=Decimal("0"),
        cofins_rate=Decimal("0"),
        pis_base="net",
        cofins_base="net",
        icms_rtc_transition=adct128_tag(year) if reduced else None,
        icms_rtc_law_rate=law_rate.quantize(Decimal("0.0001")) if reduced else None,
        **{
            name: value.quantize(Decimal("0.0001")) if isinstance(value, Decimal) else value
            for name, value in extra.items()
        },
    )
    sao_paulo = ZoneInfo("America/Sao_Paulo")
    return TaxRule(
        rule_id=f"synthetic-icms-{year}",
        version=1,
        selector=TaxRuleSelector(state_code="SP"),
        outcome=TaxRuleOutcome(
            cfop="5102", icms_code="00", pis_cst="07", cofins_cst="07", nfe_rates=rates
        ),
        source_normative="SINTETICO-R1-RTC",
        effective_from=datetime(year, 1, 1, tzinfo=sao_paulo),
        effective_to=datetime(year + 1, 1, 1, tzinfo=sao_paulo),
    )


# ---------------------------------------- finding 5: years without params ---
def test_finding5_quarterly_simulation_outside_2026_refuses_with_useful_message():
    with pytest.raises(FiscalValidationError, match="2028.*parâmetro oficial"):
        simulate(date(2028, 1, 1), object())


def test_finding5_unknown_tax_or_year_has_explicit_refusal():
    with pytest.raises(FiscalValidationError, match="sem cronograma RTC"):
        legacy_tax_position("IPI", date(2027, 1, 1))
    with pytest.raises(FiscalValidationError, match="2034 não tem fator"):
        adct128_tag(2034)
    assert legacy_tax_position("ICMS", date(2034, 1, 1)).status == "extinct"
