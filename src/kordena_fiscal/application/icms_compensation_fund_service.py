"""R1-RTC bloco B: registra a triagem do Fundo de Compensação do ICMS na
Central de Economia Fiscal (snapshot imutável, versionado, do T01).

Só registra. Não transmite, não habilita, não estima valor. Cada versão guarda
os fatos revisados e o resultado consultivo; repetir os mesmos fatos não cria
versão nova. Depois da triagem, os marcos feitos por pessoas fora do sistema
(requerimento, decisão, direito reconhecido, valor recebido, conciliação) são
registrados em ordem, cada um com sua evidência, sem misturar estimativa com
valor recebido.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Protocol

from kordena_fiscal.cognitive.contracts import stable_hash
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.tax.icms_compensation_fund import (
    FUND_VERSION,
    assess_icms_compensation_fund,
    decode_fund_facts,
)

RECORD_PREFIX = "icms-fund-"
STAGES = (
    "habilitation_requested", "habilitation_decided", "right_recognized",
    "amount_received", "reconciled",
)
DECISIONS = {"granted", "denied"}


class FundStore(Protocol):
    def append_snapshot(
        self, *, record_id: str, version: int, competence: date,
        issuer: Cnpj, content: dict[str, Any],
    ) -> str: ...

    def record(
        self, table: str, record_id: str, version: int | None = None,
    ) -> dict[str, Any] | None: ...


def fund_record_id(issuer: Cnpj, benefit_reference: str) -> str:
    return RECORD_PREFIX + stable_hash({
        "issuer": issuer.value, "benefit": " ".join(benefit_reference.casefold().split()),
    })[:40]


def record_fund_triage(
    store: FundStore, issuer: Cnpj, competence: date, payload: object, today: date,
) -> dict[str, Any]:
    if not isinstance(issuer, Cnpj):
        raise FiscalValidationError("fundo ICMS: emitente inválido")
    if type(competence) is not date or competence.day != 1:
        raise FiscalValidationError("fundo ICMS: competência deve ser o primeiro dia do mês")
    facts = decode_fund_facts(payload)
    result = assess_icms_compensation_fund(facts, today)
    assert isinstance(payload, dict)
    content = {
        "kind": "icms_compensation_fund_triage",
        "engine_version": FUND_VERSION,
        "competence": competence.isoformat(),
        "assessed_on": today.isoformat(),
        "facts": payload,
        "result": result,
    }
    content["milestones"] = []
    record_id = fund_record_id(issuer, facts.benefit_reference)
    latest = store.record("fm_economy_snapshots", record_id)
    if latest is not None and latest["content"].get("milestones"):
        raise FiscalValidationError(
            "fundo ICMS: triagem bloqueada porque já há requerimento registrado"
        )
    if latest is not None and latest.get("content") == content:
        return {"record_id": record_id, "version": latest["version"],
                "digest": latest["digest"], "created": False, "result": result}
    version = 1 if latest is None else int(latest["version"]) + 1
    digest = store.append_snapshot(
        record_id=record_id, version=version, competence=competence,
        issuer=issuer, content=content,
    )
    return {"record_id": record_id, "version": version, "digest": digest,
            "created": True, "result": result}


def record_fund_milestone(
    store: FundStore, issuer: Cnpj, record_id: str, *, stage: str, on: date,
    evidence_reference: str, decision: str | None = None, amount_cents: int | None = None,
) -> dict[str, Any]:
    """Register one human act on the fund, in order, with its own evidence."""
    if not isinstance(issuer, Cnpj) or not isinstance(record_id, str):
        raise FiscalValidationError("fundo ICMS: emitente ou registro inválido")
    latest = store.record("fm_economy_snapshots", record_id)
    if latest is None or latest.get("issuer_cnpj") != issuer.value:
        raise FiscalValidationError("fundo ICMS: triagem não encontrada para este emitente")
    content = dict(latest["content"])
    if content.get("kind") != "icms_compensation_fund_triage":
        raise FiscalValidationError("fundo ICMS: registro não é uma triagem do fundo")
    milestones = list(content.get("milestones", []))
    if len(milestones) == len(STAGES) or stage != STAGES[len(milestones)]:
        raise FiscalValidationError("fundo ICMS: marco fora de ordem")
    if any(row.get("decision") == "denied" for row in milestones):
        raise FiscalValidationError("fundo ICMS: habilitação negada encerra o fluxo")
    if content["result"]["status"] == "not_applicable":
        raise FiscalValidationError("fundo ICMS: triagem fora do fundo não aceita marcos")
    if type(on) is not date or (milestones and on < date.fromisoformat(milestones[-1]["on"])):
        raise FiscalValidationError("fundo ICMS: data do marco inválida")
    if (
        not isinstance(evidence_reference, str) or not evidence_reference.strip()
        or len(evidence_reference) > 200
    ):
        raise FiscalValidationError("fundo ICMS: evidência do marco obrigatória")
    if (stage == "habilitation_decided") != (decision is not None) or (
        decision is not None and decision not in DECISIONS
    ):
        raise FiscalValidationError("fundo ICMS: decisão só no marco de decisão")
    if (stage == "amount_received") != (amount_cents is not None) or (
        amount_cents is not None and (type(amount_cents) is not int or amount_cents <= 0)
    ):
        raise FiscalValidationError("fundo ICMS: valor só no marco de recebimento")
    milestone: dict[str, Any] = {
        "stage": stage, "on": on.isoformat(), "evidence_reference": evidence_reference,
    }
    if decision is not None:
        milestone["decision"] = decision
    if amount_cents is not None:
        milestone["amount_cents"] = amount_cents
    content["milestones"] = [*milestones, milestone]
    version = int(latest["version"]) + 1
    digest = store.append_snapshot(
        record_id=record_id, version=version,
        competence=date.fromisoformat(content["competence"]), issuer=issuer, content=content,
    )
    return {
        "record_id": record_id, "version": version, "digest": digest, "stage": stage,
        "amount_cents": amount_cents,
        "stages": ["triage", *(row["stage"] for row in content["milestones"])],
    }
