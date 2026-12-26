"""Explicit GSM composition and platform-only metadata administration.

No environment credential discovery or cloud provisioning occurs here. Callers supply
an approved workload reader; the existing vault/resolver/Worker retain their authority.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, cast
from uuid import uuid4

from kordena_fiscal.control_plane.models import ControlPlaneAuditAction, ControlPlaneAuditEvent
from kordena_fiscal.domain import ExecutionScope
from kordena_fiscal.persistence.ports import (
    ControlPlaneStore,
    FiscalUnitOfWorkFactory,
    SecretBindingStore,
)
from kordena_fiscal.persistence.sqlite_control_plane import SqliteControlPlaneStore
from kordena_fiscal.persistence.sqlite_secret_binding import SqliteSecretBindingStore
from kordena_fiscal.security.human_identity import AuthenticatedHuman
from kordena_fiscal.security.s2s import WebhookSecurity
from kordena_fiscal.security.secret_binding import SecretBinding
from kordena_fiscal.security.secrets import (
    SecretAuditSink,
    SecretReference,
    SecretResolutionError,
    SecretResolver,
    SecretScope,
)
from kordena_fiscal.vault.external import ExternalFiscalSecretVault, SecretAccessAuditSink
from kordena_fiscal.vault.google_secret_manager import (
    DurableGsmReader,
    GoogleFiscalSecretClient,
    GoogleSignatureSecretBackend,
)

from .worker_composition import WorkerWebhookDependencies


class SecretBindingAdministration:
    """Internal metadata command; cloud-resource administration is platform-only."""

    def __init__(
        self, uow_factory: FiscalUnitOfWorkFactory, *, clock: Callable[[], datetime] | None = None
    ) -> None:
        self._uow = uow_factory
        self._clock = clock or (lambda: datetime.now(UTC))

    def current_binding(self, reference_id: str) -> SecretBinding | None:
        """Read existing metadata for governed optimistic revision reconciliation."""
        with self._uow() as uow:
            return uow.secret_bindings.get(reference_id)

    def active_certificate_for_scope(
        self, *, tenant_id: str, unit_id: str, fiscal_environment: str
    ) -> SecretBinding | None:
        """Governed query: which certificate reference, if any, is on file for a scope.

        Returns metadata only (reference_id, expiry, state); no private key or
        password material. Used to drive certificate-registration UX (has this
        company already registered a certificate for this environment, and is it
        expired/expiring) without requiring the caller to already know a
        reference_id. More than one active row for the same scope indicates a
        registration-discipline violation upstream and is rejected, not guessed at.
        """
        with self._uow() as uow:
            matches = uow.secret_bindings.list_active_certificates(
                tenant_id=tenant_id, unit_id=unit_id, fiscal_environment=fiscal_environment
            )
        if len(matches) > 1:
            raise SecretResolutionError(
                "more than one active certificate binding for the same scope"
            )
        return matches[0] if matches else None

    def _write_binding(
        self,
        *,
        secret_bindings: SecretBindingStore,
        control_plane: ControlPlaneStore,
        actor: AuthenticatedHuman,
        binding: SecretBinding,
        expected_revision: int,
        correlation_id: str,
        now: datetime,
    ) -> None:
        if (
            not isinstance(actor, AuthenticatedHuman)
            or not actor.account.enabled
            or not actor.account.is_platform_admin
            or actor.expires_at <= now
        ):
            raise SecretResolutionError("platform administrator required for cloud binding")
        previous = secret_bindings.get(binding.reference_id)
        if previous == binding:
            return  # Exact replay: previous command and its audit are already committed.
        if previous is not None:
            # The reference identity cannot be re-used to change tenant/purpose/workload.
            fixed = (
                "tenant_id",
                "unit_id",
                "purpose",
                "runtime_environment",
                "fiscal_environment",
                "provider_id",
                "workload_id",
                "kind",
            )
            if any(getattr(previous, x) != getattr(binding, x) for x in fixed):
                raise SecretResolutionError("binding identity cannot change scope")
        secret_bindings.put(binding, expected_revision=expected_revision)
        control_plane.append_audit(
            ControlPlaneAuditEvent(
                event_id=uuid4().hex,
                occurred_at=now,
                actor_id=actor.account.account_id,
                action=ControlPlaneAuditAction.SECRET_REFERENCE_BOUND,
                target_type="external_secret_binding",
                target_id=binding.reference_id,
                correlation_id=correlation_id,
                tenant_id=binding.tenant_id,
                unit_id=binding.unit_id,
            )
        )

    def put_in_connection(
        self,
        connection: Any,
        *,
        actor: AuthenticatedHuman,
        binding: SecretBinding,
        expected_revision: int,
        correlation_id: str,
        now: datetime | None = None,
    ) -> None:
        """Write secret binding and audit on an open transaction without committing."""
        db_conn = cast(sqlite3.Connection, connection)
        self._write_binding(
            secret_bindings=SqliteSecretBindingStore(db_conn),
            control_plane=SqliteControlPlaneStore(db_conn),
            actor=actor,
            binding=binding,
            expected_revision=expected_revision,
            correlation_id=correlation_id,
            now=self._clock() if now is None else now,
        )

    def put(
        self,
        *,
        actor: AuthenticatedHuman,
        binding: SecretBinding,
        expected_revision: int,
        correlation_id: str,
    ) -> None:
        now = self._clock()
        if (
            not isinstance(actor, AuthenticatedHuman)
            or not actor.account.enabled
            or not actor.account.is_platform_admin
            or actor.expires_at <= now
        ):
            raise SecretResolutionError("platform administrator required for cloud binding")
        with self._uow() as uow:
            self._write_binding(
                secret_bindings=uow.secret_bindings,
                control_plane=uow.control_plane,
                actor=actor,
                binding=binding,
                expected_revision=expected_revision,
                correlation_id=correlation_id,
                now=now,
            )
            uow.commit()


@dataclass(frozen=True, slots=True)
class GsmSecretComposition:
    fiscal_vault: ExternalFiscalSecretVault
    signature_resolver: SecretResolver


def build_gsm_secret_composition(
    *,
    reader: DurableGsmReader,
    signature_provider_id: str,
    fiscal_audit: SecretAccessAuditSink,
    signature_audit: SecretAuditSink,
    clock: Callable[[], datetime] | None = None,
) -> GsmSecretComposition:
    return GsmSecretComposition(
        ExternalFiscalSecretVault(client=GoogleFiscalSecretClient(reader), audit=fiscal_audit),
        SecretResolver(
            GoogleSignatureSecretBackend(reader, provider_id=signature_provider_id),
            environment=reader.environment,
            audit_sink=signature_audit,
            clock=clock,
        ),
    )


class _GsmWebhookKeys:
    def __init__(
        self, resolver: SecretResolver, reference: SecretReference, scope: SecretScope
    ) -> None:
        self._resolver = resolver
        self._reference = reference
        self._scope = scope

    def resolve(self, key_id: str) -> bytes | None:
        if key_id != self._reference.reference_id:
            raise SecretResolutionError("webhook signing reference mismatch")
        with self._resolver.resolve(self._reference, scope=self._scope) as material:
            return material.reveal()


class _ScopedGsmWebhookSecurity(WebhookSecurity):
    def __init__(
        self, resolver: SecretResolver, reference: SecretReference, scope: SecretScope
    ) -> None:
        super().__init__(
            key_resolver=_GsmWebhookKeys(resolver, reference, scope),
            signing_key_id=reference.reference_id,
        )
        self._scope = scope

    def assert_dispatch_scope(self, scope: ExecutionScope) -> None:
        if scope.tenant_id != self._scope.tenant_id or scope.unit_id != self._scope.unit_id:
            raise SecretResolutionError("worker secret dispatch scope mismatch")


def build_gsm_worker_webhook_dependencies(
    *, resolver: SecretResolver, reference: SecretReference, scope: SecretScope, destination_id: str
) -> WorkerWebhookDependencies:
    """Same worker registry; one explicitly scoped signing dependency, no key cache.

    This factory alone does not install a Railway bootstrap or certify a multi-tenant
    signing registry. Unsupported scopes fail before secret access/delivery.
    """
    return WorkerWebhookDependencies(
        security=_ScopedGsmWebhookSecurity(resolver, reference, scope),
        destination_id=destination_id,
    )
