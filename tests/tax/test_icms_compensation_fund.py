"""R1-RTC bloco B: triagem do Fundo de Compensação de Benefícios do ICMS.

Dados sintéticos. A triagem é consultiva: não transmite, não estima valor e
sempre pede revisão humana.
"""
from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.icms_compensation_fund import (
    FUND_VERSION,
    assess_icms_compensation_fund,
    decode_fund_facts,
)


def facts(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "tax": "ICMS",
        "uf": "SP",
        "benefit_reference": "Decreto sintético 1/2020",
        "granted_on": "2020-03-01",
        "fixed_term": True,
        "conditioned": True,
        "lc160_registration_deposit": True,
        "lc160_art3_s2a": False,
        "conditions_met_timely": True,
        "zfm_alc": False,
        "regularity": {"rfb": True, "cadin": True, "fgts": True},
        "economic_repercussion_evidence": True,
        "review_reference": "synthetic-fund-review",
    }
    base.update(overrides)
    return base


def run(today: date, **overrides: Any) -> dict[str, Any]:
    return assess_icms_compensation_fund(decode_fund_facts(facts(**overrides)), today)


def test_complete_dossier_is_only_potential_with_human_review_and_no_value() -> None:
    result = run(date(2026, 12, 17))
    assert result["status"] == "potential"
    assert result["phase"] == "habilitation_window"
    assert result["estimated_cents"] is None
    assert result["transmission_authorized"] is False
    assert result["human_review_required"] is True
    assert result["engine_version"] == FUND_VERSION
    assert all(item["state"] == "present" for item in result["dossier"])


def test_iss_and_other_taxes_are_outside_the_fund() -> None:
    result = run(date(2026, 12, 17), tax="ISS")
    assert result["status"] == "not_applicable"
    assert "fund_covers_icms_only_ec132_art12" in result["reason_codes"]


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"granted_on": "2023-06-01"}, "benefit_granted_after_2023_05_31_ec132_art12_s4_i"),
        ({"fixed_term": False}, "benefit_not_onerous_ctn_178_ec132_art12_s3"),
        ({"conditioned": False}, "benefit_not_onerous_ctn_178_ec132_art12_s3"),
        ({"lc160_art3_s2a": True}, "lc160_art3_s2a_excluded_ec132_art12_s4_ii"),
        ({"conditions_met_timely": False}, "conditions_not_met_timely_ec132_art12_s5"),
    ],
)
def test_primary_source_exclusions(override: dict[str, Any], reason: str) -> None:
    result = run(date(2026, 12, 17), **override)
    assert result["status"] == "not_applicable"
    assert reason in result["reason_codes"]
    assert result["estimated_cents"] is None


def test_migrated_program_under_paragraph_10_keeps_original_grant_date() -> None:
    result = run(date(2026, 12, 17), granted_on="2023-08-01", migrated_from_granted_on="2021-01-01")
    assert result["status"] == "potential"
    assert "migrated_program_ec132_art12_s10_review" in result["reason_codes"]


def test_missing_evidence_blocks_with_checklist_not_guess() -> None:
    result = run(
        date(2026, 12, 17), lc160_registration_deposit=None,
        regularity={"rfb": True, "cadin": None, "fgts": False},
        economic_repercussion_evidence=None,
    )
    assert result["status"] == "insufficient_basis"
    states = {item["id"]: item["state"] for item in result["dossier"]}
    assert states["lc160_registration_deposit"] == "missing"
    assert states["regularity_cadin"] == "missing"
    assert states["regularity_fgts"] == "irregular"
    assert states["economic_repercussion"] == "missing"


def test_zfm_alc_is_not_covered_per_rfb_material_but_goes_to_review() -> None:
    result = run(date(2026, 12, 17), zfm_alc=True)
    assert result["status"] == "insufficient_basis"
    assert "zfm_alc_not_covered_rfb_material_review" in result["reason_codes"]


@pytest.mark.parametrize(
    ("today", "level", "days"),
    [
        (date(2026, 12, 17), "info", 745),
        (date(2028, 7, 4), "attention", 180),
        (date(2028, 10, 2), "urgent", 90),
        (date(2028, 12, 1), "critical", 30),
    ],
)
def test_deadline_alerts_count_to_end_of_habilitation_window(
    today: date, level: str, days: int,
) -> None:
    alert = run(today)["deadline_alert"]
    assert alert["deadline"] == "2028-12-31"
    assert alert["days_left"] == days
    assert alert["level"] == level
    assert alert["source_kind"] == "official_material"


def test_phases_follow_the_constitutional_compensation_period() -> None:
    assert run(date(2025, 12, 31))["phase"] == "before_habilitation_window"
    assert run(date(2029, 1, 1))["phase"] == "compensation_period"
    assert run(date(2032, 12, 31))["phase"] == "compensation_period"
    closed = run(date(2033, 1, 1))
    assert closed["phase"] == "closed"
    assert closed["status"] == "not_applicable"
    assert "fund_compensation_period_ended_ec132_art12" in closed["reason_codes"]


def test_after_habilitation_window_without_record_needs_review() -> None:
    result = run(date(2029, 2, 1))
    assert result["status"] == "insufficient_basis"
    assert "habilitation_record_required_after_window" in result["reason_codes"]
    ok = run(date(2029, 2, 1), habilitation_protocol="SINT-0001")
    assert ok["status"] == "potential"


def test_sources_mark_primary_and_secondary() -> None:
    sources = run(date(2026, 12, 17))["sources"]
    kinds = {row["id"]: row["kind"] for row in sources}
    assert kinds["ec132_art12"] == "primary"
    assert kinds["rfb_fcbf_material"] == "official_material"
    assert kinds["portaria_rfb_635_2025"] == "secondary"


def test_secondary_only_items_are_advisory_and_do_not_block() -> None:
    result = run(
        date(2026, 12, 17), regularity={"rfb": True, "cadin": None, "fgts": False},
        economic_repercussion_evidence=None,
    )
    assert result["status"] == "potential"
    assert "advisory_dossier_items_pending" in result["reason_codes"]


@pytest.mark.parametrize(
    "bad",
    [
        {"unknown": 1},
        {"granted_on": "2020-13-01"},
        {"fixed_term": "sim"},
        {"tax": ""},
        {"review_reference": ""},
        {"regularity": {"rfb": True}},
    ],
)
def test_decoder_rejects_bad_payloads(bad: dict[str, Any]) -> None:
    with pytest.raises(FiscalValidationError):
        decode_fund_facts(facts(**bad))
