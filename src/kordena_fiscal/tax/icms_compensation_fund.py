"""R1-RTC bloco B: triagem consultiva do Fundo de Compensação do ICMS.

Base primária: EC 132/2023, art. 12 (fundo que compensa, de 1º/1/2029 a
31/12/2032, titulares de benefícios onerosos de ICMS concedidos até
31/5/2023). A janela de habilitação 2026-2028 (LC 214/2025, art. 388, parágrafo
único) e a não cobertura de ZFM/ALC vêm do material oficial da Receita Federal
sobre a Portaria RFB 635/2025; o texto primário da LC 214 e da Portaria não foi
lido. Regularidade RFB/Cadin/FGTS e repercussão econômica vêm só de fonte
secundária: entram no dossiê como itens consultivos e nunca excluem.

A triagem não transmite nada, não estima valor e sempre exige revisão humana.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_transition import EC132_SOURCE

FUND_VERSION = "nfcore.icms-compensation-fund/2026-12-17-v1"
GRANT_CUTOFF = date(2023, 5, 31)
HABILITATION_START = date(2026, 1, 1)
HABILITATION_END = date(2028, 12, 31)
COMPENSATION_START = date(2029, 1, 1)
COMPENSATION_END = date(2032, 12, 31)
RFB_FCBF_MATERIAL = (
    "https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/"
    "programas-e-atividades/reforma-tributaria-do-consumo/curso/material-de-apoio/"
    "curso-rtc-cfc-rfb-3o-modulo-fcbf-gustavo-busato.pdf"
)
PORTARIA_635_SECONDARY = (
    "https://www.machadomeyer.com.br/pt/inteligencia-juridica/publicacoes-ij/"
    "tributario-ij/rfb-publica-portaria-sobre-a-habilitacao-dos-titulares-de-beneficios-de-icms"
)
SOURCES = (
    {"id": "ec132_art12", "kind": "primary", "act": "EC 132/2023, art. 12",
     "url": EC132_SOURCE, "consulted_on": "2026-12-17"},
    {"id": "lc160_2017_art3", "kind": "primary_reference_not_read",
     "act": "LC 160/2017, art. 3º, II e § 2º-A", "url": None, "consulted_on": None},
    {"id": "rfb_fcbf_material", "kind": "official_material",
     "act": "RFB, curso RTC módulo 3 (FCBF): LC 214/2025, art. 388, p.u.; Portaria RFB 635/2025",
     "url": RFB_FCBF_MATERIAL, "consulted_on": "2026-12-17"},
    {"id": "portaria_rfb_635_2025", "kind": "secondary", "act": "Portaria RFB 635/2025",
     "url": PORTARIA_635_SECONDARY, "consulted_on": "2026-12-17"},
)

_REQUIRED = {
    "tax", "uf", "benefit_reference", "granted_on", "fixed_term", "conditioned",
    "lc160_registration_deposit", "lc160_art3_s2a", "conditions_met_timely",
    "zfm_alc", "regularity", "economic_repercussion_evidence", "review_reference",
}
_OPTIONAL = {"migrated_from_granted_on", "habilitation_protocol"}
_REGULARITY = ("rfb", "cadin", "fgts")


@dataclass(frozen=True, slots=True)
class FundFacts:
    tax: str
    uf: str
    benefit_reference: str
    granted_on: date
    migrated_from_granted_on: date | None
    fixed_term: bool | None
    conditioned: bool | None
    lc160_registration_deposit: bool | None
    lc160_art3_s2a: bool | None
    conditions_met_timely: bool | None
    zfm_alc: bool | None
    regularity: dict[str, bool | None]
    economic_repercussion_evidence: bool | None
    habilitation_protocol: str | None
    review_reference: str


def _text(value: object, field: str, *, limit: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise FiscalValidationError(f"fundo ICMS: campo {field} inválido")
    return value


def _flag(value: object, field: str) -> bool | None:
    if value is not None and type(value) is not bool:
        raise FiscalValidationError(f"fundo ICMS: {field} deve ser verdadeiro, falso ou nulo")
    return value


def _day(value: object, field: str) -> date:
    try:
        return date.fromisoformat(_text(value, field, limit=10))
    except ValueError as exc:
        raise FiscalValidationError(f"fundo ICMS: data {field} inválida") from exc


def decode_fund_facts(payload: object) -> FundFacts:
    """Decode reviewed, synthetic-or-real facts; unknown keys are refused."""
    if not isinstance(payload, dict):
        raise FiscalValidationError("fundo ICMS: fatos devem ser um objeto")
    keys = set(payload)
    if not _REQUIRED <= keys or keys - _REQUIRED - _OPTIONAL:
        raise FiscalValidationError("fundo ICMS: campos ausentes ou desconhecidos")
    regularity = payload["regularity"]
    if not isinstance(regularity, dict) or set(regularity) != set(_REGULARITY):
        raise FiscalValidationError("fundo ICMS: regularidade exige rfb, cadin e fgts")
    migrated = payload.get("migrated_from_granted_on")
    protocol = payload.get("habilitation_protocol")
    return FundFacts(
        tax=_text(payload["tax"], "tax", limit=20).strip().upper(),
        uf=_text(payload["uf"], "uf", limit=2).upper(),
        benefit_reference=_text(payload["benefit_reference"], "benefit_reference"),
        granted_on=_day(payload["granted_on"], "granted_on"),
        migrated_from_granted_on=(
            None if migrated is None else _day(migrated, "migrated_from_granted_on")
        ),
        fixed_term=_flag(payload["fixed_term"], "fixed_term"),
        conditioned=_flag(payload["conditioned"], "conditioned"),
        lc160_registration_deposit=_flag(
            payload["lc160_registration_deposit"], "lc160_registration_deposit"),
        lc160_art3_s2a=_flag(payload["lc160_art3_s2a"], "lc160_art3_s2a"),
        conditions_met_timely=_flag(payload["conditions_met_timely"], "conditions_met_timely"),
        zfm_alc=_flag(payload["zfm_alc"], "zfm_alc"),
        regularity={key: _flag(regularity[key], f"regularity.{key}") for key in _REGULARITY},
        economic_repercussion_evidence=_flag(
            payload["economic_repercussion_evidence"], "economic_repercussion_evidence"),
        habilitation_protocol=(
            None if protocol is None else _text(protocol, "habilitation_protocol", limit=100)
        ),
        review_reference=_text(payload["review_reference"], "review_reference"),
    )


def _phase(today: date) -> str:
    if today < HABILITATION_START:
        return "before_habilitation_window"
    if today <= HABILITATION_END:
        return "habilitation_window"
    if today <= COMPENSATION_END:
        return "compensation_period"
    return "closed"


def _alert(today: date) -> dict[str, Any] | None:
    if not HABILITATION_START <= today <= HABILITATION_END:
        return None
    days = (HABILITATION_END - today).days
    level = (
        "critical" if days <= 30 else "urgent" if days <= 90
        else "attention" if days <= 180 else "info"
    )
    return {
        "deadline": HABILITATION_END.isoformat(), "days_left": days, "level": level,
        "source_kind": "official_material",
        "note": (
            "prazo da LC 214/2025, art. 388, p.u., conforme material oficial da RFB; "
            "habilitação tácita só a partir de 2/1/2029 se a RFB não se manifestar"
        ),
    }


def _item(
    item_id: str, value: bool | None, basis: str, *, bad: str = "absent",
    blocking: bool = True,
) -> dict[str, Any]:
    state = "missing" if value is None else "present" if value else bad
    return {"id": item_id, "state": state, "basis": basis, "blocking": blocking}


def _dossier(facts: FundFacts) -> list[dict[str, Any]]:
    secondary = "Portaria RFB 635/2025 (fonte secundária; consultivo)"
    return [
        {"id": "benefit_reference", "state": "present",
         "basis": "EC 132/2023, art. 12, § 4º, I", "blocking": True},
        _item("fixed_term", facts.fixed_term, "EC 132/2023, art. 12, § 3º; CTN art. 178"),
        _item("conditioned", facts.conditioned, "EC 132/2023, art. 12, § 3º; CTN art. 178"),
        _item("lc160_registration_deposit", facts.lc160_registration_deposit,
              "EC 132/2023, art. 12, § 4º, I; LC 160/2017, art. 3º, II"),
        _item("conditions_met_timely", facts.conditions_met_timely, "EC 132/2023, art. 12, § 5º"),
        *(_item(f"regularity_{key}", facts.regularity[key], secondary, bad="irregular",
                blocking=False) for key in _REGULARITY),
        _item("economic_repercussion", facts.economic_repercussion_evidence,
              "RFB, material oficial FCBF (definição; consultivo)", blocking=False),
    ]


def assess_icms_compensation_fund(facts: FundFacts, today: date) -> dict[str, Any]:
    """Advisory triage. Never transmits, never estimates value, always human review."""
    if not isinstance(facts, FundFacts) or type(today) is not date:
        raise FiscalValidationError("fundo ICMS: fatos revisados e data obrigatórios")
    phase = _phase(today)
    reasons: list[str] = []
    excluded: list[str] = []
    if facts.tax != "ICMS":
        excluded.append("fund_covers_icms_only_ec132_art12")
    if phase == "closed":
        excluded.append("fund_compensation_period_ended_ec132_art12")
    origin = facts.granted_on
    if facts.migrated_from_granted_on is not None:
        origin = facts.migrated_from_granted_on
        reasons.append("migrated_program_ec132_art12_s10_review")
    if origin > GRANT_CUTOFF:
        excluded.append("benefit_granted_after_2023_05_31_ec132_art12_s4_i")
    if facts.fixed_term is False or facts.conditioned is False:
        excluded.append("benefit_not_onerous_ctn_178_ec132_art12_s3")
    if facts.lc160_art3_s2a is True:
        excluded.append("lc160_art3_s2a_excluded_ec132_art12_s4_ii")
    if facts.conditions_met_timely is False:
        excluded.append("conditions_not_met_timely_ec132_art12_s5")
    dossier = _dossier(facts)
    if facts.lc160_art3_s2a is None:
        reasons.append("lc160_art3_s2a_status_required")
    if facts.zfm_alc is not False:
        reasons.append("zfm_alc_not_covered_rfb_material_review")
    if any(item["state"] != "present" and item["blocking"] for item in dossier):
        reasons.append("dossier_incomplete")
    advisory = [
        code for code in ("advisory_dossier_items_pending",)
        if any(item["state"] != "present" and not item["blocking"] for item in dossier)
    ]
    if phase == "compensation_period" and facts.habilitation_protocol is None:
        reasons.append("habilitation_record_required_after_window")
    if excluded:
        status = "not_applicable"
    elif any(code != "migrated_program_ec132_art12_s10_review" for code in reasons):
        status = "insufficient_basis"
    else:
        status = "potential"
    return {
        "engine_version": FUND_VERSION,
        "status": status,
        "reason_codes": excluded + reasons + advisory,
        "phase": phase,
        "habilitation_window": {
            "start": HABILITATION_START.isoformat(), "end": HABILITATION_END.isoformat(),
            "source_kind": "official_material",
        },
        "compensation_period": {
            "start": COMPENSATION_START.isoformat(), "end": COMPENSATION_END.isoformat(),
            "source_kind": "primary",
        },
        "deadline_alert": _alert(today),
        "dossier": dossier,
        "benefit_reference": facts.benefit_reference,
        "uf": facts.uf,
        "review_reference": facts.review_reference,
        "sources": [dict(row) for row in SOURCES],
        "estimated_cents": None,
        "transmission_authorized": False,
        "human_review_required": True,
    }
