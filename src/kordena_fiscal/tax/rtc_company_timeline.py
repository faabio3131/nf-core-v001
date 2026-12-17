"""R1-RTC bloco C: linha do tempo 2026-2033 da reforma, por perfil de empresa.

Só datas, fatores e alíquotas que a própria EC 132/2023 fixa (ADCT arts. 125
a 129). A alíquota de referência da CBS a partir de 2027 e as alíquotas de
ICMS/ISS fixadas em lei estadual ou municipal não são inventadas: aparecem
como pendentes. Não calcula imposto nem estima valor.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.icms_compensation_fund import (
    COMPENSATION_END,
    COMPENSATION_START,
    HABILITATION_END,
    HABILITATION_START,
)
from kordena_fiscal.tax.rtc_transition import (
    ADCT128_TENTHS,
    EC132_SOURCE,
    SCHEDULE_VERSION,
    legacy_tax_position,
)

TIMELINE_VERSION = "nfcore.rtc-company-timeline/2026-12-17-v1"
_TAXES = {"PIS_COFINS", "IPI", "ICMS", "ISS"}
_REGIMES = {"NORMAL", "SIMPLES"}


def _local_tax(tax: str, year: int) -> str:
    position = legacy_tax_position(tax, date(year, 1, 1)).as_json()
    if position["status"] == "extinct":
        return "extinct"
    if year in ADCT128_TENTHS:
        return f"{ADCT128_TENTHS[year]}/10_of_rate_fixed_in_law"
    return "full_rate_fixed_in_law"


def _fund(year: int) -> str | None:
    if HABILITATION_START.year <= year <= HABILITATION_END.year:
        return "habilitation_window"
    if COMPENSATION_START.year <= year <= COMPENSATION_END.year:
        return "compensation_period"
    return None


def _year(year: int, taxes: set[str], fund: bool) -> dict[str, Any]:
    row: dict[str, Any] = {"year": year}
    if year == 2026:
        row["ibs"] = {"state": "0.1000", "municipal": None, "basis": "EC 132/2023, ADCT art. 125"}
        row["cbs"] = {"rate": "0.9000", "status": "test_rate",
                      "basis": "EC 132/2023, ADCT art. 125"}
    elif year in (2027, 2028):
        row["ibs"] = {"state": "0.0500", "municipal": "0.0500",
                      "basis": "EC 132/2023, ADCT art. 127"}
        row["cbs"] = {"rate": None, "status": "reference_rate_not_published",
                      "basis": "EC 132/2023, ADCT art. 126, I e art. 127, p.u. (−0,1 p.p.)"}
    else:
        row["ibs"] = {"state": None, "municipal": None, "status": "reference_rate_not_published"}
        row["cbs"] = {"rate": None, "status": "reference_rate_not_published"}
    if "PIS_COFINS" in taxes:
        row["pis_cofins"] = "in_force" if year < 2027 else "extinct"
    if "IPI" in taxes:
        row["ipi"] = "in_force" if year < 2027 else "zero_rate_except_zfm"
    for tax in ("ICMS", "ISS"):
        if tax in taxes:
            row[tax.lower()] = _local_tax(tax, year)
    row["icms_fund"] = _fund(year) if fund else None
    return row


def company_rtc_timeline(
    *, regime: str, taxes: set[str], icms_onerous_benefit: bool,
) -> dict[str, Any]:
    if regime not in _REGIMES:
        raise FiscalValidationError("linha do tempo RTC: regime não suportado")
    if not isinstance(taxes, set) or not taxes or not taxes <= _TAXES:
        raise FiscalValidationError("linha do tempo RTC: tributos inválidos")
    if type(icms_onerous_benefit) is not bool or (icms_onerous_benefit and "ICMS" not in taxes):
        raise FiscalValidationError("linha do tempo RTC: benefício de ICMS sem ICMS")
    reasons: list[str] = []
    if regime == "SIMPLES":
        reasons.append("simples_nacional_rtc_rules_review_required")
    return {
        "engine_version": TIMELINE_VERSION,
        "schedule_version": SCHEDULE_VERSION,
        "status": "insufficient_basis" if reasons else "informative",
        "reason_codes": reasons,
        "years": [_year(year, taxes, icms_onerous_benefit) for year in range(2026, 2034)],
        "source": EC132_SOURCE,
        "estimated_cents": None,
        "human_review_required": True,
    }
