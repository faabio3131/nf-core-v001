"""Testes V3 para A8 — Cesta Básica (100%) e reduções 30%/60% integradas à NF-e."""

from __future__ import annotations

from decimal import Decimal

import pytest

from kordena_fiscal.domain import FiscalValidationError, TaxRegimeCode
from kordena_fiscal.tax.models import TaxDecision, TaxRuleOutcome
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters, calculate_nfe_line
from kordena_fiscal.tax.rtc_reductions import (
    ReviewedRtcReductionAuthority,
    RtcReductionRule,
    compute_effective_rate,
    validate_nfe_rtc_reduction_policy,
)


def _decision_cst200(
    *,
    c_class_trib: str = "200001",
    reduction_pct: Decimal = Decimal("100.0000"),
    authority: ReviewedRtcReductionAuthority | None = None,
) -> TaxDecision:
    policy = NfeRateParameters(
        icms_rate=Decimal("18.0000"),
        pis_rate=Decimal("1.6500"),
        cofins_rate=Decimal("7.6000"),
        pis_base="net",
        cofins_base="net",
        rtc_uf_rate=Decimal("0.1000"),
        rtc_municipal_rate=Decimal("0.0000"),
        rtc_cbs_rate=Decimal("0.9000"),
        rtc_base_mode="net",
        rtc_financial_mode="informational_2026",
        rtc_uf_reduction_rate=reduction_pct,
        rtc_municipal_reduction_rate=reduction_pct,
        rtc_cbs_reduction_rate=reduction_pct,
        rtc_reduction_authority=authority,
    )
    outcome = TaxRuleOutcome(
        cfop="5102",
        icms_code="00",
        pis_cst="01",
        cofins_cst="01",
        nfe_rates=policy,
        ibs_cbs_cst_code="200",
        ibs_cbs_classification_code=c_class_trib,
        ibs_cbs_classification_table_version="V0073",
    )
    return TaxDecision(
        rule_id="rule-a8-test",
        rule_version=1,
        source_normative="LC 214/2025 Anexo I",
        outcome=outcome,
        rank=(1, 1, 1),
    )


def test_a8_cesta_basica_zero_effective_rate_with_backend_authority() -> None:
    authority = ReviewedRtcReductionAuthority.issue_backend(
        c_class_trib="200001",
        category="cesta_basica_nacional_zero",
        legal_basis="LC 214/2025 art. 125 Anexo I",
        reviewed_by="auditor.fiscal@fmtec",
        approval_reference="REV-A8-2026-001",
        rule_id="rule-a8-test",
    )
    rule = RtcReductionRule(
        c_class_trib="200001",
        cst="200",
        category="cesta_basica_nacional_zero",
        reduction_pct=Decimal("100.0000"),
        authority=authority,
    )
    assert rule.effective_rates(
        ibs_uf_nominal=Decimal("0.1000"),
        ibs_mun_nominal=Decimal("0.0000"),
        cbs_nominal=Decimal("0.9000"),
    ) == (Decimal("0.0000"), Decimal("0.0000"), Decimal("0.0000"))

    calc = calculate_nfe_line(
        _decision_cst200(
            c_class_trib="200001",
            reduction_pct=Decimal("100.0000"),
            authority=authority,
        ),
        net_amount=Decimal("1000.00"),
        regime=TaxRegimeCode.NORMAL,
    )
    assert calc.rtc_ibs_uf_amount == Decimal("0.00")
    assert calc.rtc_ibs_municipal_amount == Decimal("0.00")
    assert calc.rtc_cbs_amount == Decimal("0.00")


def test_a8_60_and_30_reduction_integrated_in_nfe_calculation() -> None:
    auth_60 = ReviewedRtcReductionAuthority.issue_backend(
        c_class_trib="200003",
        category="reducao_60_pct",
        legal_basis="LC 214/2025 art. 126",
        reviewed_by="auditor.fiscal@fmtec",
        approval_reference="REV-A8-2026-002",
        rule_id="rule-a8-test",
    )
    calc_60 = calculate_nfe_line(
        _decision_cst200(
            c_class_trib="200003",
            reduction_pct=Decimal("60.0000"),
            authority=auth_60,
        ),
        net_amount=Decimal("1000.00"),
        regime=TaxRegimeCode.NORMAL,
    )
    # 0.1000 * 0.4 = 0.0400% -> 1000 * 0.0004 = 0.40; 0.9000 * 0.4 = 0.3600% -> 3.60
    assert calc_60.rtc_ibs_uf_amount == Decimal("0.40")
    assert calc_60.rtc_cbs_amount == Decimal("3.60")

    assert compute_effective_rate(Decimal("0.9000"), Decimal("30.0000")) == Decimal("0.6300")


def test_a8_rejects_tampered_seal_and_client_spoofing() -> None:
    with pytest.raises(FiscalValidationError, match="selo de elegibilidade"):
        ReviewedRtcReductionAuthority(
            c_class_trib="200001",
            category="cesta_basica_nacional_zero",
            reduction_pct=Decimal("100.0000"),
            legal_basis="LC 214/2025",
            reviewed_by="attacker",
            approval_reference="FAKE",
            rule_id="rule-x",
            authority_seal="0" * 64,
        )

    with pytest.raises(FiscalValidationError, match="backend-verified"):
        NfeRateParameters(
            icms_rate=Decimal("18.0000"),
            pis_rate=Decimal("1.6500"),
            cofins_rate=Decimal("7.6000"),
            pis_base="net",
            cofins_base="net",
            rtc_reduction_authority=True,  # type: ignore[arg-type]
        )


def test_a8_rejects_mismatch_between_authority_and_nfe_policy() -> None:
    auth_30 = ReviewedRtcReductionAuthority.issue_backend(
        c_class_trib="200005",
        category="reducao_30_pct",
        legal_basis="LC 214/2025 art. 127",
        reviewed_by="auditor",
        approval_reference="REV-A8-003",
        rule_id="rule-a8-test",
    )
    with pytest.raises(FiscalValidationError, match="divergem da autoridade"):
        validate_nfe_rtc_reduction_policy(
            rtc_cst="200",
            c_class_trib="200005",
            uf_reduction=Decimal("60.0000"),
            municipal_reduction=Decimal("60.0000"),
            cbs_reduction=Decimal("60.0000"),
            authority=auth_30,
        )
