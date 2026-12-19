"""Internal Olist OAuth lifecycle; reuse immutable encrypted vault and configuration CAS.

No HTTP route or live provider wiring. The identity proof port must establish
account/company/branch and permitted operations independently of OAuth openid.
Local vault is for the explicitly opted-in test/development composition only.
A rotating grant with unknown outcome always requires fresh human authorization.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Protocol

from kordena_fiscal.connectors.olist_v3_api import decode_olist_object, safe_token
from kordena_fiscal.connectors.olist_v3_oauth import OlistTokenSet
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import canonical_erp_json
from kordena_fiscal.integrations.erp_credentials import ErpCredentialMethod, credential_provider_id
from kordena_fiscal.integrations.erp_registry import ErpInstallationSelection
from kordena_fiscal.integrations.olist_installation import OlistSandboxInstallationAuthority
from kordena_fiscal.integrations.olist_v3 import OLIST_KEY, OlistReviewRequired
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.secrets import SecretReference, SecretScope
from kordena_fiscal.vault.local_signing_vault import LocalSigningVault

_LEASE = timedelta(minutes=2)
_MARGIN = timedelta(seconds=30)
_MAX_REVISION = 2_147_483_647


class OlistOAuthTransport(Protocol):
    def exchange(self, code: str, *, now: datetime | None = None) -> OlistTokenSet: ...

    def refresh(self, refresh_token: str, *, now: datetime | None = None) -> OlistTokenSet: ...


@dataclass(frozen=True, slots=True)
class OlistAccountProof:
    """Independent, trusted evidence, not token claims or incoming ERP JSON."""

    account_id: str
    company_id: str
    branch_id: str
    operations: frozenset[str]


class OlistAccountVerifier(Protocol):
    def verify(
        self, selection: ErpInstallationSelection, access_token: str,
    ) -> OlistAccountProof: ...


def _aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


def _provider(selected: ErpInstallationSelection) -> str:
    return credential_provider_id(selected.binding, ErpCredentialMethod.OAUTH2)


def _key(selected: ErpInstallationSelection) -> str:
    return "erp-olist-oauth-token-" + _provider(selected)


def _vault_identity(
    selected: ErpInstallationSelection, revision: int,
) -> tuple[SecretReference, SecretScope, str]:
    binding = selected.binding
    provider = _provider(selected)
    # Dedicated domain and scoped opaque reference; never a filesystem path.
    reference = SecretReference(
        "sec_olist_" + hashlib.sha256(provider.encode()).hexdigest(), revision,
    )
    return reference, SecretScope(
        binding.scope.tenant_id, binding.scope.unit_id, "erp-oauth-token",
    ), provider


def _instant(value: object) -> datetime:
    if not isinstance(value, str):
        raise OlistReviewRequired("Olist OAuth receipt invalid")
    try:
        result = datetime.fromisoformat(value)
    except ValueError:
        raise OlistReviewRequired("Olist OAuth receipt invalid") from None
    if not _aware(result):
        raise OlistReviewRequired("Olist OAuth receipt invalid")
    return result


def _version(row: Mapping[str, object]) -> int:
    version = row.get("version")
    if type(version) is not int or not 1 <= version <= _MAX_REVISION:
        raise OlistReviewRequired("Olist OAuth version invalid")
    return version


def _same(row: Mapping[str, object], selected: ErpInstallationSelection) -> bool:
    return (
        row.get("schema") == "nfcore.olist-oauth-token/v1"
        and row.get("scope") == list(selected.binding.scope.identity_material)
        and row.get("selection") == selected.configuration_payload()
        and row.get("source") == selected.binding.source_claims()
    )


def _token_bytes(tokens: OlistTokenSet) -> bytes:
    return canonical_erp_json({
        "access": tokens.access_token, "refresh": tokens.refresh_token,
        "access_expires_at": tokens.access_expires_at.isoformat(),
        "refresh_expires_at": tokens.refresh_expires_at.isoformat(),
        "scopes": sorted(tokens.scopes),
    })


def _read_tokens(raw: bytes) -> OlistTokenSet:
    data = decode_olist_object(raw)
    if set(data) != {"access", "refresh", "access_expires_at", "refresh_expires_at", "scopes"}:
        raise OlistReviewRequired("Olist vault token record invalid")
    access, refresh, scopes = data["access"], data["refresh"], data["scopes"]
    if (
        not isinstance(access, str) or not safe_token(access)
        or not isinstance(refresh, str) or not safe_token(refresh)
        or not isinstance(scopes, list) or not scopes
        or not all(isinstance(item, str) for item in scopes)
    ):
        raise OlistReviewRequired("Olist vault token record invalid")
    return OlistTokenSet(
        access, refresh, _instant(data["access_expires_at"]),
        _instant(data["refresh_expires_at"]), frozenset(scopes),
    )


class OlistSandboxOAuthLifecycle:
    def __init__(
        self, authority: OlistSandboxInstallationAuthority,
        uow_factory: FiscalUnitOfWorkFactory, vault: LocalSigningVault,
        transport: OlistOAuthTransport, verifier: OlistAccountVerifier,
        *, runtime_environment: str, enabled: bool = False,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._authority = authority
        self._factory = uow_factory
        self._vault = vault
        self._transport = transport
        self._verifier = verifier
        self._environment = runtime_environment
        self._enabled = enabled is True
        self._clock = clock or (lambda: datetime.now(UTC))

    def _now(self, scope: ExecutionScope) -> datetime:
        now = self._clock()
        if (
            not self._enabled or self._environment not in {"test", "development"}
            or scope.environment is not FiscalEnvironment.HOMOLOGATION or not _aware(now)
        ):
            raise OlistReviewRequired("Olist internal OAuth disabled")
        return now

    def _current(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope, installation_id: str,
    ) -> ErpInstallationSelection:
        selected = self._authority.resolve_active_in_transaction(scope, uow)
        if (
            selected is None or not selected.active
            or selected.binding.installation_id != installation_id
            or selected.binding.provider != OLIST_KEY.provider
            or selected.binding.product != OLIST_KEY.product
            or selected.binding.product_version != OLIST_KEY.product_version
        ):
            raise OlistReviewRequired("Olist active installation unavailable")
        return selected

    def _replace(
        self, uow: FiscalUnitOfWork, selected: ErpInstallationSelection,
        previous: Mapping[str, object] | None, updated: Mapping[str, object],
    ) -> None:
        scope = selected.binding.scope
        key = _key(selected)
        if previous is None:
            fingerprint = hashlib.sha256(canonical_erp_json(updated)).hexdigest()
            if uow.commercial.reserve_configuration_command(scope, key, fingerprint) is not None:
                raise OlistReviewRequired("Olist OAuth reservation conflict")
            uow.commercial.complete_configuration_command(scope, key, updated)
        elif not uow.commercial.replace_configuration_receipt(scope, key, previous, updated):
            raise OlistReviewRequired("Olist OAuth receipt changed")

    def _claim(
        self, selected: ErpInstallationSelection, mode: str, now: datetime,
        expected: Mapping[str, object] | None = None,
    ) -> dict[str, object]:
        scope = selected.binding.scope
        with self._factory() as uow:
            if self._current(uow, scope, selected.binding.installation_id) != selected:
                raise OlistReviewRequired("Olist installation changed before OAuth")
            previous = uow.commercial.configuration_receipt(scope, _key(selected))
            if mode == "refreshing":
                if (
                    previous is None or previous != expected or not _same(previous, selected)
                    or previous.get("status") != "active"
                ):
                    raise OlistReviewRequired("Olist refresh receipt changed")
            elif previous is not None and _same(previous, selected):
                status = previous.get("status")
                # Fresh human authorization may replace the old credential.
                # An unexpired exchange/refresh lease is never superseded.
                if (
                    status in {"exchanging", "refreshing"}
                    and _instant(previous.get("lease_until")) > now
                ):
                    raise OlistReviewRequired("Olist OAuth already in flight")
            version = 1 if previous is None else _version(previous) + 1
            if version > _MAX_REVISION:
                raise OlistReviewRequired("Olist OAuth version exhausted")
            claim: dict[str, object] = {
                "schema": "nfcore.olist-oauth-token/v1",
                "scope": list(scope.identity_material),
                "selection": selected.configuration_payload(),
                "source": selected.binding.source_claims(),
                "version": version, "status": mode,
                "lease_until": (now + _LEASE).isoformat(),
            }
            self._replace(uow, selected, previous, claim)
            uow.commit()
            return claim

    def _assert_claim(
        self, selected: ErpInstallationSelection, claim: Mapping[str, object],
    ) -> None:
        scope = selected.binding.scope
        now = self._now(scope)
        with self._factory() as uow:
            if (
                self._current(uow, scope, selected.binding.installation_id) != selected
                or uow.commercial.configuration_receipt(scope, _key(selected)) != claim
                or _instant(claim.get("lease_until")) <= now
            ):
                raise OlistReviewRequired("Olist OAuth lease or consent changed")

    def _fail(
        self, selected: ErpInstallationSelection, claim: Mapping[str, object],
    ) -> None:
        # If pause or a newer claim won, do not overwrite it or resurrect a token.
        scope = selected.binding.scope
        with self._factory() as uow:
            if self._current(uow, scope, selected.binding.installation_id) != selected:
                return
            if uow.commercial.configuration_receipt(scope, _key(selected)) == claim:
                self._replace(uow, selected, claim, {**claim, "status": "reauth_required"})
                uow.commit()

    def _validate(
        self, selected: ErpInstallationSelection, tokens: OlistTokenSet, now: datetime,
    ) -> None:
        if (
            not isinstance(tokens, OlistTokenSet)
            or not safe_token(tokens.access_token) or not safe_token(tokens.refresh_token)
            or not _aware(tokens.access_expires_at) or not _aware(tokens.refresh_expires_at)
            or not now < tokens.access_expires_at <= now + timedelta(hours=4)
            or not now < tokens.refresh_expires_at <= now + timedelta(days=1)
            or "openid" not in tokens.scopes
        ):
            raise OlistReviewRequired("Olist OAuth token response invalid")
        proof = self._verifier.verify(selected, tokens.access_token)
        binding = selected.binding
        if (
            not isinstance(proof, OlistAccountProof)
            or proof.account_id != binding.external_account_id
            or proof.company_id != binding.external_company_id
            or proof.branch_id != binding.external_branch_id
            or not selected.enabled_operations.issubset(proof.operations)
        ):
            raise OlistReviewRequired("Olist OAuth account or permissions not verified")

    def _publish(
        self, selected: ErpInstallationSelection, claim: Mapping[str, object],
        tokens: OlistTokenSet,
    ) -> None:
        self._assert_claim(selected, claim)
        self._validate(selected, tokens, self._now(selected.binding.scope))
        self._assert_claim(selected, claim)
        reference, scope_secret, provider = _vault_identity(selected, _version(claim))
        self._vault.store(reference, scope_secret, provider, _token_bytes(tokens))
        # A crash after vault write leaves only an unreachable encrypted version.
        # The reserved version cannot be reused; never guess the latest file.
        scope = selected.binding.scope
        with self._factory() as uow:
            if (
                self._current(uow, scope, selected.binding.installation_id) != selected
                or uow.commercial.configuration_receipt(scope, _key(selected)) != claim
                or _instant(claim.get("lease_until")) <= self._now(scope)
            ):
                raise OlistReviewRequired("Olist OAuth publication fenced")
            self._replace(uow, selected, claim, {
                **claim, "status": "active",
                "access_expires_at": tokens.access_expires_at.isoformat(),
                "refresh_expires_at": tokens.refresh_expires_at.isoformat(),
                "lease_until": None,
            })
            uow.commit()

    def _run(
        self, selected: ErpInstallationSelection, claim: Mapping[str, object],
        exchange: Callable[[], OlistTokenSet],
    ) -> None:
        try:
            self._assert_claim(selected, claim)
            self._publish(selected, claim, exchange())
        except Exception:
            try:
                self._fail(selected, claim)
            except Exception:
                # In-flight receipt itself is fail-closed even if storage is down.
                pass
            raise OlistReviewRequired("Olist OAuth requires fresh authorization") from None

    def complete(
        self, scope: ExecutionScope, installation_id: str, state: str, code: str, *,
        session_token: str, csrf_token: str,
    ) -> None:
        self._now(scope)
        if not safe_token(code) or len(code) > 2048:
            raise OlistReviewRequired("Olist OAuth code invalid")
        selected = self._authority.consume_oauth(
            scope, installation_id, state, session_token=session_token, csrf_token=csrf_token,
        )
        now = self._now(scope)
        claim = self._claim(selected, "exchanging", now)
        self._run(selected, claim, lambda: self._transport.exchange(code, now=now))

    def _read(
        self, selected: ErpInstallationSelection, row: Mapping[str, object],
    ) -> OlistTokenSet:
        reference, scope_secret, provider = _vault_identity(selected, _version(row))
        try:
            material = self._vault.read(reference, scope_secret, provider)
            tokens = _read_tokens(material.value)
            if (
                tokens.access_expires_at != _instant(row.get("access_expires_at"))
                or tokens.refresh_expires_at != _instant(row.get("refresh_expires_at"))
                or "openid" not in tokens.scopes
            ):
                raise OlistReviewRequired("Olist vault receipt mismatch")
            return tokens
        except Exception:
            raise OlistReviewRequired("Olist encrypted credential unavailable") from None

    def access_token(
        self, scope: ExecutionScope, installation_id: str, *,
        expected_selection: ErpInstallationSelection | None = None,
    ) -> str:
        """Internal only; never return through a route. Refresh at most once per call."""
        for attempt in range(2):
            now = self._now(scope)
            with self._factory() as uow:
                selected = self._current(uow, scope, installation_id)
                if expected_selection is not None and selected != expected_selection:
                    raise OlistReviewRequired("Olist credential installation changed")
                row = uow.commercial.configuration_receipt(scope, _key(selected))
                if row is None or not _same(row, selected) or row.get("status") != "active":
                    raise OlistReviewRequired("Olist OAuth authorization unavailable")
            tokens = self._read(selected, row)
            if tokens.access_expires_at > now + _MARGIN:
                with self._factory() as uow:
                    if (
                        self._current(uow, scope, installation_id) != selected
                        or uow.commercial.configuration_receipt(scope, _key(selected)) != row
                        or tokens.access_expires_at <= self._now(scope)
                    ):
                        raise OlistReviewRequired("Olist OAuth credential changed")
                return tokens.access_token
            if attempt or tokens.refresh_expires_at <= now + _MARGIN:
                raise OlistReviewRequired("Olist OAuth requires fresh authorization")
            claim = self._claim(selected, "refreshing", now, expected=row)
            self._run(
                selected, claim,
                partial(self._transport.refresh, tokens.refresh_token, now=now),
            )
        raise OlistReviewRequired("Olist OAuth unavailable")
