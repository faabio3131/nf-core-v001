"""R1-RTC C5: a linha do tempo da reforma por empresa na Central de Economia.

Read only. The company's own canonical facts choose the timeline's inputs:
- the regime comes from the reviewed federal regime declaration for the month,
  or, when none resolves, from the profile's CRT, and the answer says which;
- ICMS and ISS come from the profile's state and municipal registrations;
  IPI is never inferred;
- the ICMS fund line appears only when a fund triage of this issuer is not
  "not_applicable";
- the Simples IBS/CBS mode is passed only when a reviewed 2027 election exists.
Nothing estimates a value or invents a rate: `company_rtc_timeline` keeps
unpublished rates as pending, and every answer needs human review.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date
from typing import Any

from fastapi import HTTPException

from kordena_fiscal.application.icms_compensation_fund_service import list_fund_records
from kordena_fiscal.application.simples_segregation_service import (
    TRANSITION_SCHEMA,
    reviewed_snapshot_mode,
)
from kordena_fiscal.domain import (
    ExecutionScope,
    FiscalEnvironment,
    FiscalProfile,
    FiscalValidationError,
    TaxRegimeCode,
)
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.security.human_identity import AuthenticatedHuman
from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime, SimplesIbsCbsMode
from kordena_fiscal.tax.rtc_company_timeline import company_rtc_timeline

from .federal_benefits_api import (
    _authorized_federal_scope,
    build_federal_issuer_verifier,
    monthly_issuer_profile,
)
from .portal_evidence import SurfaceReader

RtcTimelineRunner = Callable[[AuthenticatedHuman, str, FiscalEnvironment, date], dict[str, Any]]

_FEDERAL = {
    FederalIncomeTaxRegime.LUCRO_PRESUMIDO: "LUCRO_PRESUMIDO",
    FederalIncomeTaxRegime.LUCRO_REAL: "LUCRO_REAL",
    FederalIncomeTaxRegime.SIMPLES_NACIONAL: "SIMPLES",
}
_CRT = {
    TaxRegimeCode.SIMPLES_NACIONAL: "SIMPLES",
    TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT: "SIMPLES",
    TaxRegimeCode.NORMAL: "NORMAL",
    TaxRegimeCode.MEI: "MEI",
}
_ELECTED = {SimplesIbsCbsMode.SIMPLES_UNIFIED, SimplesIbsCbsMode.REGULAR_SEPARATE}
_FUND_OPEN = {"potential", "insufficient_basis"}
# Next step per reason, in plain Portuguese for the Portal. Only steps the
# Portal or the accountant can take; none transmits or files anything.
_NEXT_STEPS = {
    "federal_regime_declaration_missing":
        "Registrar a declaração do regime federal (Presumido, Real ou Simples) da empresa.",
    "simples_ibs_cbs_election_evidence_required":
        "Registrar a prova da opção do Simples para IBS e CBS a partir de 2027.",
    "simples_nacional_rtc_rules_review_required":
        "Revisar com o contador a parcela de ICMS e ISS dentro do DAS em 2029–2032.",
    "simples_election_may_change_by_period":
        "Conferir a opção do Simples a cada período de apuração.",
    "mei_rtc_rules_not_modeled":
        "Revisar com o contador as regras do MEI na reforma; ainda não modeladas.",
    "icms_fund_triage_open":
        "Concluir a triagem do Fundo de Compensação do ICMS (aba Fundo do ICMS).",
    "icms_fund_without_icms_registration":
        "Conferir a inscrição estadual: há triagem do Fundo do ICMS sem ICMS no perfil.",
    "ipi_not_inferred":
        "Informar ao contador se a empresa recolhe IPI; o sistema não presume.",
}


def _regime(
    verify: Callable[[str, date], Any], profile: FiscalProfile, competence: date,
) -> tuple[str, str]:
    try:
        reviewed = verify(profile.cnpj.value, competence)
    except FiscalValidationError:
        return _CRT[profile.tax_regime], "profile_crt"
    regime = _FEDERAL[reviewed.regime]
    if profile.tax_regime is TaxRegimeCode.MEI:
        return "MEI", "profile_crt"
    return regime, "federal_regime_declaration"


def _simples_mode(
    store: EconomyStore, profile: FiscalProfile, scope: ExecutionScope,
) -> SimplesIbsCbsMode | None:
    election = date(2027, 1, 1)
    snapshot = store.unique_monthly_snapshot(profile.cnpj.value, election, TRANSITION_SCHEMA)
    if snapshot is None:
        return None
    try:
        mode = reviewed_snapshot_mode(profile, snapshot, election, scope.identity_material)
    except (FiscalValidationError, TypeError, ValueError, KeyError, OverflowError):
        return None
    return mode if mode in _ELECTED else None


def build_rtc_timeline_runner(
    reader: SurfaceReader,
    store_factory: Callable[[ExecutionScope], AbstractContextManager[EconomyStore]],
    uow_factory: Callable[[], AbstractContextManager[Any]],
) -> RtcTimelineRunner:
    def run(
        authority: AuthenticatedHuman, unit: str, environment: FiscalEnvironment,
        competence: date,
    ) -> dict[str, Any]:
        scope = _authorized_federal_scope(reader, authority, unit, environment)
        try:
            profile, _, _ = monthly_issuer_profile(uow_factory, scope, competence)
            with store_factory(scope) as store:
                verify = build_federal_issuer_verifier(uow_factory, scope, store)
                regime, regime_source = _regime(verify, profile, competence)
                taxes = {"PIS_COFINS"}
                if not profile.state_registration.exempt:
                    taxes.add("ICMS")
                if profile.municipal_registration is not None:
                    taxes.add("ISS")
                funds = list_fund_records(store, profile.cnpj)["records"]
                fund_open = any(row["status"] in _FUND_OPEN for row in funds)
                mode = (_simples_mode(store, profile, scope) if regime == "SIMPLES"
                        else None)
            timeline = company_rtc_timeline(
                regime=regime, taxes=taxes,
                icms_onerous_benefit=fund_open and "ICMS" in taxes,
                simples_ibs_cbs_mode=mode,
            )
        except FiscalValidationError:
            raise HTTPException(
                422, detail={"code": "RTC_TIMELINE_EVIDENCE_INSUFFICIENT"},
            ) from None
        declaration_missing = regime_source == "profile_crt" and regime != "MEI"
        notes = (["federal_regime_declaration_missing"] if declaration_missing else [])
        notes += list(timeline["reason_codes"])
        if fund_open:
            notes.append("icms_fund_triage_open" if "ICMS" in taxes
                         else "icms_fund_without_icms_registration")
        notes.append("ipi_not_inferred")
        timeline["inputs"] = {
            "competence": competence.isoformat(),
            "regime_source": regime_source,
            "taxes": sorted(taxes),
            "taxes_source": "profile_registrations",
            "icms_fund_records": len(funds),
            "simples_election": mode.value if mode is not None else None,
        }
        timeline["next_steps"] = [
            {"code": code, "text": _NEXT_STEPS[code]} for code in notes if code in _NEXT_STEPS
        ]
        timeline["realized_cents"] = None
        return timeline

    return run
