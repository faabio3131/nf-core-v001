"""Bloco Comercial 1: NFCore hands the acquisition to FM Command, signed."""

from __future__ import annotations

import base64
import hmac
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.product.checkout import CommercialCheckoutItem
from kordena_fiscal.product.pricing import (
    BillingCadence,
    CommercialPricingConfiguration,
    PlanDefinition,
    PriceDefinition,
)
from kordena_fiscal.runtime.command_checkout import (
    CommandCheckoutAdapter,
    checkout_signature,
    command_checkout_from_env,
)
from kordena_fiscal.runtime.config import RuntimeConfigurationError

BASE = "https://command.example.test/api/billing/nfcore/checkout"
SECRET = b"s" * 32
NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


def _pricing() -> CommercialPricingConfiguration:
    prices = (
        PriceDefinition("starter-monthly", "BRL", BillingCadence.MONTHLY, Decimal("97.00")),
        PriceDefinition("pro-monthly", "BRL", BillingCadence.MONTHLY, Decimal("197.00")),
        PriceDefinition("pro-annual", "BRL", BillingCadence.ANNUAL, Decimal("1970.00"),
                        enabled=False),
    )
    return CommercialPricingConfiguration(
        configuration_id="bc1-command",
        version=1,
        prices=prices,
        plans=(
            PlanDefinition("starter", "Starter", "growth", ("starter-monthly",)),
            PlanDefinition("pro", "Pro", "growth", ("pro-monthly", "pro-annual")),
            PlanDefinition("old", "Old", "growth", ("starter-monthly",), enabled=False),
        ),
    )


def _adapter() -> CommandCheckoutAdapter:
    return CommandCheckoutAdapter(base_url=BASE, secret=SECRET, clock=lambda: NOW)


def test_projection_lists_only_enabled_plan_prices_for_command() -> None:
    projection = _adapter().project(_pricing())
    assert projection.provider == "command"
    assert [(i.plan_id, i.price_id) for i in projection.items] == [
        ("starter", "starter-monthly"),
        ("pro", "pro-monthly"),
    ]
    assert all(i.checkout_url.startswith(BASE + "?plan=") for i in projection.items)
    assert _adapter().project(None).items == ()


def test_start_checkout_signs_acquisition_plan_price_and_expiry() -> None:
    item = _adapter().project(_pricing()).items[1]
    url = _adapter().start_checkout(item=item, acquisition_reference="acq-" + "a" * 32)
    query = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
    assert urlsplit(url).netloc == "command.example.test"
    assert query["acq"] == "acq-" + "a" * 32
    assert (query["plan"], query["price"]) == ("pro", "pro-monthly")
    assert int(query["exp"]) == int(NOW.timestamp()) + 1800
    expected = checkout_signature(
        SECRET, key_id=query["kid"], acquisition=query["acq"], plan_id="pro",
        price_id="pro-monthly", expires=int(query["exp"]),
    )
    assert hmac.compare_digest(query["sig"], expected)
    forged = checkout_signature(
        SECRET, key_id=query["kid"], acquisition=query["acq"], plan_id="starter",
        price_id="starter-monthly", expires=int(query["exp"]),
    )
    assert forged != query["sig"]


def test_start_checkout_refuses_foreign_items_and_bad_references() -> None:
    foreign = CommercialCheckoutItem("pro", "pro-monthly", "cakto", "https://pay.cakto.com.br/x")
    with pytest.raises(FiscalValidationError):
        _adapter().start_checkout(item=foreign, acquisition_reference="acq-1")
    item = _adapter().project(_pricing()).items[0]
    with pytest.raises(FiscalValidationError):
        _adapter().start_checkout(item=item, acquisition_reference="acq 1&sig=x")


def test_configuration_is_closed_when_absent_and_strict_when_partial() -> None:
    assert command_checkout_from_env({}) is None
    secret = base64.b64encode(SECRET).decode()
    configured = command_checkout_from_env(
        {"NFCORE_COMMAND_CHECKOUT_BASE_URL": BASE, "NFCORE_COMMAND_CHECKOUT_SECRET_BASE64": secret}
    )
    assert configured is not None and configured.provider_id == "command"
    for env in (
        {"NFCORE_COMMAND_CHECKOUT_BASE_URL": BASE},
        {"NFCORE_COMMAND_CHECKOUT_SECRET_BASE64": secret},
        {"NFCORE_COMMAND_CHECKOUT_BASE_URL": BASE,
         "NFCORE_COMMAND_CHECKOUT_SECRET_BASE64": base64.b64encode(b"short").decode()},
        {"NFCORE_COMMAND_CHECKOUT_BASE_URL": "http://command.example.test/x",
         "NFCORE_COMMAND_CHECKOUT_SECRET_BASE64": secret},
        {"NFCORE_COMMAND_CHECKOUT_BASE_URL": BASE + "?sig=1",
         "NFCORE_COMMAND_CHECKOUT_SECRET_BASE64": secret},
    ):
        with pytest.raises(RuntimeConfigurationError):
            command_checkout_from_env(env)
