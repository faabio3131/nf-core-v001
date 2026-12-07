"""Strict Bridge service facts parser; no routing, approval or fiscal mutation."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from kordena_fiscal.contract_packs.base import _token
from kordena_fiscal.domain import (
    Cnpj,
    Cpf,
    ExecutionScope,
    FiscalAddress,
    FiscalValidationError,
    Money,
    SourceReference,
)
from kordena_fiscal.issuance import NfseServiceTaker
from kordena_fiscal.operations import (
    FiscalOperationKind,
    FiscalOperationSnapshot,
    FiscalOperationTotals,
)

from .governed_sale_review import reference
from .governed_service_nfse import GovernedReference, GovernedServiceIntent
from .sales_governance import _bounded_text, _validate_jurisdiction

CONTRACT = "nfcore.service-preparation/v1"
_SERVICE_KINDS = frozenset({
    FiscalOperationKind.MEMBERSHIP,
    FiscalOperationKind.SUBSCRIPTION,
    FiscalOperationKind.SERVICE,
    FiscalOperationKind.RECURRING_CHARGE,
    FiscalOperationKind.SAAS_BILLING,
})
# The eventual composition must supply a verified catalog, not a permissive
# prefix-only or provider-derived heuristic. Never fall back to an HTTP lookup.
MunicipalityValidator = Callable[[str, str, str], None]


@dataclass(frozen=True, slots=True)
class ParsedServicePreparation:
    operation: FiscalOperationSnapshot
    intent: GovernedServiceIntent


def _object(
    value: Any, required: set[str], optional: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if (
        not isinstance(value, dict) or not required <= set(value)
        or set(value) - required - optional
    ):
        raise FiscalValidationError("Invalid service preparation fields")
    return value


def _money(value: Any) -> Money:
    if not isinstance(value, str) or re.fullmatch(
        r"(?:0|[1-9][0-9]{0,8})\.[0-9]{2}", value,
    ) is None:
        raise FiscalValidationError("Service amount requires canonical BRL cents")
    return Money(Decimal(value))


def _date(value: Any) -> date:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise FiscalValidationError("Service competence requires ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise FiscalValidationError("Invalid service competence date") from None


def _instant(value: Any) -> datetime:
    if not isinstance(value, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})", value,
    ) is None:
        raise FiscalValidationError("Service occurrence requires explicit offset")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise FiscalValidationError("Invalid service occurrence") from None


def _recipient(
    value: Any, validate_municipality: MunicipalityValidator,
) -> tuple[NfseServiceTaker, str | None]:
    recipient = _object(value, {"tax_id", "name", "address"}, frozenset({"email"}))
    tax_id = recipient["tax_id"]
    if isinstance(tax_id, str) and re.fullmatch(r"[0-9]{11}", tax_id):
        tax_identity: Cpf | Cnpj = Cpf(tax_id)
    elif isinstance(tax_id, str) and re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", tax_id):
        tax_identity = Cnpj(tax_id)
    else:
        raise FiscalValidationError("Canonical CPF or CNPJ required")
    address = _object(recipient["address"], {
        "street", "number", "district", "municipality_name", "municipality_ibge_code",
        "state_code", "postal_code", "country_code",
    }, frozenset({"complement"}))
    postal = address["postal_code"]
    if address["country_code"] != "BR" or not isinstance(postal, str) or re.fullmatch(
        r"[0-9]{8}", postal,
    ) is None:
        raise FiscalValidationError("Domestic recipient address required")
    jurisdiction = _validate_jurisdiction(address["state_code"], address["municipality_ibge_code"])
    municipality = _bounded_text(address["municipality_name"], 60)
    validate_municipality(address["state_code"], address["municipality_ibge_code"], municipality)
    complement = (
        _bounded_text(address["complement"], 60) if "complement" in address else None
    )
    email = _bounded_text(recipient["email"], 254) if "email" in recipient else None
    return NfseServiceTaker(
        tax_id=tax_identity,
        legal_name=_bounded_text(recipient["name"], 300),
        address=FiscalAddress(
            street=_bounded_text(address["street"], 120),
            number=_bounded_text(address["number"], 60),
            district=_bounded_text(address["district"], 60),
            municipality_name=municipality,
            jurisdiction=jurisdiction,
            postal_code=postal,
            complement=complement,
        ),
    ), email


def parse_service_preparation(
    payload: Mapping[str, Any], *, scope: ExecutionScope,
    validate_municipality: MunicipalityValidator,
) -> ParsedServicePreparation:
    """Translate exact commercial facts into the already certified internal types."""
    request = _object(payload, {
        "contract_version", "use_case_id", "operation", "document", "review_ref",
    })
    if request["contract_version"] != CONTRACT or not isinstance(scope, ExecutionScope):
        raise FiscalValidationError("Invalid service preparation contract")
    use_case = _bounded_text(request["use_case_id"], 128)
    if use_case != _token(use_case, "use_case_id"):
        raise FiscalValidationError("Canonical service use case required")
    raw = _object(request["operation"], {
        "operation_reference", "operation_kind", "occurred_at", "totals",
        "payments", "settled_at", "change_amount",
    })
    source = _object(raw["operation_reference"], {"source_type", "source_id"})
    source_type = _bounded_text(source["source_type"], 64)
    if source_type != _token(source_type, "source_type"):
        raise FiscalValidationError("Canonical service source type required")
    if not isinstance(raw["operation_kind"], str):
        raise FiscalValidationError("Invalid service operation kind")
    try:
        kind = FiscalOperationKind(raw["operation_kind"])
    except ValueError:
        raise FiscalValidationError("Invalid service operation kind") from None
    if kind not in _SERVICE_KINDS or raw["payments"] != [] or raw["settled_at"] is not None:
        raise FiscalValidationError("Only unsettled service facts are supported")
    totals = _object(raw["totals"], {
        "gross_amount", "discount_amount", "surcharge_amount", "net_amount",
    })
    amounts = FiscalOperationTotals(
        gross_amount=_money(totals["gross_amount"]),
        discount_amount=_money(totals["discount_amount"]),
        surcharge_amount=_money(totals["surcharge_amount"]),
        net_amount=_money(totals["net_amount"]),
    )
    change = _money(raw["change_amount"])
    document = _object(request["document"], {
        "document_kind", "competence_date", "service_ref", "recipient", "description",
        "gross_amount",
    })
    gross = _money(document["gross_amount"])
    if (
        document["document_kind"] != "nfse" or gross.amount <= 0
        or gross != amounts.gross_amount or gross != amounts.net_amount
        or amounts.discount_amount != Money.zero() or amounts.surcharge_amount != Money.zero()
        or change != Money.zero()
    ):
        raise FiscalValidationError("Only conserved ordinary NFS-e service gross is supported")
    taker, email = _recipient(document["recipient"], validate_municipality)
    return ParsedServicePreparation(
        operation=FiscalOperationSnapshot(
            scope=scope,
            operation_reference=SourceReference(
                source_type, _bounded_text(source["source_id"], 256),
            ),
            operation_kind=kind,
            occurred_at=_instant(raw["occurred_at"]),
            totals=amounts,
            change_amount=change,
        ),
        intent=GovernedServiceIntent(
            service=GovernedReference(*reference(document["service_ref"])),
            review=GovernedReference(*reference(request["review_ref"])),
            use_case_id=use_case,
            competence_date=_date(document["competence_date"]),
            description=_bounded_text(document["description"], 1000),
            gross_amount=gross,
            taker=taker,
            recipient_email=email,
        ),
    )
