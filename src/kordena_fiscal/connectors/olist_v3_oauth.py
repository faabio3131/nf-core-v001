"""Olist documented OAuth wire protocol, not an installation/session authority.

No automatic refresh retry: a timeout may have consumed a rotating grant.
Only trusted composition may call this adapter after state/consent/lease checks.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode, urlsplit

from kordena_fiscal.connectors.olist_v3_api import (
    OlistApiError,
    decode_olist_object,
    safe_token,
)

_HOST = "accounts.tiny.com.br"
_BASE = "/realms/tiny/protocol/openid-connect"
AUTHORIZE_URL = "https://" + _HOST + _BASE + "/auth"
_MAX_RESPONSE = 65_536


class OlistOAuthError(RuntimeError):
    def __init__(self, *, retryable: bool, needs_reauth: bool) -> None:
        super().__init__("Olist OAuth unavailable")
        self.retryable = retryable
        self.needs_reauth = needs_reauth


@dataclass(frozen=True, slots=True, repr=False)
class OlistTokenSet:
    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime
    scopes: frozenset[str]

    def __repr__(self) -> str:
        return "OlistTokenSet(<redacted>)"


class OlistOAuthClient:
    def __init__(self, *, client_id: str, client_secret: str, redirect_uri: str) -> None:
        parts = urlsplit(redirect_uri)
        if (
            not safe_token(client_id) or not safe_token(client_secret)
            or len(client_id) > 256 or len(client_secret) > 1024
            or parts.scheme != "https" or not parts.hostname
            or parts.username is not None or parts.password is not None
            or parts.query or parts.fragment or not parts.path
            or any(ord(ch) < 33 or ord(ch) > 126 for ch in redirect_uri)
        ):
            raise ValueError("Olist OAuth configuration invalid")
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri

    def authorization_url(self, state: str) -> str:
        if (
            not isinstance(state, str) or len(state) != 64
            or any(ch not in "0123456789abcdef" for ch in state)
        ):
            raise ValueError("Olist OAuth state invalid")
        return AUTHORIZE_URL + "?" + urlencode({
            "client_id": self._client_id, "redirect_uri": self._redirect_uri,
            "scope": "openid", "response_type": "code", "state": state,
        })

    def _request(self, fields: dict[str, str], *, now: datetime) -> OlistTokenSet:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Olist OAuth clock invalid")
        body = urlencode({
            **fields, "client_id": self._client_id, "client_secret": self._client_secret,
        })
        connection = HTTPSConnection(_HOST, timeout=10)
        try:
            connection.request(
                "POST", _BASE + "/token", body=body,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
            )
            response = connection.getresponse()
            if response.status != 200:
                raise OlistOAuthError(
                    # A failed token POST may already have consumed the code or
                    # rotating refresh token; do not recommend a blind retry.
                    retryable=False,
                    needs_reauth=True,
                )
            raw = response.read(_MAX_RESPONSE + 1)
        except (OSError, HTTPException):
            raise OlistOAuthError(retryable=False, needs_reauth=True) from None
        finally:
            connection.close()
        try:
            if len(raw) > _MAX_RESPONSE:
                raise ValueError
            data = decode_olist_object(raw)
            access, refresh = data.get("access_token"), data.get("refresh_token")
            ttl = data.get("expires_in")
            refresh_ttl = data.get("refresh_expires_in", 86400)
            scope = data.get("scope")
            if (
                not isinstance(access, str) or not safe_token(access)
                or not isinstance(refresh, str) or not safe_token(refresh)
                or data.get("token_type") != "Bearer"
                or type(ttl) is not int or not 1 <= ttl <= 14400
                or type(refresh_ttl) is not int or not 1 <= refresh_ttl <= 86400
                or not isinstance(scope, str) or len(scope) > 1024
                or "openid" not in scope.split()
            ):
                raise ValueError
            return OlistTokenSet(
                access, refresh, now + timedelta(seconds=ttl),
                now + timedelta(seconds=refresh_ttl), frozenset(scope.split()),
            )
        except (ValueError, OlistApiError, OverflowError):
            raise OlistOAuthError(retryable=False, needs_reauth=True) from None

    def exchange(self, code: str, *, now: datetime | None = None) -> OlistTokenSet:
        if not safe_token(code) or len(code) > 2048:
            raise OlistOAuthError(retryable=False, needs_reauth=True)
        return self._request({
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": self._redirect_uri,
        }, now=datetime.now(UTC) if now is None else now)

    def refresh(self, refresh_token: str, *, now: datetime | None = None) -> OlistTokenSet:
        if not safe_token(refresh_token):
            raise OlistOAuthError(retryable=False, needs_reauth=True)
        return self._request({
            "grant_type": "refresh_token", "refresh_token": refresh_token,
        }, now=datetime.now(UTC) if now is None else now)
