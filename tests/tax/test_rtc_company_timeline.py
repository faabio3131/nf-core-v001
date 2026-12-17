"""R1-RTC bloco C: linha do tempo 2026-2033 por empresa, sem alíquota inventada."""
from __future__ import annotations

import pytest

from kordena_fiscal.domain import FiscalValidationError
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
        {"regime": "MEI", "taxes": {"ICMS"}, "icms_onerous_benefit": False},
        {"regime": "NORMAL", "taxes": {"IOF"}, "icms_onerous_benefit": False},
        {"regime": "NORMAL", "taxes": set(), "icms_onerous_benefit": False},
        {"regime": "NORMAL", "taxes": {"ISS"}, "icms_onerous_benefit": True},
    ],
)
def test_invalid_profiles_are_refused(kwargs: dict[str, object]) -> None:
    with pytest.raises(FiscalValidationError):
        company_rtc_timeline(**kwargs)  # type: ignore[arg-type]
