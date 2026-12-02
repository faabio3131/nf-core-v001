"""Host-neutral reviewed operation material; no issuance or consumer tax authority."""

from __future__ import annotations

import os
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from kordena_fiscal.documents import FiscalLineSnapshot, FiscalPaymentSnapshot, PaymentMethodKind
from kordena_fiscal.domain import FiscalDocumentKind, FiscalValidationError, Money
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.tax import (
    RecipientTaxProfile,
    TaxOperationType,
    TaxRuleContext,
    TaxRuleEngine,
)
from kordena_fiscal.web.native_sale_preparation import _number

from .native_nfse_policy import resolve_national_treatment
from .native_sale_policy import load_sale_policy
from .sale_facts import parse_sale_rule, recipient_from_review
from .sales_governance import GovernedRegistry, _validate_jurisdiction, identifier, version

SOURCE_FIELDS = {"tenant_id", "unit_id", "snapshot_id", "fingerprint", "amount_minor", "currency"}
REVIEW_FIELDS = {
    "source", "document_kind", "issued_at", "jurisdiction", "policy_sha256",
    "recipient_ref", "lines", "payments", "change_amount",
}
LINE_FIELDS = {"ref", "quantity", "unit_price", "discount", "freight", "other"}
TAXABLE_FIELDS = {"taxable_quantity", "taxable_unit_price"}


def sha256(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise FiscalValidationError("invalid fiscal pin")
    return value


def validate_source(
    reg: GovernedRegistry, raw: Any, snapshot_id: str,
) -> dict[str, Any]:
    if (
        not isinstance(raw, dict) or set(raw) != SOURCE_FIELDS
        or identifier(raw["tenant_id"]) != reg.tenant
        or identifier(raw["unit_id"]) != reg.unit
        or sha256(raw["snapshot_id"]) != snapshot_id
        or type(raw["amount_minor"]) is not int
        or not 0 < raw["amount_minor"] <= 999_999_999_999
        or raw["currency"] != "BRL"
    ):
        raise FiscalValidationError("invalid operation source")
    sha256(raw["fingerprint"])
    return dict(raw)


def reference(raw: Any) -> tuple[str, int, str]:
    if not isinstance(raw, dict) or set(raw) != {"external_id", "version", "pin"}:
        raise FiscalValidationError("invalid governed reference")
    number = version(raw["version"])
    if number == 0:
        raise FiscalValidationError("reference must have a persisted version")
    return identifier(raw["external_id"]), number, sha256(raw["pin"])


def resolve_reference(
    registry: GovernedRegistry, kind: str, raw: Any, now: datetime,
) -> dict[str, Any]:
    external_id, number, pin = reference(raw)
    return registry.approved(kind, external_id, number, pin, now=now, lock=True)


def review_material(
    reg: GovernedRegistry, snapshot_id: str, data: dict[str, Any], *, now: datetime,
    prepare_nfse: bool = False,
) -> dict[str, Any]:
    """Resolve approved facts and current policy inside the fiscal transaction.

    The returned material is server-only. It is never returned to the workload
    or used to infer authorization, a settlement, or a transmission.
    """
    if set(data) != REVIEW_FIELDS:
        raise FiscalValidationError("invalid operation review fields")
    source = validate_source(reg, data["source"], sha256(snapshot_id))
    kind = FiscalDocumentKind(data["document_kind"])
    if kind not in {FiscalDocumentKind.NFE, FiscalDocumentKind.NFCE, FiscalDocumentKind.NFSE}:
        raise FiscalValidationError("unsupported review document kind")
    issued = datetime.fromisoformat(data["issued_at"])
    if issued.tzinfo is None or issued > now:
        raise FiscalValidationError("review requires an explicit past issuance instant")
    jurisdiction = data["jurisdiction"]
    if not isinstance(jurisdiction, dict) or set(jurisdiction) != {
        "state_code", "municipality_ibge_code",
    }:
        raise FiscalValidationError("issuer jurisdiction required")
    origin = _validate_jurisdiction(
        jurisdiction["state_code"], jurisdiction["municipality_ibge_code"],
    )
    pin = sha256(data["policy_sha256"])
    recipient_data = (
        None if data["recipient_ref"] is None
        else resolve_reference(reg, "recipient", data["recipient_ref"], now)
    )
    recipient = None if recipient_data is None else recipient_from_review(recipient_data)
    if recipient is None and kind is not FiscalDocumentKind.NFCE:
        raise FiscalValidationError("identified recipient required")
    issuer = reg.uow.control_plane.resolve_profile(
        host_namespace=reg.scope.host_namespace or "", tenant_id=reg.scope.tenant_id,
        unit_id=reg.scope.unit_id, environment=reg.scope.environment, instant=now,
    )
    if (
        issuer is None or issuer.scope.identity_partition_key != reg.scope.identity_partition_key
        or not issuer.is_effective_at(issued)
        or issuer.address.jurisdiction != origin
    ):
        raise FiscalValidationError("current scoped issuer profile required")
    raw_lines = data["lines"]
    if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= 500:
        raise FiscalValidationError("operation lines required")
    total = Decimal(source["amount_minor"]) / Decimal(100)
    if kind is FiscalDocumentKind.NFSE:
        # Classification only. Do not infer service settlement or tax amount.
        if data["payments"] != [] or data["change_amount"] != "0.00":
            raise FiscalValidationError("service classification does not attest settlement")
        if recipient is None:
            raise FiscalValidationError("service taker required")
        gross = Decimal(0)
        resolved_services = []
        for line in raw_lines:
            if not isinstance(line, dict) or set(line) != {"ref", "gross_amount"}:
                raise FiscalValidationError("invalid service review line")
            service = resolve_reference(reg, "service", line["ref"], now)
            gross += _number(line["gross_amount"], 2, positive=True)
            service_policy = resolve_national_treatment(os.environ, reg.scope, {
                "issuer_profile_id": issuer.profile_id,
                "issuer_profile_version": issuer.version,
                "issuer_cnpj": issuer.cnpj.value,
                "issuer_tax_regime": int(issuer.tax_regime),
                "issuer_municipality_ibge": origin.municipality_ibge_code,
                "service_state_code": service["state_code"],
                "service_municipality_ibge": service["municipality_ibge_code"],
                "national_taxation_code": service.get("national_taxation_code"),
                "municipal_service_code": service["municipal_service_code"],
                "taker_country": "BR",
                "iss_withheld": service["iss_withheld"],
                "nbs_code": service.get("nbs_code"),
                "municipal_taxation_detail": service.get("municipal_taxation_detail"),
                "source_normative": service["source_normative"],
                "rule_version": service["rule_version"],
            }, issued.date(), source_type="nfcore-governed-service", source_id=snapshot_id)
            if service_policy is None or service_policy.digest != pin:
                raise PersistenceConflictError("reviewed service policy unavailable")
            treatment = service_policy.treatment
            if (
                now.date() < treatment.effective_from
                or (treatment.effective_to is not None and now.date() >= treatment.effective_to)
            ):
                raise PersistenceConflictError("service policy no longer effective")
            resolved_services.append((service, service_policy))
        if gross != total:
            raise FiscalValidationError("service gross total differs from commercial source")
        if prepare_nfse:
            if len(resolved_services) != 1:
                raise FiscalValidationError("National DPS requires one reviewed service")
            service, service_policy = resolved_services[0]
            return {
                "document_kind": "nfse", "source": source, "issued_at": issued,
                "issuer": issuer, "recipient": recipient, "service": service,
                "policy": service_policy, "gross": gross,
            }
        return {"document_kind": "nfse", "source": source, "classification_only": True}

    policy, current_pin, _raw = load_sale_policy(os.environ, reg.scope, kind)
    if (
        current_pin != pin or policy["issuer_profile_id"] != issuer.profile_id
        or policy["issuer_profile_version"] != issuer.version
    ):
        raise PersistenceConflictError("sale policy or issuer changed")
    payments = data["payments"]
    if not isinstance(payments, list) or not 1 <= len(payments) <= 100:
        raise FiscalValidationError("explicit payment facts required")
    paid = Decimal(0)
    for payment in payments:
        if not isinstance(payment, dict) or set(payment) not in (
            {"method", "amount"},
            {"method", "amount", "acquirer_cnpj", "brand", "authorization"},
        ):
            raise FiscalValidationError("invalid payment facts")
        payment_amount = _number(payment["amount"], 2, positive=True)
        FiscalPaymentSnapshot(
            PaymentMethodKind(payment["method"]), Money(payment_amount),
            card_acquirer_cnpj=payment.get("acquirer_cnpj"), card_brand=payment.get("brand"),
            card_authorization=payment.get("authorization"),
        )
        paid += payment_amount
    if paid - _number(data["change_amount"], 2) != total:
        raise FiscalValidationError("payment facts do not conserve source total")
    destination = (
        origin.state_code if recipient is None else recipient.address.jurisdiction.state_code
    )
    if kind is FiscalDocumentKind.NFCE and destination != origin.state_code:
        raise FiscalValidationError("NFC-e requires same-state recipient")
    profile = (
        RecipientTaxProfile.CONSUMER_FINAL
        if recipient is None or recipient.final_consumer
        else RecipientTaxProfile.TAXPAYER if recipient.ie_indicator in {1, 2}
        else RecipientTaxProfile.NON_TAXPAYER
    )
    rules = tuple(parse_sale_rule(raw, document_kind=kind) for raw in policy["rules"])
    if destination != origin.state_code:
        rules = tuple(rule for rule in rules if rule.selector.destination_state_code == destination)
    items: list[dict[str, Any]] = []
    net = Decimal(0)
    for index, line in enumerate(raw_lines, 1):
        if not isinstance(line, dict) or set(line) not in (
            LINE_FIELDS, LINE_FIELDS | TAXABLE_FIELDS,
        ):
            raise FiscalValidationError("invalid governed product line")
        binding = resolve_reference(reg, "product", line["ref"], now)
        product_id = binding["product_id"]
        if policy["products"].get(product_id) != {"version": binding["profile_version"]}:
            raise PersistenceConflictError("product is not pinned in reviewed policy")
        product = reg.uow.commercial.resolve_product_profile(
            tenant_id=reg.scope.tenant_id, unit_id=reg.scope.unit_id,
            environment=reg.scope.environment, product_id=product_id, instant=issued,
        )
        if (
            product is None or product.version != binding["profile_version"]
            or product.scope.identity_partition_key != reg.scope.identity_partition_key
        ):
            raise PersistenceConflictError("product profile changed")
        quantity = _number(line["quantity"], 4, positive=True)
        price = _number(line["unit_price"], 10, positive=True)
        gross_line = (quantity * price).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        discount = _number(line["discount"], 2)
        freight = _number(line["freight"], 2)
        other = _number(line["other"], 2)
        context = TaxRuleContext(
            scope=reg.scope, instant=issued, jurisdiction=origin, tax_regime=issuer.tax_regime,
            document_kind=kind, operation_type=TaxOperationType.SALE, recipient_profile=profile,
            product=product, destination_state_code=destination,
        )
        decision = TaxRuleEngine().resolve(context, rules)
        # Reuse canonical line validation (units, quantities, allocations and tax decision).
        FiscalLineSnapshot(
            line_number=index, product=product, quantity=quantity, unit_price=Money(price),
            gross_amount=Money(gross_line), tax_decision=decision,
            discount_amount=Money(discount), surcharge_amount=Money(freight + other),
            freight_amount=Money(freight),
            taxable_quantity=_number(line["taxable_quantity"], 4, positive=True)
            if "taxable_quantity" in line else None,
            taxable_unit_price=_number(line["taxable_unit_price"], 10)
            if "taxable_unit_price" in line else None,
        )
        # A currently expired or superseded tax rule cannot authorize a new preparation.
        current = TaxRuleEngine().resolve(
            TaxRuleContext(
                scope=reg.scope, instant=now, jurisdiction=origin, tax_regime=issuer.tax_regime,
                document_kind=kind, operation_type=TaxOperationType.SALE, recipient_profile=profile,
                product=product, destination_state_code=destination,
            ), rules,
        )
        if current != decision:
            raise PersistenceConflictError("tax decision changed after source instant")
        net += gross_line - discount + freight + other
        items.append({k: v for k, v in line.items() if k != "ref"} | {"product_id": product_id})
    if net != total:
        raise FiscalValidationError("review allocations do not conserve source total")
    return {
        "source": source,
        "document_kind": kind.value, "issued_at": data["issued_at"],
        "jurisdiction": jurisdiction, "policy_sha256": pin, "recipient": recipient_data,
        "items": items, "payments": data["payments"], "change_amount": data["change_amount"],
    }
