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


class FundListingStore(FundStore, Protocol):
    def fund_triage_ids(self, issuer: Cnpj, *, limit: int) -> list[str]: ...


HISTORY_LIMIT = 50
STAGE_LABELS = {
    "triage": "Triagem registrada",
    "habilitation_requested": "Habilitação requerida",
    "habilitation_decided": "Habilitação decidida",
    "right_recognized": "Direito reconhecido",
    "amount_received": "Valor recebido",
    "reconciled": "Conciliado",
}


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


def _next_stage(content: dict[str, Any]) -> str | None:
    milestones = content.get("milestones", [])
    if content["result"]["status"] == "not_applicable":
        return None
    if any(row.get("decision") == "denied" for row in milestones):
        return None
    return STAGES[len(milestones)] if len(milestones) < len(STAGES) else None


def _summary(row: dict[str, Any]) -> dict[str, Any]:
    content = row["content"]
    milestones = content.get("milestones", [])
    return {
        "record_id": row["record_id"], "version": row["version"], "digest": row["digest"],
        "competence": content["competence"],
        "benefit_reference": content["result"]["benefit_reference"],
        "uf": content["result"]["uf"],
        "status": content["result"]["status"],
        "stage": milestones[-1]["stage"] if milestones else "triage",
        "next_stage": _next_stage(content),
    }


def _fund_row(store: FundStore, issuer: Cnpj, record_id: str,
              version: int | None = None) -> dict[str, Any]:
    if not isinstance(record_id, str) or not record_id.startswith(RECORD_PREFIX):
        raise FiscalValidationError("fundo ICMS: registro inválido")
    row = store.record("fm_economy_snapshots", record_id, version)
    if (row is None or row.get("issuer_cnpj") != issuer.value
            or row["content"].get("kind") != "icms_compensation_fund_triage"):
        raise FiscalValidationError("fundo ICMS: triagem não encontrada para este emitente")
    return row


def list_fund_records(
    store: FundListingStore, issuer: Cnpj, *, limit: int = 50,
) -> dict[str, Any]:
    """Fund records of the issuer with their current stage; read only."""
    if not isinstance(issuer, Cnpj) or type(limit) is not int or not 1 <= limit <= 99:
        raise FiscalValidationError("fundo ICMS: listagem inválida")
    ids = store.fund_triage_ids(issuer, limit=limit + 1)
    rows = [_summary(_fund_row(store, issuer, rid)) for rid in ids[:limit]]
    return {"records": rows, "truncated": len(ids) > limit,
            "transmission_authorized": False, "estimated_cents": None}


def view_fund_record(store: FundStore, issuer: Cnpj, record_id: str) -> dict[str, Any]:
    """One fund record: current triage, milestones and every stored version."""
    latest = _fund_row(store, issuer, record_id)
    history = []
    first = max(1, int(latest["version"]) - HISTORY_LIMIT + 1)
    for version in range(int(latest["version"]), first - 1, -1):
        row = latest if version == latest["version"] else _fund_row(
            store, issuer, record_id, version)
        content = row["content"]
        milestones = content.get("milestones", [])
        history.append({
            "version": row["version"], "digest": row["digest"],
            "stage": milestones[-1]["stage"] if milestones else "triage",
            "assessed_on": content["assessed_on"],
            "status": content["result"]["status"],
        })
    content = latest["content"]
    return {
        **_summary(latest),
        "result": content["result"],
        "facts": content["facts"],
        "assessed_on": content["assessed_on"],
        "engine_version": content["engine_version"],
        "milestones": content.get("milestones", []),
        "history": history,
        "history_truncated": first > 1,
        "stage_labels": STAGE_LABELS,
        "transmission_authorized": False,
    }
