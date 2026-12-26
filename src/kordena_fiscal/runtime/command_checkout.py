"""Signed hand-off from the NFCore acquisition to the FM Command checkout.

NFCore is sold only through FM Command + Cakto (Bloco Comercial 1). The NFCore
acquisition stays the canonical commercial reference; this adapter turns it into
a short-lived, HMAC-signed URL of the Command checkout route. Command verifies
the signature, binds the acquisition to its own subscription identity and
redirects the buyer to the Cakto offer of that plan/price. Command later reports
the payment back through the signed `/v1/commercial/command/events` receiver.

The signature only proves that NFCore issued this exact (acquisition, plan,
price, expiry) tuple; it never grants commercial authority by itself, because
the receiver re-validates the acquisition, plan, price and release.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.product.checkout import (
    CommercialCheckoutItem,
    CommercialCheckoutProjection,
    CommercialCheckoutStatus,
    validate_checkout_url,
)
from kordena_fiscal.product.pricing import CommercialPricingConfiguration

from .config import RuntimeConfigurationError

BASE_URL_ENV = "NFCORE_COMMAND_CHECKOUT_BASE_URL"
SECRET_ENV = "NFCORE_COMMAND_CHECKOUT_SECRET_BASE64"
KEY_ID_ENV = "NFCORE_COMMAND_CHECKOUT_KEY_ID"
DEFAULT_KEY_ID = "nfcore-command-checkout-v1"
SIGNATURE_CONTEXT = "nfcore.command.checkout.v1"
HANDOFF_TTL = timedelta(minutes=30)
_RESERVED = frozenset({"acq", "plan", "price", "exp", "kid", "sig"})
_TOKEN = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._:-")


def _token(value: str, field_name: str) -> str:
    if not value or len(value) > 128 or any(char not in _TOKEN for char in value):
        raise FiscalValidationError(f"Command checkout {field_name} is invalid")
    return value


def checkout_signature(
    secret: bytes, *, key_id: str, acquisition: str, plan_id: str, price_id: str, expires: int
) -> str:
    """HMAC-SHA256 over a canonical, unambiguous tuple (Command verifies the same)."""
    material = "|".join(
        (SIGNATURE_CONTEXT, key_id, acquisition, plan_id, price_id, str(expires))
    ).encode("ascii")
    return hmac.new(secret, material, hashlib.sha256).hexdigest()


class CommandCheckoutAdapter:
    """Checkout projector and starter for provider `command`."""

    provider_id = "command"

    def __init__(
        self,
        *,
        base_url: str,
        secret: bytes,
        key_id: str = DEFAULT_KEY_ID,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        normalized = validate_checkout_url(base_url)
        parsed = urlsplit(normalized)
        if parsed.fragment or any(
            key in _RESERVED for key, _ in parse_qsl(parsed.query, keep_blank_values=True)
        ):
            raise RuntimeConfigurationError("Command checkout base URL has reserved parameters")
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise RuntimeConfigurationError("Command checkout secret must be >= 32 bytes")
        self._base_url = normalized
        self._secret = secret
        self._key_id = _token(key_id, "key id")
        self._clock = clock or (lambda: datetime.now(UTC))

    def _url(self, params: list[tuple[str, str]]) -> str:
        parsed = urlsplit(self._base_url)
        query = parse_qsl(parsed.query, keep_blank_values=True) + params
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), ""))

    def project(
        self,
        pricing: CommercialPricingConfiguration | None,
    ) -> CommercialCheckoutProjection:
        if pricing is None:
            return CommercialCheckoutProjection(
                status=CommercialCheckoutStatus.UNCONFIGURED,
                provider=self.provider_id,
                expected_count=0,
                configured_count=0,
                items=(),
            )
        items = tuple(
            CommercialCheckoutItem(
                plan_id=plan.plan_id,
                price_id=price_id,
                provider=self.provider_id,
                checkout_url=self._url([("plan", plan.plan_id), ("price", price_id)]),
            )
            for plan in pricing.plans
            if plan.enabled
            for price_id in plan.price_ids
            if pricing.price(price_id).enabled
        )
        return CommercialCheckoutProjection(
            status=(
                CommercialCheckoutStatus.CONFIGURED if items
                else CommercialCheckoutStatus.UNCONFIGURED
            ),
            provider=self.provider_id,
            expected_count=len(items),
            configured_count=len(items),
            items=items,
        )

    def start_checkout(
        self,
        *,
        item: CommercialCheckoutItem,
        acquisition_reference: str,
    ) -> str:
        if not isinstance(item, CommercialCheckoutItem) or item.provider != self.provider_id:
            raise FiscalValidationError("checkout item does not belong to FM Command")
        acquisition = _token(acquisition_reference.strip(), "acquisition")
        plan_id = _token(item.plan_id, "plan")
        price_id = _token(item.price_id, "price")
        expires = int((self._clock() + HANDOFF_TTL).timestamp())
        signature = checkout_signature(
            self._secret,
            key_id=self._key_id,
            acquisition=acquisition,
            plan_id=plan_id,
            price_id=price_id,
            expires=expires,
        )
        return self._url(
            [
                ("acq", acquisition),
                ("plan", plan_id),
                ("price", price_id),
                ("exp", str(expires)),
                ("kid", self._key_id),
                ("sig", signature),
            ]
        )


def command_checkout_from_env(
    environ: Mapping[str, str] | None = None,
) -> CommandCheckoutAdapter | None:
    """Absent configuration keeps the purchase path closed; malformed fails loudly."""
    source = os.environ if environ is None else environ
    base_url = source.get(BASE_URL_ENV, "").strip()
    encoded = source.get(SECRET_ENV, "").strip()
    if not base_url and not encoded:
        return None
    if not base_url or not encoded:
        raise RuntimeConfigurationError(
            f"{BASE_URL_ENV} and {SECRET_ENV} must be configured together"
        )
    try:
        secret = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise RuntimeConfigurationError(f"{SECRET_ENV} has invalid base64 encoding") from None
    try:
        return CommandCheckoutAdapter(
            base_url=base_url,
            secret=secret,
            key_id=source.get(KEY_ID_ENV, "").strip() or DEFAULT_KEY_ID,
        )
    except FiscalValidationError as exc:
        raise RuntimeConfigurationError(f"{BASE_URL_ENV} is invalid") from exc


__all__ = [
    "CommandCheckoutAdapter",
    "checkout_signature",
    "command_checkout_from_env",
]
