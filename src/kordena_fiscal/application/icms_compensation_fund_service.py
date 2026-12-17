"""R1-RTC bloco B: registra a triagem do Fundo de Compensação do ICMS na
Central de Economia Fiscal (snapshot imutável, versionado, do T01).

Só registra. Não transmite, não habilita, não estima valor. Cada versão guarda
os fatos revisados e o resultado consultivo; repetir os mesmos fatos não cria
versão nova.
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
    record_id = fund_record_id(issuer, facts.benefit_reference)
    latest = store.record("fm_economy_snapshots", record_id)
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
