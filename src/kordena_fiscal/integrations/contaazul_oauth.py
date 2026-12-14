"""Conta Azul authorization code and rotating refresh contract for internal tests."""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlencode

from kordena_fiscal.control_plane.webhook_policy import normalize_webhook_url
from kordena_fiscal.integrations.contaazul_sync import SCOPES, ContaAzulInstallation
from kordena_fiscal.integrations.contaazul_v1 import ReviewRequired, decode
from kordena_fiscal.integrations.erp_registry import ErpInstallationSelection

TOKEN_URL = "https://api-v2.contaazul.com/oauth/token"
AUTHORIZE = "https://login.contaazul.com/#/oauth/authorize?"
SCOPE = "openid profile aws.cognito.signin.user.admin"


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _token(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[!-~]{1,4096}", value):
        raise ReviewRequired("Invalid OAuth material")
    return value


@dataclass(frozen=True, repr=False, slots=True)
class TokenPair:
    access: str
    refresh: str
    expires_at: datetime


class SandboxOAuth:
    """Trusted composition injects sandbox transport and verifier + vault CAS.

    No runtime route. Secrets are only passed to the injected ephemeral ports.
    Unknown outcomes invalidate this attempt and require fresh consent.
    """

    def __init__(
        self,
        installation: ContaAzulInstallation,
        *,
        client_id: str,
        redirect: str,
        transport: Callable[[str, bytes, bytes], tuple[int, bytes]],
        verify_and_rotate: Callable[[ErpInstallationSelection, TokenPair, int], bool],
    ) -> None:
        if normalize_webhook_url(redirect)[0] != redirect or ":" in _token(client_id):
            raise ReviewRequired("Invalid OAuth client")
        self._authority = installation
        self._client = client_id
        self._redirect = redirect
        self._post = transport
        self._rotate = verify_and_rotate

    def _key(self, selected: ErpInstallationSelection, purpose: str, value: str) -> str:
        return "ca-oauth-" + _digest(
            "|".join(
                (
                    selected.configuration_reference,
                    str(selected.configuration_revision),
                    self._client,
                    self._redirect,
                    purpose,
                    value,
                )
            )
        )

    def begin(self, selected: ErpInstallationSelection) -> str:
        state = secrets.token_urlsafe(32)
        key = self._key(selected, "authorization", state)
        scope = selected.binding.scope
        with self._authority.transaction() as uow:
            if self._authority.resolve_active_in_transaction(scope, uow) != selected:
                raise ReviewRequired("Inactive OAuth installation")
            expires = self._authority.instant(scope) + timedelta(minutes=5)
            if uow.commercial.reserve_configuration_command(scope, key, _digest(state)) is not None:
                raise ReviewRequired("OAuth attempt already exists")
            uow.commercial.complete_configuration_command(
                scope,
                key,
                {"expires": expires.isoformat(), "used": False},
            )
            uow.commit()
        return AUTHORIZE + urlencode(
            {
                "response_type": "code",
                "client_id": self._client,
                "redirect_uri": self._redirect,
                "state": state,
                "scope": SCOPE,
            }
        )

    def exchange(
        self,
        selected: ErpInstallationSelection,
        *,
        state: str,
        code: str,
        secret: str,
    ) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", state):
            raise ReviewRequired("Invalid OAuth state")
        key = self._key(selected, "authorization", state)
        scope = selected.binding.scope
        with self._authority.transaction() as uow:
            if self._authority.resolve_active_in_transaction(scope, uow) != selected:
                raise ReviewRequired("Inactive OAuth installation")
            row = uow.commercial.configuration_receipt(scope, key)
            now = self._authority.instant(scope)
            if (
                row is None
                or row.get("used") is not False
                or datetime.fromisoformat(str(row.get("expires"))) <= now
                or not uow.commercial.replace_configuration_receipt(scope, key, row, {"used": True})
            ):
                raise ReviewRequired("OAuth attempt expired or spent")
            uow.commit()
        self._exchange(
            selected,
            secret,
            {
                "grant_type": "authorization_code",
                "code": _token(code),
                "redirect_uri": self._redirect,
            },
        )

    def refresh(
        self,
        selected: ErpInstallationSelection,
        *,
        previous: str,
        secret: str,
    ) -> None:
        scope = selected.binding.scope
        key = self._key(selected, "refresh", _token(previous))
        with self._authority.transaction() as uow:
            if self._authority.resolve_active_in_transaction(scope, uow) != selected:
                raise ReviewRequired("Inactive OAuth installation")
            if (
                uow.commercial.reserve_configuration_command(
                    scope,
                    key,
                    _digest(key),
                )
                is not None
            ):
                raise ReviewRequired("Refresh already attempted")
            uow.commercial.complete_configuration_command(scope, key, {"used": True})
            uow.commit()
        self._exchange(
            selected,
            secret,
            {
                "grant_type": "refresh_token",
                "refresh_token": previous,
            },
        )

    def _exchange(
        self,
        selected: ErpInstallationSelection,
        secret: str,
        fields: dict[str, str],
    ) -> None:
        if len(selected.enabled_operations) != 1:
            raise ReviewRequired("Ambiguous grant")
        operation = next(iter(selected.enabled_operations))
        grant = self._authority.current(selected, operation)
        if grant is None or grant.required_scopes != SCOPES or grant.audience != self._client:
            raise ReviewRequired("OAuth application or scope mismatch")
        basic = base64.b64encode((self._client + ":" + _token(secret)).encode())
        now = self._authority.instant(selected.binding.scope)
        try:
            status, raw = self._post(TOKEN_URL, b"Basic " + basic, urlencode(fields).encode())
            if status != 200:
                raise ValueError
            result = decode(raw)
            ttl = result.get("expires_in")
            if (
                result.get("token_type") != "Bearer"
                or type(ttl) is not int
                or not 0 < ttl <= 3600
                or result.get("refresh_token") == fields.get("refresh_token")
                or result.get("access_token") == result.get("refresh_token")
                or frozenset(result.get("scope", SCOPE).split()) != SCOPES
            ):
                raise ValueError
            pair = TokenPair(
                _token(result["access_token"]),
                _token(result["refresh_token"]),
                now + timedelta(seconds=ttl),
            )
            if (
                self._authority.current(selected, operation) != grant
                or self._authority.instant(selected.binding.scope) >= pair.expires_at
                or self._rotate(selected, pair, grant.secret_revision) is not True
            ):
                raise ValueError
        except Exception:
            raise ReviewRequired("OAuth exchange requires reconciliation") from None
