"""1C-2b-4 strict facts parsing, independent of any HTTP mutation."""

from copy import deepcopy
from decimal import Decimal

import pytest

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.runtime.atomic_service_preparation import _fingerprint
from kordena_fiscal.runtime.service_preparation_parser import parse_service_preparation


def _payload():
    return {
        "contract_version": "nfcore.service-preparation/v1",
        "use_case_id": "service-billing",
        "operation": {
            "operation_reference": {"source_type": "billing-charge", "source_id": "charge-1"},
            "operation_kind": "service",
            "occurred_at": "2026-12-01T09:00:00-03:00",
            "totals": {
                "gross_amount": "147.00", "discount_amount": "0.00",
                "surcharge_amount": "0.00", "net_amount": "147.00",
            },
            "payments": [], "settled_at": None, "change_amount": "0.00",
        },
        "document": {
            "document_kind": "nfse", "competence_date": "2026-12-01",
            "service_ref": {"external_id": "service-1", "version": 1, "pin": "a" * 64},
            "recipient": {
                "tax_id": "12345678909", "name": "Synthetic recipient",
                "address": {
                    "street": "Rua Exemplo", "number": "100", "district": "Centro",
                    "municipality_name": "Sao Paulo", "municipality_ibge_code": "3550308",
                    "state_code": "SP", "postal_code": "01001000", "country_code": "BR",
                },
                "email": "test@example.invalid",
            },
            "description": "Synthetic service", "gross_amount": "147.00",
        },
        "review_ref": {"external_id": "review-1", "version": 2, "pin": "b" * 64},
    }


def _municipality(state, code, name):
    # Synthetic catalog fixture: no production support or external lookup.
    if (state, code, name) != ("SP", "3550308", "Sao Paulo"):
        raise FiscalValidationError("Municipality mismatch")


def _parse(body):
    return parse_service_preparation(
        body,
        scope=ExecutionScope("account", "unit", FiscalEnvironment.HOMOLOGATION, "c", "test"),
        validate_municipality=_municipality,
    )


@pytest.mark.parametrize("kind", ["membership", "subscription", "service",
                                  "recurring_charge", "saas_billing"])
def test_five_families_as_facts_not_admission(kind):
    body = _payload()
    body["operation"]["operation_kind"] = kind
    parsed = _parse(body)
    assert parsed.operation.operation_kind.value == kind
    assert parsed.intent.gross_amount.amount == Decimal("147.00")
    assert parsed.intent.recipient_email == "test@example.invalid"
    assert parsed.operation.scope.tenant_id == "account"
    assert parsed.intent.taker.tax_id.value == "12345678909"


@pytest.mark.parametrize(("path", "value"), [
    (("tenant_id",), "foreign"),
    (("operation", "operation_kind"), "sale"),
    (("operation", "operation_kind"), "other"),
    (("operation", "occurred_at"), "2026-12-01T09:00:00"),
    (("operation", "occurred_at"), "2026-02-30T09:00:00Z"),
    (("operation", "totals", "gross_amount"), 147),
    (("operation", "totals", "gross_amount"), "147.0"),
    (("operation", "totals", "gross_amount"), "NaN"),
    (("operation", "payments"), {}),
    (("operation", "settled_at"), "2026-12-01T09:00:00Z"),
    (("operation", "change_amount"), "0.01"),
    (("document", "document_kind"), "nfe"),
    (("document", "competence_date"), "20261201"),
    (("document", "gross_amount"), "146.00"),
    (("document", "tax_rate"), "3.00"),
    (("document", "recipient", "tax_id"), "12345678900"),
    (("document", "recipient", "tax_id"), "abc12345678909"),
    (("document", "recipient", "name"), " "),
    (("document", "recipient", "email"), "test@@example.invalid"),
    (("document", "recipient", "email"), "a..b@example.invalid"),
    (("document", "recipient", "address", "country_code"), "US"),
    (("document", "recipient", "address", "municipality_name"), "Other city"),
    (("document", "recipient", "address", "municipality_ibge_code"), "3599999"),
    (("document", "recipient", "address", "state_code"), "RJ"),
    (("document", "recipient", "address", "postal_code"), "01001-000"),
    (("document", "service_ref", "version"), True),
    (("review_ref", "pin"), "invalid"),
])
def test_invalid_nested_facts_rejected(path, value):
    body = deepcopy(_payload())
    target = body
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    with pytest.raises(FiscalValidationError):
        _parse(body)


def test_email_is_optional_but_bound_when_present():
    body = _payload()
    first = _parse(body)
    body["document"]["recipient"]["email"] = "other@example.invalid"
    second = _parse(body)
    del body["document"]["recipient"]["email"]
    third = _parse(body)
    assert third.intent.recipient_email is None
    assert len({
        _fingerprint("source", result.operation, result.intent)
        for result in (first, second, third)
    }) == 3


def test_cnpj_and_unavailable_catalog():
    body = _payload()
    body["document"]["recipient"]["tax_id"] = "11222333000181"
    assert _parse(body).intent.taker.tax_id.value == "11222333000181"

    def unavailable(*_args):
        raise FiscalValidationError("Verified municipality catalog unavailable")

    with pytest.raises(FiscalValidationError, match="catalog unavailable"):
        parse_service_preparation(
            body, scope=_parse(body).operation.scope, validate_municipality=unavailable,
        )
