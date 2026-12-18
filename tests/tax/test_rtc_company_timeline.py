"""R1-RTC bloco C: linha do tempo 2026-2033 por empresa, sem alíquota inventada."""
from __future__ import annotations

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.regimes import SimplesIbsCbsMode
from kordena_fiscal.tax.rtc_company_timeline import company_rtc_timeline


def years(result: dict[str, object]) -> dict[int, dict[str, object]]:
    rows = result["years"]
    assert isinstance(rows, list)
    return {row["year"]: row for row in rows}


def test_normal_regime_with_all_legacy_taxes() -> None:
    result = company_rtc_timeline(
        regime="NORMAL", taxes={"PIS_COFINS", "IPI", "ICMS", "ISS"},
        icms_onerous_benefit=True,
    )
    by_year = years(result)
    assert sorted(by_year) == list(range(2026, 2034))
    y2026 = by_year[2026]
    assert y2026["ibs"] == {
        "state": "0.1000", "municipal": None, "basis": "EC 132/2023, ADCT art. 125",
    }
    assert y2026["cbs"]["rate"] == "0.9000"
    assert by_year[2027]["ibs"] == {"state": "0.0500", "municipal": "0.0500",
                                    "basis": "EC 132/2023, ADCT art. 127"}
    assert by_year[2027]["cbs"]["rate"] is None
    assert by_year[2027]["cbs"]["status"] == "reference_rate_not_published"
    assert by_year[2027]["pis_cofins"] == "extinct"
    assert by_year[2027]["ipi"] == "zero_rate_except_zfm"
    assert by_year[2028]["icms"] == "full_rate_fixed_in_law"
    assert by_year[2030]["icms"] == "8/10_of_rate_fixed_in_law"
    assert by_year[2032]["iss"] == "6/10_of_rate_fixed_in_law"
    assert by_year[2033]["icms"] == "extinct"
    assert by_year[2026]["icms_fund"] == "habilitation_window"
    assert by_year[2030]["icms_fund"] == "compensation_period"
    assert by_year[2033]["icms_fund"] is None
    assert result["estimated_cents"] is None
    assert result["human_review_required"] is True


def test_taxes_not_used_by_the_company_are_omitted() -> None:
    by_year = years(company_rtc_timeline(regime="NORMAL", taxes={"ISS"},
                                         icms_onerous_benefit=False))
    assert by_year[2030]["iss"] == "8/10_of_rate_fixed_in_law"
    assert "icms" not in by_year[2030]
    assert "ipi" not in by_year[2027]
    assert by_year[2026]["icms_fund"] is None


def test_simples_nacional_needs_review_instead_of_guessing() -> None:
    result = company_rtc_timeline(regime="SIMPLES", taxes={"ICMS"}, icms_onerous_benefit=False)
    assert result["status"] == "insufficient_basis"
    assert "simples_nacional_rtc_rules_review_required" in result["reason_codes"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"regime": "EIRELI", "taxes": {"ICMS"}, "icms_onerous_benefit": False},
        {"regime": "LUCRO_REAL", "taxes": {"ICMS"}, "icms_onerous_benefit": False,
         "simples_ibs_cbs_mode": SimplesIbsCbsMode.SIMPLES_UNIFIED},
        {"regime": "SIMPLES", "taxes": {"ICMS"}, "icms_onerous_benefit": False,
         "simples_ibs_cbs_mode": SimplesIbsCbsMode.NOT_EFFECTIVE_IN_SIMPLES_2026},
        {"regime": "SIMPLES", "taxes": {"ICMS"}, "icms_onerous_benefit": False,
         "simples_ibs_cbs_mode": "simples_unified"},
        {"regime": "NORMAL", "taxes": {"IOF"}, "icms_onerous_benefit": False},
        {"regime": "NORMAL", "taxes": set(), "icms_onerous_benefit": False},
        {"regime": "NORMAL", "taxes": {"ISS"}, "icms_onerous_benefit": True},
    ],
)
def test_invalid_profiles_are_refused(kwargs: dict[str, object]) -> None:
    with pytest.raises(FiscalValidationError):
        company_rtc_timeline(**kwargs)  # type: ignore[arg-type]


# A6: matriz por regime.


@pytest.mark.parametrize("regime", ["NORMAL", "LUCRO_PRESUMIDO", "LUCRO_REAL"])
def test_presumido_and_real_are_in_the_regular_ibs_cbs_regime(regime: str) -> None:
    result = company_rtc_timeline(regime=regime, taxes={"PIS_COFINS", "ICMS"},
                                  icms_onerous_benefit=False)
    by_year = years(result)
    assert result["status"] == "informative"
    assert result["regime"] == regime
    for year in range(2026, 2034):
        assert by_year[year]["ibs_cbs_regime"]["mode"] == "regular"
        assert by_year[year]["ibs_cbs_regime"]["basis"] == "LC 214/2025, art. 41, § 1º"
    assert by_year[2026]["cbs"]["rate"] == "0.9000"
    assert by_year[2030]["icms"] == "8/10_of_rate_fixed_in_law"


def test_simples_has_no_ibs_cbs_test_rate_in_2026_and_needs_election_from_2027() -> None:
    result = company_rtc_timeline(regime="SIMPLES", taxes={"ICMS", "PIS_COFINS"},
                                  icms_onerous_benefit=False)
    by_year = years(result)
    assert result["status"] == "insufficient_basis"
    assert "simples_ibs_cbs_election_evidence_required" in result["reason_codes"]
    assert by_year[2026]["ibs_cbs_regime"]["mode"] == "not_effective_in_simples_2026"
    assert by_year[2026]["cbs"] == {"rate": None, "status": "not_effective_in_simples_2026"}
    assert by_year[2026]["ibs"]["state"] is None
    assert by_year[2027]["ibs_cbs_regime"]["mode"] == "election_evidence_required"
    assert by_year[2027]["pis_cofins"] == "extinct"
    # The ADCT 128 factor is never applied to the DAS share by inference.
    assert by_year[2028]["icms"] == "simples_das_share_unchanged"
    assert by_year[2030]["icms"] == "das_share_transition_review_required"
    assert by_year[2033]["icms"] == "extinct"


def test_simples_unified_blocks_optant_credit_and_regular_option_follows_regular_rules() -> None:
    unified = years(company_rtc_timeline(
        regime="SIMPLES", taxes={"ISS"}, icms_onerous_benefit=False,
        simples_ibs_cbs_mode=SimplesIbsCbsMode.SIMPLES_UNIFIED,
    ))
    assert unified[2026]["ibs_cbs_regime"]["mode"] == "not_effective_in_simples_2026"
    assert unified[2027]["ibs_cbs_regime"] == {
        "mode": "simples_unified",
        "optant_credit": "not_appropriable",
        "acquirer_credit": "allowed_by_art_47_par_9_II_extent_under_review",
        "basis": "LC 214/2025, art. 41, § 2º e art. 47, § 9º",
    }
    regular = company_rtc_timeline(
        regime="SIMPLES", taxes={"ISS"}, icms_onerous_benefit=False,
        simples_ibs_cbs_mode=SimplesIbsCbsMode.REGULAR_SEPARATE,
    )
    assert "simples_election_may_change_by_period" in regular["reason_codes"]
    assert years(regular)[2031]["ibs_cbs_regime"]["mode"] == "regular_separate"
    assert years(regular)[2031]["ibs_cbs_regime"]["acquirer_credit"] == "regular_rules"


def test_mei_is_never_guessed() -> None:
    result = company_rtc_timeline(regime="MEI", taxes={"ICMS"}, icms_onerous_benefit=False)
    by_year = years(result)
    assert result["status"] == "insufficient_basis"
    assert result["reason_codes"] == ["mei_rtc_rules_not_modeled"]
    assert by_year[2026]["cbs"]["status"] == "mei_rules_not_modeled"
    assert by_year[2029]["ibs_cbs_regime"]["mode"] == "mei_rules_not_modeled"
    assert by_year[2029]["icms"] == "das_share_transition_review_required"
    assert by_year[2026]["icms"] == "simei_fixed_amount_unchanged"
    assert result["estimated_cents"] is None
