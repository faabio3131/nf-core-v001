"""Serviço canônico de Créditos Presumidos IBS/CBS (A9) sobre `EconomyStore`.

Utiliza exclusivamente a autoridade canônica de persistência da Central de Economia
Fiscal (`fm_economy_snapshots` em PostgreSQL com RLS por
`host_namespace, tenant_id, unit_id, environment`, imutabilidade append-only e
digest SHA-256). Não cria banco SQLite paralelo nem segunda autoridade de saldo.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Protocol

from kordena_fiscal.cognitive.contracts import stable_hash
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.tax.rtc_official_tables import (
    check_presumed_credit_metadata,
    load_official_rtc_table,
)
from kordena_fiscal.tax.rtc_presumed_credits import (
    PresumedCreditAppropriationInput,
    PresumedCreditReversalInput,
)

RECORD_PREFIX = "rtc-presumed-credit-"
# Modelo do documento na chave de acesso (posicoes 21-22) -> coluna da tabela cCredPres.
_DOCUMENT_BY_MODEL = {"55": "NFe", "65": "NFCe", "57": "CTe"}
SNAPSHOT_KIND = "rtc_presumed_credit_ledger"


class PresumedCreditStore(Protocol):
    @property
    def scope_identity(self) -> tuple[str, ...]: ...

    def lock_presumed_credit_record(self, record_id: str) -> None: ...

    def append_snapshot(
        self,
        *,
        record_id: str,
        version: int,
        competence: date,
        issuer: Cnpj,
        content: dict[str, Any],
    ) -> str: ...

    def record(
        self,
        table: str,
        record_id: str,
        version: int | None = None,
    ) -> dict[str, Any] | None: ...


def presumed_credit_record_id(
    issuer: Cnpj,
    *,
    document_access_key: str,
    item_number: int,
    tax_code: str,
    c_cred_pres: str,
) -> str:
    """Identidade canônica única por (emitente, chave NF-e, item, tributo, cCredPres)."""
    return RECORD_PREFIX + stable_hash(
        {
            "c_cred_pres": c_cred_pres,
            "document_access_key": document_access_key,
            "issuer": issuer.value,
            "item_number": item_number,
            "tax_code": tax_code,
        }
    )[:40]


def record_presumed_credit_appropriation(
    store: PresumedCreditStore,
    issuer: Cnpj,
    competence: date,
    entry: PresumedCreditAppropriationInput,
) -> dict[str, Any]:
    """Registra apropriação imutável v1 de crédito presumido no `EconomyStore`."""
    if not isinstance(issuer, Cnpj):
        raise FiscalValidationError("credito presumido: emitente invalido")
    if type(competence) is not date or competence.day != 1:
        raise FiscalValidationError("credito presumido: competencia deve ser o primeiro dia do mes")
    credit_cents = entry.calculate_credit_cents()
    # A apropriacao so e registrada se a tabela oficial cCredPres, na versao exata
    # informada, admite o codigo para o tributo, o documento, o canal e a competencia
    # (LC 214/2025, arts. 168 a 171, com efeitos a partir de 01/01/2027 pelo art. 544, III).
    # Nao prova pagamento, base, aliquota nem direito ao credito: isso segue com a revisao.
    table_version = entry.table_version.strip()
    document = _DOCUMENT_BY_MODEL.get(entry.document_access_key[20:22])
    if document is None:
        raise FiscalValidationError("credito presumido: modelo de documento nao reconhecido")
    official = check_presumed_credit_metadata(
        code=entry.c_cred_pres, version=table_version, tax=entry.tax_code,
        document=document, appropriation=entry.appropriation_channel,
        operation_date=competence,
    )
    table = load_official_rtc_table("cCredPres", table_version)
    scope = list(store.scope_identity)
    record_id = presumed_credit_record_id(
        issuer,
        document_access_key=entry.document_access_key,
        item_number=entry.item_number,
        tax_code=entry.tax_code,
        c_cred_pres=entry.c_cred_pres,
    )
    store.lock_presumed_credit_record(record_id)
    existing = store.record("fm_economy_snapshots", record_id)
    if existing is not None:
        raise FiscalValidationError(
            "credito presumido ja apropriado para esta chave NF-e, item, tributo e cCredPres"
        )
    content: dict[str, Any] = {
        "kind": SNAPSHOT_KIND,
        "scope": scope,
        "issuer_cnpj": issuer.value,
        "competence": competence.isoformat(),
        "document_access_key": entry.document_access_key,
        "item_number": entry.item_number,
        "tax_code": entry.tax_code,
        "c_cred_pres": entry.c_cred_pres,
        "table_version": table_version,
        "official_table": {
            "artifact_id": "tabela_ccredpres_nfe",
            "version": table.version,
            "sha256": table.sha256,
        },
        "appropriation_channel": entry.appropriation_channel,
        "payment_declaration_required": (
            None if official["indDecPag"] is None else official["indDecPag"] == 1
        ),
        "normative_reference": entry.normative_reference.strip(),
        "base_amount": f"{entry.base_amount:.2f}",
        "credit_rate_pct": f"{entry.credit_rate_pct:.4f}",
        "appropriated_cents": credit_cents,
        "reversed_cents": 0,
        "balance_cents": credit_cents,
        "status": "appropriated",
        "reviewed_by": entry.reviewed_by.strip(),
        "approval_reference": entry.approval_reference.strip(),
        "transmission_authorized": False,
        "reversals": [],
    }
    digest = store.append_snapshot(
        record_id=record_id,
        version=1,
        competence=competence,
        issuer=issuer,
        content=content,
    )
    return {
        "record_id": record_id,
        "version": 1,
        "digest": digest,
        "appropriated_cents": credit_cents,
        "balance_cents": credit_cents,
        "status": "appropriated",
    }


def record_presumed_credit_reversal(
    store: PresumedCreditStore,
    issuer: Cnpj,
    competence: date,
    record_id: str,
    reversal: PresumedCreditReversalInput,
) -> dict[str, Any]:
    """Registra estorno cumulativo como nova versão imutável no `EconomyStore`."""
    if not isinstance(issuer, Cnpj) or not isinstance(record_id, str) or not record_id.strip():
        raise FiscalValidationError("estorno de credito presumido: emitente ou registro invalido")
    if type(competence) is not date or competence.day != 1:
        raise FiscalValidationError("estorno de credito presumido: competencia invalida")
    reversal.validate()
    store.lock_presumed_credit_record(record_id)
    latest = store.record("fm_economy_snapshots", record_id)
    if latest is None or latest.get("issuer_cnpj") != issuer.value:
        raise FiscalValidationError(
            "credito presumido nao encontrado para este emitente no escopo ativo"
        )
    content = dict(latest["content"])
    if content.get("kind") != SNAPSHOT_KIND:
        raise FiscalValidationError("registro informado nao e um ledger de credito presumido")
    reversals = list(content.get("reversals", []))
    ref = reversal.reversal_reference.strip()
    if any(item.get("reversal_reference") == ref for item in reversals):
        raise FiscalValidationError(f"estorno duplicado para referencia {ref}")
    appropriated_cents = int(content["appropriated_cents"])
    already_reversed = sum(int(item["amount_cents"]) for item in reversals)
    new_reversed = already_reversed + reversal.amount_cents
    if new_reversed > appropriated_cents:
        raise FiscalValidationError(
            "estorno cumulativo excede o saldo disponivel do credito presumido"
        )
    new_balance = appropriated_cents - new_reversed
    new_status = "fully_reversed" if new_balance == 0 else "partially_reversed"
    reversals.append(
        {
            "reversal_reference": ref,
            "amount_cents": reversal.amount_cents,
            "reason": reversal.reason.strip(),
            "reviewed_by": reversal.reviewed_by.strip(),
            "competence": competence.isoformat(),
        }
    )
    updated_content = {
        **content,
        "reversed_cents": new_reversed,
        "balance_cents": new_balance,
        "status": new_status,
        "reversals": reversals,
    }
    next_version = int(latest["version"]) + 1
    digest = store.append_snapshot(
        record_id=record_id,
        version=next_version,
        competence=competence,
        issuer=issuer,
        content=updated_content,
    )
    return {
        "record_id": record_id,
        "version": next_version,
        "digest": digest,
        "appropriated_cents": appropriated_cents,
        "reversed_cents": new_reversed,
        "balance_cents": new_balance,
        "status": new_status,
    }


def get_presumed_credit_balance(
    store: PresumedCreditStore,
    issuer: Cnpj,
    record_id: str,
) -> dict[str, Any]:
    """Lê o estado mais recente do crédito presumido no escopo ativo (RLS)."""
    if not isinstance(issuer, Cnpj) or not isinstance(record_id, str) or not record_id.strip():
        raise FiscalValidationError("consulta de credito presumido: parametros invalidos")
    latest = store.record("fm_economy_snapshots", record_id)
    if latest is None or latest.get("issuer_cnpj") != issuer.value:
        raise FiscalValidationError("credito presumido nao encontrado no escopo ativo")
    content = dict(latest["content"])
    if content.get("kind") != SNAPSHOT_KIND:
        raise FiscalValidationError("registro informado nao e um ledger de credito presumido")
    return {
        "record_id": record_id,
        "version": int(latest["version"]),
        "digest": latest["digest"],
        "appropriated_cents": int(content["appropriated_cents"]),
        "reversed_cents": int(content["reversed_cents"]),
        "balance_cents": int(content["balance_cents"]),
        "status": str(content["status"]),
        "reversals_count": len(content.get("reversals", [])),
    }
