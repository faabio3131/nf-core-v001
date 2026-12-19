"""Olist installation consent and OAuth state over the common durable authority."""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta

from kordena_fiscal.domain import ExecutionScope
from kordena_fiscal.integrations.erp_installation_authority import (
    ErpSandboxInstallationAuthority,
    _aware,
    _digest,
)
from kordena_fiscal.integrations.erp_registry import ErpInstallationSelection
from kordena_fiscal.integrations.olist_v3 import (
    OLIST_KEY,
    OlistReviewRequired,
    olist_sandbox_registry,
)

_STATE = re.compile(r"[a-f0-9]{64}")


def _key(scope: ExecutionScope) -> str:
    return "erp-olist-installation-" + _digest(list(scope.identity_material))


class OlistSandboxInstallationAuthority(ErpSandboxInstallationAuthority):
    _provider_key = OLIST_KEY
    _registry = staticmethod(olist_sandbox_registry)
    _error = OlistReviewRequired
    _schema = "nfcore.olist-internal-installation/v1"
    _namespace = "olist"

    def begin_oauth(
        self, scope: ExecutionScope, installation_id: str, *,
        session_token: str, csrf_token: str,
    ) -> str:
        """Persist only a random state digest bound to current revision and session."""
        now = self._now(scope)
        human = self._actor(scope, session_token, csrf_token, now)
        state = secrets.token_hex(32)
        state_key = "erp-olist-oauth:" + hashlib.sha256(state.encode()).hexdigest()
        with self._factory() as uow:
            uow.lock_configuration_command(scope, _key(scope))
            selected = self._read(uow, scope, self._canonical(uow, scope))
            if (
                selected is None or not selected.active
                or selected.binding.installation_id != installation_id
            ):
                raise OlistReviewRequired("Olist active internal installation unavailable")
            row: dict[str, object] = {
                "schema": "nfcore.olist-oauth-state/v1",
                "scope": list(scope.identity_material),
                "selection": selected.configuration_payload(),
                "source": selected.binding.source_claims(),
                "actor": human.account.account_id,
                "session_sha256": hashlib.sha256(human.session_id.encode()).hexdigest(),
                "expires_at": (now + timedelta(minutes=5)).isoformat(),
                "consumed": False,
            }
            if uow.commercial.reserve_configuration_command(
                scope, state_key, _digest(row),
            ) is not None:
                raise OlistReviewRequired("Olist OAuth state collision")
            uow.commercial.complete_configuration_command(scope, state_key, row)
            if self._actor(scope, session_token, csrf_token, self._now(scope)) != human:
                raise OlistReviewRequired("Olist session changed during authorization")
            self._audit(uow, scope, human, now, _key(scope), "erp_oauth_begin")
            uow.commit()
        return state

    def consume_oauth(
        self, scope: ExecutionScope, installation_id: str, state: str, *,
        session_token: str, csrf_token: str,
    ) -> ErpInstallationSelection:
        """Consume before any exchange; never release a stale or replayed challenge."""
        now = self._now(scope)
        human = self._actor(scope, session_token, csrf_token, now)
        if not isinstance(state, str) or not _STATE.fullmatch(state):
            raise OlistReviewRequired("Olist OAuth state invalid")
        state_key = "erp-olist-oauth:" + hashlib.sha256(state.encode()).hexdigest()
        with self._factory() as uow:
            uow.lock_configuration_command(scope, _key(scope))
            selected = self._read(uow, scope, self._canonical(uow, scope))
            row = uow.commercial.configuration_receipt(scope, state_key)
            if (
                selected is None or not selected.active
                or selected.binding.installation_id != installation_id
                or row is None or row.get("schema") != "nfcore.olist-oauth-state/v1"
                or row.get("scope") != list(scope.identity_material)
                or row.get("selection") != selected.configuration_payload()
                or row.get("source") != selected.binding.source_claims()
                or row.get("actor") != human.account.account_id
                or row.get("session_sha256") != hashlib.sha256(
                    human.session_id.encode(),
                ).hexdigest()
                or row.get("consumed") is not False
            ):
                raise OlistReviewRequired("Olist OAuth state stale, invalid or replayed")
            expiry = row.get("expires_at")
            if not isinstance(expiry, str):
                raise OlistReviewRequired("Olist OAuth state expiry invalid")
            try:
                expires = datetime.fromisoformat(expiry)
            except ValueError:
                raise OlistReviewRequired("Olist OAuth state expiry invalid") from None
            if not _aware(expires) or expires <= now:
                raise OlistReviewRequired("Olist OAuth state expired")
            if not uow.commercial.replace_configuration_receipt(
                scope, state_key, row, {**row, "consumed": True},
            ):
                raise OlistReviewRequired("Olist OAuth state already consumed")
            if self._actor(scope, session_token, csrf_token, self._now(scope)) != human:
                raise OlistReviewRequired("Olist session changed during authorization")
            self._audit(uow, scope, human, now, _key(scope), "erp_oauth_consume")
            uow.commit()
            return selected
