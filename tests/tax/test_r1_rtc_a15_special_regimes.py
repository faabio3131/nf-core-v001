"""Testes V3 para A15 — Imposto Seletivo, Monofásico e ZFM/ALC integrados à NF-e."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from kordena_fiscal.domain import FiscalValidationError, TaxRegimeCode
from kordena_fiscal.tax.models import TaxDecision, TaxRuleOutcome
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters, calculate_nfe_line
from kordena_fiscal.tax.rtc_special_regimes import (
    VerifiedSuframaStatus,
    calculate_monophasic_ad_rem_preview,
    validate_nfe_rtc_special_regime,
)


def _decision_with_special_regime(
    *,
    special_regime: str,
    suframa: VerifiedSuframaStatus | None = None,
    op_date: date | None = None,
) -> TaxDecision:
    policy = NfeRateParameters(
        icms_rate=Decimal("18.0000"),
        pis_rate=Decimal("1.6500"),
        cofins_rate=Decimal("7.6000"),
        pis_base="net",
        cofins_base="net",
        rtc_special_regime=special_regime,  # type: ignore[arg-type]
        rtc_suframa_evidence=suframa,
        rtc_operation_date=op_date,
    )
    outcome = TaxRuleOutcome(
        cfop="6102",
        icms_code="00",
        pis_cst="01",
        cofins_cst="01",
        nfe_rates=policy,
    )
    return TaxDecision(
        rule_id="rule-a15-test",
        rule_version=1,
        source_normative="LC 214/2025",
        outcome=outcome,
        rank=(1, 1, 1),
    )


def test_a15_seletivo_and_monofasico_fail_closed_in_nfe_calculation() -> None:
    with pytest.raises(FiscalValidationError, match="Imposto Seletivo"):
        calculate_nfe_line(
            _decision_with_special_regime(special_regime="seletivo"),
            net_amount=Decimal("500.00"),
            regime=TaxRegimeCode.NORMAL,
        )
    with pytest.raises(FiscalValidationError, match="monofasico"):
        calculate_nfe_line(
            _decision_with_special_regime(special_regime="monofasico"),
            net_amount=Decimal("500.00"),
            regime=TaxRegimeCode.NORMAL,
        )


def test_a15_monophasic_ad_rem_preview_deterministic() -> None:
    amount = calculate_monophasic_ad_rem_preview(
        taxable_quantity=Decimal("1000.0000"),
        ad_rem_rate=Decimal("1.4500"),
        normative_reference="LC 214/2025 art. 172",
        unit_code="L",
    )
    assert amount == Decimal("1450.00")


def test_a15_zfm_alc_requires_backend_verified_suframa_and_blocks_xml_until_xsd() -> None:
    valid_suframa = VerifiedSuframaStatus.issue_backend(
        registration_number="200123456",
        zone_code="ZFM",
        active=True,
        verified_at=date(2026, 12, 1),
        expires_at=date(2026, 12, 31),
        verified_by="suframa-sync-worker",
        verification_reference="SUF-2026-9981",
    )
    # No calculo consultivo NF-e, evidencia valida passa
    calc = calculate_nfe_line(
        _decision_with_special_regime(
            special_regime="zfm_alc",
            suframa=valid_suframa,
            op_date=date(2026, 12, 18),
        ),
        net_amount=Decimal("200.00"),
        regime=TaxRegimeCode.NORMAL,
    )
    assert calc.icms_amount == Decimal("36.00")

    # Na emissao XML, permanece fail-closed ate homologacao XSD
    with pytest.raises(FiscalValidationError, match="homologacao XSD"):
        validate_nfe_rtc_special_regime(
            special_regime="zfm_alc",
            operation_date=date(2026, 12, 18),
            suframa_evidence=valid_suframa,
            for_xml_emission=True,
        )

    # Evidencia expirada falha fechado no calculo NF-e
    with pytest.raises(FiscalValidationError, match="expirada"):
        calculate_nfe_line(
            _decision_with_special_regime(
                special_regime="zfm_alc",
                suframa=valid_suframa,
                op_date=date(2027, 1, 5),
            ),
            net_amount=Decimal("200.00"),
            regime=TaxRegimeCode.NORMAL,
        )

    # Autodeclaracao de cliente (string/dict) e rejeitada
    with pytest.raises(FiscalValidationError, match="backend-verified"):
        NfeRateParameters(
            icms_rate=Decimal("18.0000"),
            pis_rate=Decimal("1.6500"),
            cofins_rate=Decimal("7.6000"),
            pis_base="net",
            cofins_base="net",
            rtc_special_regime="zfm_alc",
            rtc_suframa_evidence="200123456",  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("operation_date", [date(2027, 2, 1), date(2027, 2, 2)])
def test_a15_published_effect_date_does_not_unlock_unverified_schema(operation_date: date) -> None:
    with pytest.raises(FiscalValidationError, match="tabela e schema IS"):
        validate_nfe_rtc_special_regime(
            special_regime="seletivo",
            operation_date=operation_date,
            for_xml_emission=True,
        )
