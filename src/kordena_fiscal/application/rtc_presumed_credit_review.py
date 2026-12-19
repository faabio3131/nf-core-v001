"""Read-only A9 preflight over the canonical fiscal lifecycle and archive."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TypedDict

from kordena_fiscal.application.rtc_archived_review import (
    load_archived_review_item,
    nfe_child,
    nfe_text,
)
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalValidationError
from kordena_fiscal.persistence.ports import FiscalUnitOfWork
from kordena_fiscal.tax.rtc_official_tables import (
    check_presumed_credit_metadata,
    load_official_rtc_table,
)

_VERSION = "1.70"


@dataclass(frozen=True, slots=True)
class PresumedCreditReviewSelection:
    document_id: str
    item_number: int
    code: str
    tax: str
    appropriation: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.document_id, str)
            or not 1 <= len(self.document_id) <= 128
            or self.document_id != self.document_id.strip()
            or any(ord(char) < 32 or ord(char) == 127 for char in self.document_id)
            or type(self.item_number) is not int
            or not 1 <= self.item_number <= 990
            or not isinstance(self.code, str)
            or len(self.code) != 2 or not self.code.isascii() or not self.code.isdecimal()
            or self.tax not in ("IBS", "CBS")
            or self.appropriation not in ("evento", "documento")
        ):
            raise FiscalValidationError("seleção inválida para revisão de crédito presumido")


class PresumedCreditReview(TypedDict):
    schema_version: str
    document_id: str
    document_sha256: str
    operation_date: str
    item_number: int
    code: str
    tax: str
    appropriation: str
    table_version: str
    table_sha256: str
    payment_declaration_required: bool | None
    missing_evidence: list[str]
    review_required: bool
    appropriation_authorized: bool
    transmission_authorized: bool


def review_presumed_credit_operation(
    uow: FiscalUnitOfWork,
    scope: ExecutionScope,
    issuer: Cnpj,
    competence: date,
    choice: PresumedCreditReviewSelection,
) -> PresumedCreditReview:
    """Prove catalog compatibility for an archived item; never recognize or post credit."""
    item = load_archived_review_item(
        uow, scope, competence, choice.document_id, choice.item_number,
    )
    if item.direction == "0":
        purchasing_party = item.issuer
    elif item.direction == "1":
        purchasing_party = Cnpj(nfe_text(nfe_child(item.invoice_info, "dest"), "CNPJ"))
    else:
        raise FiscalValidationError("direção da operação não suportada")
    if purchasing_party != issuer:
        raise FiscalValidationError("NF-e não comprova aquisição pela empresa no escopo")
    row = check_presumed_credit_metadata(
        code=choice.code, version=_VERSION, tax=choice.tax, document="NFe",
        appropriation=choice.appropriation, operation_date=item.on,
    )
    payment = row["indDecPag"]
    missing = ["proof_of_legal_eligibility", "approved_tax_base_and_rate"]
    if payment != 0:
        missing.append("payment_evidence_or_applicability_review")
    return {
        "schema_version": "nfcore.rtc.presumed-credit-review/v1",
        "document_id": choice.document_id, "document_sha256": item.document_sha256,
        "operation_date": item.on.isoformat(),
        "item_number": choice.item_number, "code": choice.code, "tax": choice.tax,
        "appropriation": choice.appropriation, "table_version": _VERSION,
        "table_sha256": load_official_rtc_table("cCredPres", _VERSION).sha256,
        "payment_declaration_required": None if payment is None else payment == 1,
        "missing_evidence": missing, "review_required": True,
        "appropriation_authorized": False, "transmission_authorized": False,
    }
