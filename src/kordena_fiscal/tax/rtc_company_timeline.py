"""R1-RTC bloco C: linha do tempo 2026-2033 da reforma, por perfil de empresa.

Só datas, fatores e alíquotas que a própria EC 132/2023 fixa (ADCT arts. 125
a 129). A alíquota de referência da CBS a partir de 2027 e as alíquotas de
ICMS/ISS fixadas em lei estadual ou municipal não são inventadas: aparecem
como pendentes. Não calcula imposto nem estima valor.

A6 (regimes): Lucro Presumido e Lucro Real ficam no regime regular do IBS e
da CBS (LC 214/2025, art. 41, § 1º). Simples Nacional e MEI seguem as regras
próprias (art. 41, § 2º); o optante do Simples pode apurar IBS e CBS pelo
regime regular (§ 3º). A forma de recolhimento do Simples a partir de 2027
nunca é inferida: vem do resolvedor `resolve_simples_ibs_cbs_mode`, que exige
a prova da opção. O que ainda não tem fonte primária lida (parcela de
ICMS/ISS dentro do DAS em 2029–2032 e as regras do MEI) fica como revisão.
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
from kordena_fiscal.tax.regimes import SimplesIbsCbsMode
from kordena_fiscal.tax.rtc_transition import (
    ADCT128_TENTHS,
    EC132_SOURCE,
    SCHEDULE_VERSION,
    legacy_tax_position,
)

TIMELINE_VERSION = "nfcore.rtc-company-timeline/2026-12-18-v2"
_TAXES = {"PIS_COFINS", "IPI", "ICMS", "ISS"}
_REGULAR = {"NORMAL", "LUCRO_PRESUMIDO", "LUCRO_REAL"}
_REGIMES = _REGULAR | {"SIMPLES", "MEI"}
_LC214_ART41 = "LC 214/2025, art. 41"
_SIMPLES_2026 = "LC 214/2025, art. 41, §§ 2º–4º; Resoluções CGSN 190 e 191/2026"
_ELECTED = {SimplesIbsCbsMode.SIMPLES_UNIFIED, SimplesIbsCbsMode.REGULAR_SEPARATE}


def _ibs_cbs_regime(
    regime: str, year: int, mode: SimplesIbsCbsMode | None,
) -> dict[str, Any]:
    if regime in _REGULAR:
        return {"mode": "regular", "acquirer_credit": "regular_rules",
                "basis": f"{_LC214_ART41}, § 1º"}
    if regime == "MEI":
        return {"mode": "mei_rules_not_modeled", "acquirer_credit": None,
                "basis": f"{_LC214_ART41}, § 2º"}
    if year < 2027:
        return {"mode": SimplesIbsCbsMode.NOT_EFFECTIVE_IN_SIMPLES_2026.value,
                "acquirer_credit": None, "basis": _SIMPLES_2026}
    if mode is None:
        return {"mode": "election_evidence_required", "acquirer_credit": None,
                "basis": f"{_LC214_ART41}, §§ 3º–4º"}
    if mode is SimplesIbsCbsMode.REGULAR_SEPARATE:
        return {"mode": mode.value, "acquirer_credit": "regular_rules",
                "basis": f"{_LC214_ART41}, § 3º"}
    return {"mode": mode.value,
            "optant_credit": "not_appropriable",
            "acquirer_credit": "allowed_by_art_47_par_9_II_extent_under_review",
            "basis": "LC 214/2025, art. 41, § 2º e art. 47, § 9º"}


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


def _year(
    year: int, taxes: set[str], fund: bool, regime: str, mode: SimplesIbsCbsMode | None,
) -> dict[str, Any]:
    row: dict[str, Any] = {"year": year,
                           "ibs_cbs_regime": _ibs_cbs_regime(regime, year, mode)}
    if year == 2026 and regime not in _REGULAR:
        status = ("not_effective_in_simples_2026" if regime == "SIMPLES"
                  else "mei_rules_not_modeled")
        row["ibs"] = {"state": None, "municipal": None, "status": status}
        row["cbs"] = {"rate": None, "status": status}
    elif year == 2026:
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
            local = _local_tax(tax, year)
            if regime not in _REGULAR and local != "extinct":
                # The ADCT 128 factor applies to the rate fixed in law; how it
                # reaches the ICMS/ISS share of the DAS or the SIMEI fixed
                # amount has no primary source read yet. Before 2029 the
                # transition does not touch these taxes.
                local = ("das_share_transition_review_required" if year in ADCT128_TENTHS
                         else "simples_das_share_unchanged" if regime == "SIMPLES"
                         else "simei_fixed_amount_unchanged")
            row[tax.lower()] = local
    row["icms_fund"] = _fund(year) if fund else None
    return row


def company_rtc_timeline(
    *, regime: str, taxes: set[str], icms_onerous_benefit: bool,
    simples_ibs_cbs_mode: SimplesIbsCbsMode | None = None,
) -> dict[str, Any]:
    if regime not in _REGIMES:
        raise FiscalValidationError("linha do tempo RTC: regime não suportado")
    if not isinstance(taxes, set) or not taxes or not taxes <= _TAXES:
        raise FiscalValidationError("linha do tempo RTC: tributos inválidos")
    if type(icms_onerous_benefit) is not bool or (icms_onerous_benefit and "ICMS" not in taxes):
        raise FiscalValidationError("linha do tempo RTC: benefício de ICMS sem ICMS")
    if simples_ibs_cbs_mode is not None and (
        regime != "SIMPLES" or not isinstance(simples_ibs_cbs_mode, SimplesIbsCbsMode)
        or simples_ibs_cbs_mode not in _ELECTED
    ):
        raise FiscalValidationError(
            "linha do tempo RTC: forma do IBS/CBS no Simples só vale para Simples e deve "
            "vir do resolvedor da opção"
        )
    reasons: list[str] = []
    if regime == "SIMPLES":
        reasons.append("simples_nacional_rtc_rules_review_required")
        if simples_ibs_cbs_mode is None:
            reasons.append("simples_ibs_cbs_election_evidence_required")
        else:
            reasons.append("simples_election_may_change_by_period")
    if regime == "MEI":
        reasons.append("mei_rtc_rules_not_modeled")
    return {
        "engine_version": TIMELINE_VERSION,
        "schedule_version": SCHEDULE_VERSION,
        "status": "insufficient_basis" if reasons else "informative",
        "reason_codes": reasons,
        "regime": regime,
        "years": [
            _year(year, taxes, icms_onerous_benefit, regime, simples_ibs_cbs_mode)
            for year in range(2026, 2034)
        ],
        "source": EC132_SOURCE,
        "estimated_cents": None,
        "human_review_required": True,
    }
