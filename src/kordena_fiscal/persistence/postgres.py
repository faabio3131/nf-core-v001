"""PostgreSQL production persistence for FM NFCORE.

The fiscal domain remains host-neutral. This module supplies a PostgreSQL-backed
unit-of-work and durable human identity stores while reusing the already-certified
repository semantics of the SQLite reference adapters through a deliberately small
DB-API compatibility boundary.

Only SQL placeholder syntax and driver exceptions are adapted here; fiscal rules,
idempotency semantics, archive behavior, control-plane rules and commercial
configuration remain in the certified repository implementations.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from datetime import datetime
from types import TracebackType
from typing import Any, TypeVar, cast
from uuid import uuid4

from psycopg import Connection, Cursor, IntegrityError, sql
from psycopg.errors import LockNotAvailable, UndefinedTable
from psycopg_pool import ConnectionPool

from kordena_fiscal.contingency import FiscalOutboxEnqueueResult, FiscalOutboxEntry
from kordena_fiscal.control_plane.models import ControlPlaneAuditAction, ControlPlaneAuditEvent
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalValidationError,
    HostScope,
)
from kordena_fiscal.events import FiscalInboxEntry, FiscalInboxReceiveResult
from kordena_fiscal.issuance.nfe_nfse import NfseCanonicalDocument
from kordena_fiscal.lifecycle import IdempotencyKey, IdempotencyReservation
from kordena_fiscal.numbering import (
    FiscalNumberReservation,
    FiscalSequenceKey,
    FiscalSequencePolicy,
)
from kordena_fiscal.numbering.dps import DpsNumberReservation
from kordena_fiscal.security.human_administration import (
    HumanAdministrationConflictError,
    HumanAdministrationNotFoundError,
)
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    PortalRole,
    WebSessionRecord,
)
from kordena_fiscal.security.human_recovery import PasswordResetRecord
from kordena_fiscal.tenant_access import TenantAccessError, current_access, system_access

from .bling_installation_schema import (
    BLING_INSTALLATION_NAME,
    BLING_INSTALLATION_SCHEMA,
    BLING_INSTALLATION_VERSION,
)
from .bling_worker_policy_schema import (
    BLING_WORKER_POLICY_NAME,
    BLING_WORKER_POLICY_SCHEMA,
    BLING_WORKER_POLICY_VERSION,
)
from .cognitive_quota_schema import (
    COGNITIVE_QUOTA_NAME,
    COGNITIVE_QUOTA_SCHEMA,
    COGNITIVE_QUOTA_VERSION,
)
from .command_commercial_schema import (
    COMMAND_COMMERCIAL_NAME,
    COMMAND_COMMERCIAL_SCHEMA,
    COMMAND_COMMERCIAL_VERSION,
)
from .commercial_access import CommercialAccessGuard
from .commercial_period_schema import (
    COMMERCIAL_PERIOD_NAME,
    COMMERCIAL_PERIOD_SCHEMA,
    COMMERCIAL_PERIOD_VERSION,
)
from .commercial_release import PostgresCommercialReleaseRepository
from .customer_configuration_schema import (
    CUSTOMER_CONFIGURATION_NAME,
    CUSTOMER_CONFIGURATION_SCHEMA,
    CUSTOMER_CONFIGURATION_VERSION,
)
from .economy_schema import (
    ECONOMY_INDEXES,
    ECONOMY_NAME,
    ECONOMY_SCHEMA,
    ECONOMY_VERSION,
    TABLES,
    is_scope_predicate,
)
from .economy_store import EconomyStore
from .fiscal_production_grant_schema import (
    FISCAL_PRODUCTION_GRANTS_FLAG,
    FISCAL_PRODUCTION_GRANTS_NAME,
    FISCAL_PRODUCTION_GRANTS_SCHEMA,
    FISCAL_PRODUCTION_GRANTS_VERSION,
    SYSTEM_ONLY_TABLES,
)
from .fiscal_production_grants import FiscalProductionGrantStore
from .fiscal_scope_schema import FISCAL_SCOPE_NAME, FISCAL_SCOPE_SCHEMA, FISCAL_SCOPE_VERSION
from .human_mfa_schema import (
    HUMAN_MFA_NAME,
    HUMAN_MFA_SCHEMA,
    HUMAN_MFA_VERSION,
    PostgresHumanMfaStore,
)
from .iron_a1_delegation import (
    A1_DELEGATION_CATALOG_SQL,
    A1_DELEGATION_NAME,
    A1_DELEGATION_PRE_RENAME_CATALOG_SQL,
    A1_DELEGATION_RENAME_NAME,
    A1_DELEGATION_RENAME_SCHEMA,
    A1_DELEGATION_RENAME_VERSION,
    A1_DELEGATION_SCHEMA,
    A1_DELEGATION_VERSION,
)
from .nfse_dps_numbering_schema import (
    NFSE_DPS_NUMBERING_NAME,
    NFSE_DPS_NUMBERING_SCHEMA,
    NFSE_DPS_NUMBERING_VERSION,
)
from .ports import PersistenceStateError
from .pricing_catalog import PostgresPricingCatalogRepository
from .public_trial_rate_schema import (
    PUBLIC_TRIAL_RATE_NAME,
    PUBLIC_TRIAL_RATE_SCHEMA,
    PUBLIC_TRIAL_RATE_VERSION,
)
from .recovery_authority_schema import (
    RECOVERY_AUTHORITY_BODY,
    RECOVERY_AUTHORITY_CHECK_SQL,
    RECOVERY_AUTHORITY_CONFLICT,
    RECOVERY_AUTHORITY_NAME,
    RECOVERY_AUTHORITY_SCHEMA,
    RECOVERY_AUTHORITY_TABLES,
    RECOVERY_AUTHORITY_VERSION,
)
from .secret_binding_schema import (
    SECRET_BINDING_NAME,
    SECRET_BINDING_SCHEMA,
    SECRET_BINDING_VERSION,
)
from .sqlite import _MIGRATIONS
from .sqlite_commercial import SqliteCommercialConfigurationStore
from .sqlite_control_plane import SqliteControlPlaneStore
from .sqlite_core import (
    SqliteBindingRepository,
    SqliteFiscalSequenceStore,
    SqliteLifecycleRepository,
)
from .sqlite_delivery import SqliteFiscalDeliveryAuditStore, SqliteFiscalOutboxOrderingStore
from .sqlite_dps import DpsCounterFloorResult, SqliteDpsNumberingStore
from .sqlite_idempotency import SqliteIdempotencyStore
from .sqlite_inbox import SqliteFiscalInboxStore
from .sqlite_outbox_archive import SqliteFiscalArchiveStore, SqliteFiscalOutboxStore
from .sqlite_reconciliation import SqliteReconciliationRepository
from .sqlite_secret_binding import SqliteSecretBindingStore
from .tenant_rls_schema import (
    A1_DELEGATION_TABLES,
    ALL_TENANT_TABLES,
    TENANT_POLICY,
    TENANT_RLS_A1_DELEGATION_SCHEMA,
    TENANT_RLS_BLING_SCHEMA,
    TENANT_RLS_MFA_SCHEMA,
    TENANT_RLS_NAME,
    TENANT_RLS_SCHEMA,
    TENANT_RLS_VERSION,
    TENANT_SETTING,
)

SYSTEM_POLICY = "system_access"

_T = TypeVar("_T")


class _CursorCompat:
    """Small cursor facade exposing the subset used by certified repositories."""

    def __init__(self, cursor: Cursor[Any]) -> None:
        self._cursor = cursor

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def fetchone(self) -> tuple[object, ...] | None:
        row = self._cursor.fetchone()
        return None if row is None else cast(tuple[object, ...], row)

    def fetchall(self) -> list[tuple[object, ...]]:
        return [cast(tuple[object, ...], row) for row in self._cursor.fetchall()]


class _PostgresCompatConnection:
    """Translate qmark parameters and integrity errors for reference adapters."""

    def __init__(self, connection: Connection[Any]) -> None:
        self._connection = connection

    @staticmethod
    def _sql(statement: str) -> str:
        # Certified repository SQL never embeds literal question marks.
        return statement.replace("?", "%s")

    def execute(
        self,
        statement: str,
        parameters: Sequence[object] = (),
    ) -> _CursorCompat:
        try:
            cursor = self._connection.execute(self._sql(statement), tuple(parameters))
        except LockNotAvailable as exc:
            if exc.diag.message_primary == RECOVERY_AUTHORITY_CONFLICT:
                raise FiscalValidationError(RECOVERY_AUTHORITY_CONFLICT) from exc
            raise
        except IntegrityError as exc:
            # Reference adapters already map sqlite3.IntegrityError to domain conflicts.
            raise sqlite3.IntegrityError(str(exc)) from exc
        return _CursorCompat(cursor)

    def commit(self) -> None:
        self._connection.commit()

    def rollback(self) -> None:
        self._connection.rollback()


def _advisory_lock(connection: sqlite3.Connection, material: str) -> None:
    compat = cast(_PostgresCompatConnection, connection)
    compat.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(?, 0))",
        (material,),
    )


class PostgresIdempotencyStore(SqliteIdempotencyStore):
    """Idempotency store serialized per key across concurrent PostgreSQL workers."""

    def reserve(
        self,
        key: IdempotencyKey,
        request_fingerprint: str,
        document_id: str,
    ) -> IdempotencyReservation:
        if isinstance(key, IdempotencyKey):
            _advisory_lock(self._connection, f"idempotency:{key.value}")
        return super().reserve(key, request_fingerprint, document_id)


class PostgresFiscalSequenceStore(SqliteFiscalSequenceStore):
    """Sequence store with a transaction-scoped advisory lock per fiscal sequence."""

    def reserve_next(
        self,
        key: FiscalSequenceKey,
        policy: FiscalSequencePolicy,
    ) -> FiscalNumberReservation:
        if isinstance(key, FiscalSequenceKey):
            _advisory_lock(self._connection, f"sequence:{self.authority_lock_material(key)}")
        return super().reserve_next(key, policy)


class PostgresDpsNumberingStore(SqliteDpsNumberingStore):
    """Serialize legal-issuer counters and document replay across workers."""

    def reserve(
        self, document: NfseCanonicalDocument, *, input_fingerprint: str,
    ) -> DpsNumberReservation:
        if isinstance(document, NfseCanonicalDocument):
            scope = document.scope
            issuer = document.issuer
            # Lock document first and issuer second, a stable order for all workers.
            _advisory_lock(
                self._connection,
                "dps-document:"
                f"{scope.host_namespace}|{scope.tenant_id}|{scope.unit_id}|"
                f"{scope.environment.value}|{document.document_id}",
            )
            _advisory_lock(
                self._connection,
                "dps-issuer:"
                f"{scope.host_namespace}|{issuer.cnpj.value}|"
                f"{issuer.address.jurisdiction.municipality_ibge_code}|"
                f"{scope.environment.value}|{document.dps_series}",
            )
        return super().reserve(document, input_fingerprint=input_fingerprint)

    def raise_floor(
        self, *, scope: ExecutionScope, issuer_cnpj: str, municipality_ibge: str,
        series: int, last_used_number: int,
    ) -> DpsCounterFloorResult:
        # Same issuer lock material as reserve(): a floor raise and a concurrent
        # reservation for that legal sequence are strictly serialized.
        _advisory_lock(
            self._connection,
            "dps-issuer:"
            f"{scope.host_namespace}|{issuer_cnpj}|{municipality_ibge}|"
            f"{scope.environment.value}|{series}",
        )
        return super().raise_floor(
            scope=scope, issuer_cnpj=issuer_cnpj, municipality_ibge=municipality_ibge,
            series=series, last_used_number=last_used_number,
        )


class PostgresFiscalInboxStore(SqliteFiscalInboxStore):
    """Inbox store that turns concurrent duplicate receives into deterministic replay."""

    def receive(self, entry: FiscalInboxEntry) -> FiscalInboxReceiveResult:
        if isinstance(entry, FiscalInboxEntry):
            _advisory_lock(self._connection, f"inbox:{entry.entry_id}")
        return super().receive(entry)


class PostgresFiscalOutboxStore(SqliteFiscalOutboxStore):
    """Outbox enqueue serialized per deterministic entry identity."""

    def enqueue(self, entry: FiscalOutboxEntry) -> FiscalOutboxEnqueueResult:
        if isinstance(entry, FiscalOutboxEntry):
            _advisory_lock(self._connection, f"outbox:{entry.entry_id}")
        return super().enqueue(entry)


class PostgresFiscalUnitOfWork:
    """One PostgreSQL transaction spanning the complete fiscal persistence surface."""

    def __init__(self, database: PostgresFiscalDatabase) -> None:
        self._database = database
        self._pool_context: Any | None = None
        self._raw_connection: Connection[Any] | None = None
        self._committed = False
        self._idempotency: PostgresIdempotencyStore | None = None
        self._sequences: PostgresFiscalSequenceStore | None = None
        self._dps_sequences: PostgresDpsNumberingStore | None = None
        self._inbox: PostgresFiscalInboxStore | None = None
        self._outbox: PostgresFiscalOutboxStore | None = None
        self._outbox_ordering: SqliteFiscalOutboxOrderingStore | None = None
        self._delivery_audit: SqliteFiscalDeliveryAuditStore | None = None
        self._archive: SqliteFiscalArchiveStore | None = None
        self._bindings: SqliteBindingRepository | None = None
        self._lifecycle: SqliteLifecycleRepository | None = None
        self._commercial_access: CommercialAccessGuard | None = None
        self._reconciliations: SqliteReconciliationRepository | None = None
        self._control_plane: SqliteControlPlaneStore | None = None
        self._commercial: SqliteCommercialConfigurationStore | None = None
        self._secret_bindings: SqliteSecretBindingStore | None = None

    def __enter__(self) -> PostgresFiscalUnitOfWork:
        if self._raw_connection is not None:
            raise PersistenceStateError("unit of work cannot be entered twice")
        pool_context = self._database._pool.connection()
        raw = pool_context.__enter__()
        compat = _PostgresCompatConnection(raw)
        sqlite_compat = cast(sqlite3.Connection, compat)
        self._pool_context = pool_context
        self._raw_connection = raw
        self._committed = False
        self._idempotency = PostgresIdempotencyStore(sqlite_compat)
        self._sequences = PostgresFiscalSequenceStore(sqlite_compat)
        self._dps_sequences = PostgresDpsNumberingStore(sqlite_compat)
        self._inbox = PostgresFiscalInboxStore(sqlite_compat)
        self._outbox = PostgresFiscalOutboxStore(sqlite_compat)
        self._outbox_ordering = SqliteFiscalOutboxOrderingStore(sqlite_compat)
        self._delivery_audit = SqliteFiscalDeliveryAuditStore(sqlite_compat)
        self._archive = SqliteFiscalArchiveStore(sqlite_compat)
        self._bindings = SqliteBindingRepository(sqlite_compat)
        commercial_guard = CommercialAccessGuard(sqlite_compat)
        self._commercial_access = commercial_guard
        self._lifecycle = SqliteLifecycleRepository(
            sqlite_compat, commercial_guard=commercial_guard,
        )
        self._reconciliations = SqliteReconciliationRepository(sqlite_compat)
        self._control_plane = SqliteControlPlaneStore(
            sqlite_compat, commercial_guard=commercial_guard,
        )
        self._commercial = SqliteCommercialConfigurationStore(sqlite_compat)
        self._secret_bindings = SqliteSecretBindingStore(sqlite_compat)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        raw = self._raw_connection
        pool_context = self._pool_context
        if raw is None or pool_context is None:
            return
        try:
            if exc_type is not None or not self._committed:
                raw.rollback()
        finally:
            self._raw_connection = None
            self._pool_context = None
            pool_context.__exit__(exc_type, exc, traceback)

    @staticmethod
    def _require(value: _T | None, name: str) -> _T:
        if value is None:
            raise PersistenceStateError(f"unit of work {name} repository is not active")
        return value

    @property
    def idempotency(self) -> PostgresIdempotencyStore:
        return self._require(self._idempotency, "idempotency")

    @property
    def sequences(self) -> PostgresFiscalSequenceStore:
        return self._require(self._sequences, "sequences")

    @property
    def dps_sequences(self) -> PostgresDpsNumberingStore:
        return self._require(self._dps_sequences, "dps_sequences")

    @property
    def inbox(self) -> PostgresFiscalInboxStore:
        return self._require(self._inbox, "inbox")

    @property
    def outbox(self) -> PostgresFiscalOutboxStore:
        return self._require(self._outbox, "outbox")

    @property
    def outbox_ordering(self) -> SqliteFiscalOutboxOrderingStore:
        return self._require(self._outbox_ordering, "outbox_ordering")

    @property
    def delivery_audit(self) -> SqliteFiscalDeliveryAuditStore:
        return self._require(self._delivery_audit, "delivery_audit")

    @property
    def archive(self) -> SqliteFiscalArchiveStore:
        return self._require(self._archive, "archive")

    @property
    def bindings(self) -> SqliteBindingRepository:
        return self._require(self._bindings, "bindings")

    @property
    def lifecycle(self) -> SqliteLifecycleRepository:
        return self._require(self._lifecycle, "lifecycle")

    @property
    def commercial_access(self) -> CommercialAccessGuard:
        """Commercial plan guard bound to this transaction (read model + checks)."""
        return self._require(self._commercial_access, "commercial access")

    @property
    def reconciliations(self) -> SqliteReconciliationRepository:
        return self._require(self._reconciliations, "reconciliations")

    @property
    def control_plane(self) -> SqliteControlPlaneStore:
        return self._require(self._control_plane, "control_plane")

    @property
    def commercial(self) -> SqliteCommercialConfigurationStore:
        return self._require(self._commercial, "commercial")

    @property
    def secret_bindings(self) -> SqliteSecretBindingStore:
        return self._require(self._secret_bindings, "secret_bindings")

    def lock_service_preparation_authority(
        self, scope: ExecutionScope, host: HostScope, module_id: str | None,
    ) -> None:
        # Lock actual authoritative rows, not an advisory key that writers
        # might bypass. Profile succession updates the current row; catalog
        # review heads are locked separately by the registry's existing CAS.
        raw = self._raw_connection
        if raw is None or self._committed:
            raise PersistenceStateError("service preparation requires an active transaction")
        for query, args in (
            (
                "SELECT tenant_id FROM fm_control_plane_organizations "
                "WHERE tenant_id = %s FOR SHARE",
                (scope.tenant_id,),
            ),
            (
                "SELECT unit_id FROM fm_control_plane_units "
                "WHERE tenant_id = %s AND unit_id = %s FOR SHARE",
                (scope.tenant_id, scope.unit_id),
            ),
            (
                "SELECT binding_id FROM fm_fiscal_bindings "
                "WHERE host_namespace = %s AND external_tenant_id = %s "
                "AND external_unit_id = %s FOR SHARE",
                (host.namespace.value, host.tenant_id, host.unit_id),
            ),
            (
                "SELECT profile_id FROM fm_control_plane_fiscal_profiles "
                "WHERE host_namespace = %s AND tenant_id = %s AND unit_id = %s "
                "AND environment = %s ORDER BY profile_id, version FOR SHARE",
                (host.namespace.value, scope.tenant_id, scope.unit_id, scope.environment.value),
            ),
            (
                "SELECT module_id FROM fm_commercial_unit_modules "
                "WHERE tenant_id = %s AND unit_id = %s AND environment = %s "
                "AND module_id = %s FOR SHARE",
                (scope.tenant_id, scope.unit_id, scope.environment.value, module_id),
            ),
        ):
            if module_id is None and query.startswith("SELECT module_id "):
                continue
            if not raw.execute(query, args).fetchall():
                raise PersistenceStateError("scoped service preparation authority unavailable")

    def lock_configuration_command(self, scope: ExecutionScope, command_key: str) -> None:
        raw = self._raw_connection
        if raw is None or self._committed:
            raise PersistenceStateError("configuration lock requires an active transaction")
        row = raw.execute(
            "SELECT command_key FROM fm_configuration_commands "
            "WHERE tenant_id = %s AND unit_id = %s AND environment = %s "
            "AND command_key = %s FOR UPDATE",
            (scope.tenant_id, scope.unit_id, scope.environment.value, command_key),
        ).fetchone()
        if row is None:
            raise PersistenceStateError("historical configuration command unavailable")

    def lock_provider_binding(
        self, scope: ExecutionScope, document_kind: FiscalDocumentKind,
        jurisdiction: BrazilianJurisdiction, operation: str,
    ) -> None:
        raw = self._raw_connection
        if raw is None or self._committed:
            raise PersistenceStateError("provider binding requires an active transaction")
        row = raw.execute(
            "SELECT binding_id FROM fm_commercial_provider_bindings "
            "WHERE tenant_id = %s AND unit_id = %s AND environment = %s "
            "AND document_kind = %s AND state_code = %s "
            "AND municipality_ibge_code = %s AND operation = %s FOR SHARE",
            (
                scope.tenant_id, scope.unit_id, scope.environment.value,
                document_kind.value, jurisdiction.state_code,
                jurisdiction.municipality_ibge_code or "", operation,
            ),
        ).fetchone()
        if row is None:
            raise PersistenceStateError("exact fiscal provider binding unavailable")

    def lock_service_preparation_provider(
        self, scope: ExecutionScope, jurisdiction: BrazilianJurisdiction,
    ) -> None:
        self.lock_provider_binding(scope, FiscalDocumentKind.NFSE, jurisdiction, "authorize")

    def commit(self) -> None:
        if self._raw_connection is None:
            raise PersistenceStateError("unit of work is not active")
        self._raw_connection.commit()
        self._committed = True

    def rollback(self) -> None:
        if self._raw_connection is None:
            raise PersistenceStateError("unit of work is not active")
        self._raw_connection.rollback()
        self._committed = False


_HUMAN_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS fm_human_accounts (
        account_id TEXT PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        tenant_id TEXT NOT NULL,
        role TEXT NOT NULL,
        unit_ids_json TEXT,
        enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
        session_epoch INTEGER NOT NULL CHECK (session_epoch >= 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS fm_human_accounts_tenant_idx ON fm_human_accounts (tenant_id)",
    """
    CREATE TABLE IF NOT EXISTS fm_web_sessions (
        session_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL,
        session_token_sha256 TEXT NOT NULL UNIQUE,
        csrf_token_sha256 TEXT NOT NULL,
        session_epoch INTEGER NOT NULL CHECK (session_epoch >= 0),
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        revoked INTEGER NOT NULL CHECK (revoked IN (0, 1)),
        FOREIGN KEY (account_id) REFERENCES fm_human_accounts(account_id)
    )
    """,
    ("CREATE INDEX IF NOT EXISTS fm_web_sessions_account_idx ON fm_web_sessions (account_id)"),
    (
        "CREATE INDEX IF NOT EXISTS fm_web_sessions_expiry_idx "
        "ON fm_web_sessions (expires_at, revoked)"
    ),
    """
    CREATE TABLE IF NOT EXISTS fm_password_resets (
        reset_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL,
        token_sha256 TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        used INTEGER NOT NULL CHECK (used IN (0, 1)),
        FOREIGN KEY (account_id) REFERENCES fm_human_accounts(account_id)
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_password_resets_account_idx "
        "ON fm_password_resets (account_id)"
    ),
    (
        "CREATE INDEX IF NOT EXISTS fm_password_resets_expiry_idx "
        "ON fm_password_resets (expires_at, used)"
    ),
)
_PRICING_SCHEMA = (
    """
    ALTER TABLE fm_human_accounts
    ADD COLUMN IF NOT EXISTS platform_admin INTEGER NOT NULL DEFAULT 0
    CHECK (platform_admin IN (0, 1))
    """,
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_pricing_catalog_versions (
        version INTEGER PRIMARY KEY CHECK (version >= 1),
        configuration_id TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        correlation_id TEXT NOT NULL,
        published_at TEXT NOT NULL
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_pricing_catalog_published_idx "
        "ON fm_commercial_pricing_catalog_versions (published_at DESC)"
    ),
)
_COMMERCIAL_RELEASE_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_release_versions (
        version INTEGER PRIMARY KEY CHECK (version >= 1),
        status TEXT NOT NULL,
        public_message TEXT,
        human_decision_reference TEXT,
        actor_id TEXT NOT NULL,
        correlation_id TEXT NOT NULL,
        published_at TEXT NOT NULL
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_release_published_idx "
        "ON fm_commercial_release_versions (published_at DESC)"
    ),
)

_COMMERCIAL_FULFILLMENT_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_event_receipts (
        provider_id TEXT NOT NULL,
        event_id TEXT NOT NULL,
        event_type TEXT NOT NULL,
        external_order_id TEXT NOT NULL,
        purchase_id TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        received_at TEXT NOT NULL,
        PRIMARY KEY (provider_id, event_id)
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_event_purchase_idx "
        "ON fm_commercial_event_receipts (purchase_id, occurred_at)"
    ),
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_purchases (
        purchase_id TEXT PRIMARY KEY,
        provider_id TEXT NOT NULL,
        external_order_id TEXT NOT NULL,
        plan_id TEXT NOT NULL,
        state TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        last_event_at TEXT NOT NULL,
        last_event_id TEXT NOT NULL,
        price_id TEXT,
        external_subscription_id TEXT,
        external_customer_id TEXT,
        buyer_email TEXT,
        tenant_id TEXT,
        account_id TEXT,
        UNIQUE (provider_id, external_order_id)
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_purchases_state_idx "
        "ON fm_commercial_purchases (state, updated_at, purchase_id)"
    ),
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_purchases_tenant_idx "
        "ON fm_commercial_purchases (tenant_id, updated_at, purchase_id)"
    ),
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_subscriptions (
        subscription_id TEXT PRIMARY KEY,
        purchase_id TEXT NOT NULL UNIQUE,
        tenant_id TEXT NOT NULL,
        plan_id TEXT NOT NULL,
        entitlement_ids_json TEXT NOT NULL,
        quotas_json TEXT NOT NULL,
        status TEXT NOT NULL,
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        usage_json TEXT NOT NULL,
        provider_id TEXT NOT NULL,
        external_subscription_id TEXT,
        last_event_id TEXT NOT NULL,
        last_event_at TEXT NOT NULL,
        UNIQUE (provider_id, external_subscription_id),
        FOREIGN KEY (purchase_id) REFERENCES fm_commercial_purchases(purchase_id),
        FOREIGN KEY (tenant_id) REFERENCES fm_control_plane_organizations(tenant_id)
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_subscriptions_tenant_idx "
        "ON fm_commercial_subscriptions (tenant_id, status, last_event_at)"
    ),
)

_COMMERCIAL_CLAIM_SCHEMA = (
    """
    ALTER TABLE fm_commercial_purchases
    ADD COLUMN IF NOT EXISTS legal_name TEXT
    """,
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_claims (
        claim_id TEXT PRIMARY KEY,
        purchase_id TEXT NOT NULL UNIQUE,
        token_sha256 TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        used_at TEXT,
        FOREIGN KEY (purchase_id) REFERENCES fm_commercial_purchases(purchase_id)
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_claims_expiry_idx "
        "ON fm_commercial_claims (expires_at, used_at)"
    ),
)


_COMMERCIAL_ACQUISITION_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS fm_commercial_acquisitions (
        acquisition_id TEXT PRIMARY KEY,
        idempotency_sha256 TEXT NOT NULL UNIQUE,
        request_sha256 TEXT NOT NULL,
        provider_id TEXT NOT NULL,
        plan_id TEXT NOT NULL,
        price_id TEXT NOT NULL,
        buyer_email TEXT NOT NULL,
        legal_name TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        linked_purchase_id TEXT UNIQUE,
        FOREIGN KEY (linked_purchase_id) REFERENCES fm_commercial_purchases(purchase_id)
    )
    """,
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_acquisitions_expiry_idx "
        "ON fm_commercial_acquisitions (expires_at, linked_purchase_id)"
    ),
    (
        "CREATE INDEX IF NOT EXISTS fm_commercial_acquisitions_provider_idx "
        "ON fm_commercial_acquisitions (provider_id, plan_id, price_id)"
    ),
)

_COMMERCIAL_LIFECYCLE_SCHEMA = (
    """
    ALTER TABLE fm_commercial_purchases
    ADD COLUMN IF NOT EXISTS billing_status TEXT
    """,
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS fm_commercial_purchases_subscription_idx "
        "ON fm_commercial_purchases (provider_id, external_subscription_id) "
        "WHERE external_subscription_id IS NOT NULL"
    ),
)


_SCHEMA_OWNER: ContextVar[bool] = ContextVar("nfcore_schema_owner", default=False)
_ACCESS_SETTINGS = (TENANT_SETTING, "app.system_purpose")


@contextmanager
def schema_maintenance() -> Iterator[None]:
    """Governed schema tooling (migration_guard, tests) acts as the schema owner.

    Never entered by a running service: requests and workers always act for a
    tenant or a named system purpose. With FORCE RLS the owner itself reads no
    tenant rows unless it bypasses RLS, so this is a DDL path, not a data path.
    """
    token = _SCHEMA_OWNER.set(True)
    try:
        yield
    finally:
        _SCHEMA_OWNER.reset(token)


def tenant_rls_enforced() -> bool:
    return os.environ.get("NFCORE_TENANT_RLS_ENABLED") == "true"


def _tenant_rls_roles() -> tuple[str, str]:
    tenant = os.environ.get("NFCORE_TENANT_RLS_RUNTIME_ROLE", "").strip()
    system = os.environ.get("NFCORE_TENANT_RLS_SYSTEM_ROLE", "").strip()
    if not tenant or not system or tenant == system:
        raise PersistenceStateError(
            "tenant RLS requires distinct NFCORE_TENANT_RLS_RUNTIME_ROLE and "
            "NFCORE_TENANT_RLS_SYSTEM_ROLE"
        )
    return tenant, system


def _reset_access(raw: Connection[Any]) -> None:
    """Pool reset hook: a returned connection never keeps a role or tenant."""
    raw.execute("RESET ROLE")
    for name in _ACCESS_SETTINGS:
        raw.execute("SELECT set_config(%s, '', false)", (name,))
    raw.commit()


class _AccessPool:
    """Lend pooled connections that act for exactly one tenant or system purpose.

    Disabled (default): identical to the plain pool. Enforced: each checkout
    switches to the restricted tenant role with ``app.tenant_id`` or to the
    dedicated system role with ``app.system_purpose``; a checkout without a bound
    access fails closed. The pool's reset hook clears role and settings before
    the connection can be lent again (a failing reset discards it).
    """

    def __init__(self, raw: ConnectionPool[Any], *, enforce: bool) -> None:
        self._raw = raw
        self._enforce = enforce
        self._roles = _tenant_rls_roles() if enforce else None

    @property
    def enforced(self) -> bool:
        return self._enforce

    @property
    def roles(self) -> tuple[str, str] | None:
        return self._roles

    @contextmanager
    def connection(self) -> Iterator[Connection[Any]]:
        if not self._enforce or _SCHEMA_OWNER.get():
            with self._raw.connection() as raw:
                yield raw
            return
        access = current_access()
        if access is None:
            raise TenantAccessError(
                "database access requires a bound tenant or a named system purpose"
            )
        assert self._roles is not None
        role = self._roles[1] if access.is_system else self._roles[0]
        with self._raw.connection() as raw:
            raw.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(role)))
            raw.execute(
                "SELECT set_config(%s, %s, false), set_config(%s, %s, false)",
                (TENANT_SETTING, access.tenant_id or "",
                 "app.system_purpose", access.purpose or ""),
            )
            raw.commit()
            yield raw

    def open(self, *, wait: bool = False) -> None:
        self._raw.open(wait=wait)

    def close(self) -> None:
        self._raw.close()


def _translate_ddl(statement: str) -> str:
    return statement.replace(" BLOB ", " BYTEA ").replace(" BLOB\n", " BYTEA\n")


class PostgresFiscalDatabase:
    """Pooled PostgreSQL database handle with reproducible versioned migrations."""

    HUMAN_MIGRATION_VERSION = 6
    HUMAN_MIGRATION_NAME = "web03_human_identity_and_sessions"
    PRICING_MIGRATION_VERSION = 7
    PRICING_MIGRATION_NAME = "cl08_durable_pricing_and_platform_admin"
    COMMERCIAL_RELEASE_MIGRATION_VERSION = 8
    COMMERCIAL_RELEASE_MIGRATION_NAME = "cl09_commercial_release_authority"
    COMMERCIAL_FULFILLMENT_MIGRATION_VERSION = 9
    COMMERCIAL_FULFILLMENT_MIGRATION_NAME = "cl11_canonical_commercial_state"
    COMMERCIAL_CLAIM_MIGRATION_VERSION = 10
    COMMERCIAL_CLAIM_MIGRATION_NAME = "cl11_secure_customer_claim"
    COMMERCIAL_ACQUISITION_MIGRATION_VERSION = 11
    COMMERCIAL_ACQUISITION_MIGRATION_NAME = "cl11_first_party_acquisition"
    COMMERCIAL_LIFECYCLE_MIGRATION_VERSION = 12
    COMMERCIAL_LIFECYCLE_MIGRATION_NAME = "cl11_canonical_billing_lifecycle"

    def __init__(
        self,
        dsn: str,
        *,
        min_pool_size: int = 1,
        max_pool_size: int = 10,
        enforce_tenant_rls: bool | None = None,
    ) -> None:
        normalized = dsn.strip()
        if not normalized:
            raise FiscalValidationError("PostgreSQL DSN must not be blank")
        if not normalized.startswith(("postgresql://", "postgres://")):
            raise FiscalValidationError("PostgreSQL DSN must use postgres/postgresql scheme")
        if min_pool_size < 1 or max_pool_size < min_pool_size:
            raise FiscalValidationError("invalid PostgreSQL pool size")
        self._dsn = normalized
        enforce = tenant_rls_enforced() if enforce_tenant_rls is None else enforce_tenant_rls
        self._raw_pool: ConnectionPool[Any] = ConnectionPool(
            conninfo=normalized,
            min_size=min_pool_size,
            max_size=max_pool_size,
            open=False,
            reset=_reset_access if enforce else None,
        )
        self._pool = _AccessPool(self._raw_pool, enforce=enforce)
        self._raw_pool.open(wait=True)

    @property
    def dsn_redacted(self) -> str:
        return "postgresql://<redacted>"

    def initialize_payroll(self, role: str) -> None:
        """Separate opt-in module migration. Never run during API startup."""
        from .payroll import migrate
        with self._raw_pool.connection() as raw:
            migrate(raw, role)

    @contextmanager
    def payroll(self, scope: ExecutionScope, actor: str) -> Iterator[Any]:
        from .payroll import Payroll
        role = os.environ.get("NFCORE_PAYROLL_RUNTIME_ROLE", "").strip()
        if not role or scope.environment.value != "homologation":
            raise RuntimeError("Payroll unavailable")
        with self._raw_pool.connection() as raw, raw.transaction():
            yield Payroll(raw, role, scope, actor)

    def close(self) -> None:
        self._raw_pool.close()

    @contextmanager
    def fiscal_production_grants(self) -> Iterator[FiscalProductionGrantStore]:
        """Named platform path to the governed grants (v29); commits on success."""
        with self._system_raw("fiscal_production_grants") as raw, raw.transaction():
            yield FiscalProductionGrantStore(raw)

    @property
    def tenant_rls_enforced(self) -> bool:
        return self._pool.enforced

    def schema_maintenance(self) -> AbstractContextManager[None]:
        """Governed migration tooling only: act as the schema owner, never at runtime."""
        return schema_maintenance()

    @contextmanager
    def _system_raw(self, purpose: str) -> Iterator[Connection[Any]]:
        """Named cross-tenant path (identity lookups before the tenant is known)."""
        with system_access(purpose), self._pool.connection() as raw:
            yield raw

    @contextmanager
    def _auth_connection(self) -> Iterator[_PostgresCompatConnection]:
        with self._system_raw("auth") as raw:
            yield _PostgresCompatConnection(raw)

    @contextmanager
    def schema_connection(self) -> Iterator[_PostgresCompatConnection]:
        """Schema DDL for co-located modules (e.g. Cakto migrations) as the owner.

        Under FORCE RLS the owner reads no tenant rows; this is for DDL only.
        """
        with self._owner_connection() as connection:
            yield connection

    def _catalog_connection(self) -> AbstractContextManager[_PostgresCompatConnection]:
        """Read-only schema/catalog checks.

        With access enforced the catalog is read as the schema owner (no tenant is
        bound at start-up); otherwise the ordinary connection is used unchanged.
        """
        pool = getattr(self, "_pool", None)
        if isinstance(pool, _AccessPool) and pool.enforced:
            return self._owner_connection()
        return self.connection()

    @contextmanager
    def _owner_connection(self) -> Iterator[_PostgresCompatConnection]:
        with self._raw_pool.connection() as raw:
            yield _PostgresCompatConnection(raw)

    @contextmanager
    def connection(self) -> Iterator[_PostgresCompatConnection]:
        with self._pool.connection() as raw:
            yield _PostgresCompatConnection(raw)

    def initialize(
        self, *, enable_bling: bool = False, enable_mfa: bool = False,
        enable_economy: bool = False, economy_runtime_role: str | None = None,
        enable_tenant_rls: bool | None = None, tenant_rls_runtime_role: str | None = None,
        tenant_rls_system_role: str | None = None,
        enable_fiscal_production_grants: bool = False,
    ) -> tuple[int, ...]:
        if enable_tenant_rls is None:
            # An enforcing handle cannot run on a schema without v27 and grants.
            enable_tenant_rls = self._pool.enforced
            if self._pool.roles is not None:
                tenant_rls_runtime_role = tenant_rls_runtime_role or self._pool.roles[0]
                tenant_rls_system_role = tenant_rls_system_role or self._pool.roles[1]
        with self._raw_pool.connection() as raw:
            try:
                raw.execute(
                    """
                    CREATE TABLE IF NOT EXISTS fm_schema_migrations (
                        version INTEGER PRIMARY KEY,
                        name TEXT NOT NULL,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
                raw.execute("SELECT pg_advisory_xact_lock(638051840319)")
                rows = raw.execute(
                    "SELECT version FROM fm_schema_migrations ORDER BY version"
                ).fetchall()
                applied = {int(row[0]) for row in rows}
                new_versions: list[int] = []
                for migration in _MIGRATIONS:
                    if migration.version in applied:
                        continue
                    for statement in migration.statements:
                        raw.execute(_translate_ddl(statement))
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            migration.version,
                            migration.name,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(migration.version)
                if self.HUMAN_MIGRATION_VERSION not in applied:
                    for statement in _HUMAN_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.HUMAN_MIGRATION_VERSION,
                            self.HUMAN_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.HUMAN_MIGRATION_VERSION)
                if self.PRICING_MIGRATION_VERSION not in applied:
                    for statement in _PRICING_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.PRICING_MIGRATION_VERSION,
                            self.PRICING_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.PRICING_MIGRATION_VERSION)
                if self.COMMERCIAL_RELEASE_MIGRATION_VERSION not in applied:
                    for statement in _COMMERCIAL_RELEASE_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.COMMERCIAL_RELEASE_MIGRATION_VERSION,
                            self.COMMERCIAL_RELEASE_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.COMMERCIAL_RELEASE_MIGRATION_VERSION)
                if self.COMMERCIAL_FULFILLMENT_MIGRATION_VERSION not in applied:
                    for statement in _COMMERCIAL_FULFILLMENT_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.COMMERCIAL_FULFILLMENT_MIGRATION_VERSION,
                            self.COMMERCIAL_FULFILLMENT_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.COMMERCIAL_FULFILLMENT_MIGRATION_VERSION)
                if self.COMMERCIAL_CLAIM_MIGRATION_VERSION not in applied:
                    for statement in _COMMERCIAL_CLAIM_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.COMMERCIAL_CLAIM_MIGRATION_VERSION,
                            self.COMMERCIAL_CLAIM_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.COMMERCIAL_CLAIM_MIGRATION_VERSION)
                if self.COMMERCIAL_ACQUISITION_MIGRATION_VERSION not in applied:
                    for statement in _COMMERCIAL_ACQUISITION_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.COMMERCIAL_ACQUISITION_MIGRATION_VERSION,
                            self.COMMERCIAL_ACQUISITION_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.COMMERCIAL_ACQUISITION_MIGRATION_VERSION)
                if self.COMMERCIAL_LIFECYCLE_MIGRATION_VERSION not in applied:
                    for statement in _COMMERCIAL_LIFECYCLE_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        """
                        INSERT INTO fm_schema_migrations (version, name, applied_at)
                        VALUES (%s, %s, %s)
                        """,
                        (
                            self.COMMERCIAL_LIFECYCLE_MIGRATION_VERSION,
                            self.COMMERCIAL_LIFECYCLE_MIGRATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(self.COMMERCIAL_LIFECYCLE_MIGRATION_VERSION)
                if FISCAL_SCOPE_VERSION not in applied:
                    for statement in FISCAL_SCOPE_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            FISCAL_SCOPE_VERSION,
                            FISCAL_SCOPE_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(FISCAL_SCOPE_VERSION)
                if CUSTOMER_CONFIGURATION_VERSION not in applied:
                    for statement in CUSTOMER_CONFIGURATION_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        (
                            "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                            "VALUES (%s, %s, %s)"
                        ),
                        (
                            CUSTOMER_CONFIGURATION_VERSION,
                            CUSTOMER_CONFIGURATION_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(CUSTOMER_CONFIGURATION_VERSION)
                if COMMAND_COMMERCIAL_VERSION not in applied:
                    for statement in COMMAND_COMMERCIAL_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            COMMAND_COMMERCIAL_VERSION,
                            COMMAND_COMMERCIAL_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(COMMAND_COMMERCIAL_VERSION)
                if COMMERCIAL_PERIOD_VERSION not in applied:
                    for statement in COMMERCIAL_PERIOD_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            COMMERCIAL_PERIOD_VERSION,
                            COMMERCIAL_PERIOD_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(COMMERCIAL_PERIOD_VERSION)
                if SECRET_BINDING_VERSION not in applied:
                    for statement in SECRET_BINDING_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (SECRET_BINDING_VERSION, SECRET_BINDING_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(SECRET_BINDING_VERSION)
                if PUBLIC_TRIAL_RATE_VERSION not in applied:
                    for statement in PUBLIC_TRIAL_RATE_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            PUBLIC_TRIAL_RATE_VERSION,
                            PUBLIC_TRIAL_RATE_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(PUBLIC_TRIAL_RATE_VERSION)
                if COGNITIVE_QUOTA_VERSION not in applied:
                    for statement in COGNITIVE_QUOTA_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            COGNITIVE_QUOTA_VERSION,
                            COGNITIVE_QUOTA_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(COGNITIVE_QUOTA_VERSION)
                if enable_bling and BLING_INSTALLATION_VERSION not in applied:
                    for statement in BLING_INSTALLATION_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (BLING_INSTALLATION_VERSION, BLING_INSTALLATION_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(BLING_INSTALLATION_VERSION)
                if enable_bling and BLING_WORKER_POLICY_VERSION not in applied:
                    if (
                        BLING_INSTALLATION_VERSION not in applied
                        and BLING_INSTALLATION_VERSION not in new_versions
                    ):
                        raise PersistenceStateError(
                            "Bling installation schema required before policy"
                        )
                    for statement in BLING_WORKER_POLICY_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            BLING_WORKER_POLICY_VERSION,
                            BLING_WORKER_POLICY_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(BLING_WORKER_POLICY_VERSION)
                if NFSE_DPS_NUMBERING_VERSION not in applied:
                    for statement in NFSE_DPS_NUMBERING_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (
                            NFSE_DPS_NUMBERING_VERSION,
                            NFSE_DPS_NUMBERING_NAME,
                            datetime.now().astimezone().isoformat(),
                        ),
                    )
                    new_versions.append(NFSE_DPS_NUMBERING_VERSION)
                if A1_DELEGATION_VERSION not in applied:
                    for statement in A1_DELEGATION_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (A1_DELEGATION_VERSION, A1_DELEGATION_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(A1_DELEGATION_VERSION)
                if enable_mfa and HUMAN_MFA_VERSION not in applied:
                    for statement in HUMAN_MFA_SCHEMA:
                        raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (HUMAN_MFA_VERSION, HUMAN_MFA_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(HUMAN_MFA_VERSION)
                if enable_economy:
                    if ECONOMY_VERSION not in applied:
                        for statement in ECONOMY_SCHEMA:
                            raw.execute(statement)
                        raw.execute(
                            "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                            "VALUES (%s, %s, %s)",
                            (
                                ECONOMY_VERSION, ECONOMY_NAME,
                                datetime.now().astimezone().isoformat(),
                            ),
                        )
                        new_versions.append(ECONOMY_VERSION)
                    if RECOVERY_AUTHORITY_VERSION not in applied:
                        for statement in RECOVERY_AUTHORITY_SCHEMA:
                            raw.execute(statement)
                        raw.execute(
                            "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                            "VALUES (%s, %s, %s)",
                            (RECOVERY_AUTHORITY_VERSION, RECOVERY_AUTHORITY_NAME,
                             datetime.now().astimezone().isoformat()),
                        )
                        new_versions.append(RECOVERY_AUTHORITY_VERSION)
                    if economy_runtime_role is not None:
                        self._grant_economy_access(raw, economy_runtime_role)
                installed = applied.union(new_versions)
                if TENANT_RLS_VERSION in applied:
                    # v27 already enforces tenant RLS: optional modules installed
                    # afterwards receive their policies in the same transaction.
                    if BLING_INSTALLATION_VERSION in new_versions:
                        for statement in TENANT_RLS_BLING_SCHEMA:
                            raw.execute(statement)
                    if HUMAN_MFA_VERSION in new_versions:
                        for statement in TENANT_RLS_MFA_SCHEMA:
                            raw.execute(statement)
                elif enable_tenant_rls:
                    for statement in TENANT_RLS_SCHEMA:
                        raw.execute(statement)
                    if A1_DELEGATION_RENAME_VERSION in installed:
                        for statement in TENANT_RLS_A1_DELEGATION_SCHEMA:
                            raw.execute(statement)
                    if BLING_INSTALLATION_VERSION in installed:
                        for statement in TENANT_RLS_BLING_SCHEMA:
                            raw.execute(statement)
                    if HUMAN_MFA_VERSION in installed:
                        for statement in TENANT_RLS_MFA_SCHEMA:
                            raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (TENANT_RLS_VERSION, TENANT_RLS_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(TENANT_RLS_VERSION)
                installed = applied.union(new_versions)
                if (
                    A1_DELEGATION_VERSION in installed
                    and A1_DELEGATION_RENAME_VERSION not in installed
                ):
                    # Additive v28: host-neutral name for the delegated A1 table,
                    # covered by FORCE RLS whenever v27 is installed.
                    for statement in A1_DELEGATION_RENAME_SCHEMA:
                        raw.execute(statement)
                    if TENANT_RLS_VERSION in installed:
                        for statement in TENANT_RLS_A1_DELEGATION_SCHEMA:
                            raw.execute(statement)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (A1_DELEGATION_RENAME_VERSION, A1_DELEGATION_RENAME_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(A1_DELEGATION_RENAME_VERSION)
                if (
                    enable_fiscal_production_grants
                    and FISCAL_PRODUCTION_GRANTS_VERSION not in applied
                ):
                    # Additive v29: platform-owned governed production grants.
                    for statement in FISCAL_PRODUCTION_GRANTS_SCHEMA:
                        raw.execute(statement)
                    # Default privileges set for the runtime roles would hand the
                    # new table to the tenant role too: keep it system-only now.
                    self._restrict_system_only_tables(raw, tenant_rls_system_role)
                    raw.execute(
                        "INSERT INTO fm_schema_migrations (version, name, applied_at) "
                        "VALUES (%s, %s, %s)",
                        (FISCAL_PRODUCTION_GRANTS_VERSION, FISCAL_PRODUCTION_GRANTS_NAME,
                         datetime.now().astimezone().isoformat()),
                    )
                    new_versions.append(FISCAL_PRODUCTION_GRANTS_VERSION)
                if tenant_rls_runtime_role is not None or tenant_rls_system_role is not None:
                    if TENANT_RLS_VERSION not in applied.union(new_versions):
                        raise PersistenceStateError(
                            "tenant RLS grants require the v27 tenant RLS migration"
                        )
                    if tenant_rls_runtime_role is not None:
                        self._grant_tenant_rls_access(raw, tenant_rls_runtime_role)
                    if tenant_rls_system_role is not None:
                        if tenant_rls_system_role == tenant_rls_runtime_role:
                            raise FiscalValidationError(
                                "tenant and system RLS roles must be distinct"
                            )
                        self._grant_tenant_rls_access(
                            raw, tenant_rls_system_role, system_role=True,
                        )
                        self._grant_system_policies(raw, tenant_rls_system_role)
                raw.commit()
                return tuple(new_versions)
            except Exception:
                raw.rollback()
                raise

    @staticmethod
    def _grant_economy_access(raw: Connection[Any], role: str) -> None:
        """Grant only economy privileges to an explicitly provisioned restricted role."""
        if not isinstance(role, str) or not role.strip() or len(role.encode("utf-8")) > 63:
            raise FiscalValidationError("invalid economy runtime role")
        record = raw.execute(
            "SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb "
            "FROM pg_roles WHERE rolname = %s",
            (role,),
        ).fetchone()
        if record is None or record[0]:
            raise FiscalValidationError("economy runtime role must be precreated and restricted")
        owner = raw.execute(
            "SELECT count(*) FROM pg_class WHERE oid = ANY("
            "ARRAY(SELECT to_regclass(name)::oid FROM unnest(%s::text[]) AS name)) "
            "AND pg_has_role(%s::name, relowner, 'MEMBER')", (list(TABLES), role),
        ).fetchone()
        if owner is None or owner[0]:
            raise FiscalValidationError("economy runtime role must not own fiscal tables")
        schema = raw.execute("SELECT current_schema()").fetchone()
        if schema is None or not isinstance(schema[0], str):
            raise PersistenceStateError("economy migration requires a current schema")
        raw.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
            sql.Identifier(schema[0]), sql.Identifier(role),
        ))
        for table in TABLES:
            qualified = sql.Identifier(schema[0], table)
            raw.execute(sql.SQL("GRANT SELECT, INSERT ON {} TO {}").format(
                qualified, sql.Identifier(role),
            ))

    @staticmethod
    def _restricted_role_check(raw: Connection[Any], role: str, tables: Sequence[str]) -> None:
        if not isinstance(role, str) or not role.strip() or len(role.encode("utf-8")) > 63:
            raise FiscalValidationError("invalid tenant RLS runtime role")
        record = raw.execute(
            "SELECT rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb "
            "FROM pg_roles WHERE rolname = %s",
            (role,),
        ).fetchone()
        if record is None or record[0]:
            raise FiscalValidationError(
                "tenant RLS runtime role must be precreated and restricted"
            )
        owner = raw.execute(
            "SELECT count(*) FROM pg_class WHERE oid = ANY("
            "ARRAY(SELECT to_regclass(name)::oid FROM unnest(%s::text[]) AS name)) "
            "AND pg_has_role(%s::name, relowner, 'MEMBER')", (list(tables), role),
        ).fetchone()
        if owner is None or owner[0]:
            raise FiscalValidationError("tenant RLS runtime role must not own tenant tables")

    @classmethod
    def _grant_tenant_rls_access(
        cls, raw: Connection[Any], role: str, *, system_role: bool = False,
    ) -> None:
        """Grant DML on installed tenant tables to a restricted, non-owner role.

        Table privileges never widen visibility: FORCE RLS still filters every
        statement by the transaction-local tenant. Platform-owned tables in
        ``SYSTEM_ONLY_TABLES`` are granted to the system role only; every
        privilege on them is revoked from the tenant runtime role.
        """
        cls._restricted_role_check(raw, role, ALL_TENANT_TABLES)
        schema = raw.execute("SELECT current_schema()").fetchone()
        if schema is None or not isinstance(schema[0], str):
            raise PersistenceStateError("tenant RLS grants require a current schema")
        raw.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
            sql.Identifier(schema[0]), sql.Identifier(role),
        ))
        # Runtime principals use every application table; RLS, not privileges,
        # confines tenant rows. The migration ledger stays read-only to them.
        tables = raw.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = %s AND c.relkind IN ('r', 'p') ORDER BY c.relname",
            (schema[0],),
        ).fetchall()
        for (table,) in tables:
            if str(table) in SYSTEM_ONLY_TABLES and not system_role:
                raw.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(
                    sql.Identifier(schema[0], str(table)), sql.Identifier(role),
                ))
                continue
            privileges = "SELECT" if table == "fm_schema_migrations" else (
                "SELECT, INSERT, UPDATE, DELETE"
            )
            raw.execute(sql.SQL("GRANT " + privileges + " ON {} TO {}").format(
                sql.Identifier(schema[0], str(table)), sql.Identifier(role),
            ))
        raw.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {} TO {}").format(
            sql.Identifier(schema[0]), sql.Identifier(role),
        ))
        # Tables the owner creates later (co-located module migrations) get the
        # same DML grant; RLS still confines every tenant row.
        raw.execute(sql.SQL(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA {} "
            "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
        ).format(sql.Identifier(schema[0]), sql.Identifier(role)))
        raw.execute(sql.SQL(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA {} GRANT USAGE, SELECT ON SEQUENCES TO {}"
        ).format(sql.Identifier(schema[0]), sql.Identifier(role)))

    @staticmethod
    def _restrict_system_only_tables(raw: Connection[Any], system_role: str | None) -> None:
        """Revoke every non-owner privilege on platform-owned tables.

        Only the dedicated system role (when known) keeps DML; the table owner
        is untouched. Runs right after the table is created, so privileges that
        ALTER DEFAULT PRIVILEGES gave the tenant role never survive the migration.
        """
        for table in SYSTEM_ONLY_TABLES:
            present = raw.execute("SELECT to_regclass(%s)", (table,)).fetchone()
            if present is None or present[0] is None:
                continue
            grantees = raw.execute(
                "SELECT DISTINCT grantee FROM information_schema.role_table_grants "
                "WHERE table_schema = current_schema() AND table_name = %s "
                "AND grantee <> (SELECT pg_get_userbyid(c.relowner) FROM pg_class c "
                "WHERE c.oid = to_regclass(%s))",
                (table, table),
            ).fetchall()
            for (grantee,) in grantees:
                if grantee == system_role:
                    continue
                target = sql.SQL("PUBLIC") if grantee == "PUBLIC" else sql.Identifier(grantee)
                raw.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(
                    sql.Identifier(table), target,
                ))

    @classmethod
    def _grant_system_policies(cls, raw: Connection[Any], role: str) -> None:
        """Dedicated system role: named cross-tenant paths only, never BYPASSRLS."""
        for table in ALL_TENANT_TABLES:
            present = raw.execute("SELECT to_regclass(%s)", (table,)).fetchone()
            if present is None or present[0] is None:
                continue
            raw.execute(sql.SQL("DROP POLICY IF EXISTS {} ON {}").format(
                sql.Identifier(SYSTEM_POLICY), sql.Identifier(table),
            ))
            raw.execute(sql.SQL(
                "CREATE POLICY {} ON {} FOR ALL TO {} USING (true) WITH CHECK (true)"
            ).format(
                sql.Identifier(SYSTEM_POLICY), sql.Identifier(table), sql.Identifier(role),
            ))

    @contextmanager
    def tenant_scope(
        self, tenant_id: str, *, runtime_role: str | None = None,
    ) -> Iterator[_PostgresCompatConnection]:
        """One transaction confined by FORCE RLS to exactly one tenant.

        ``app.tenant_id`` is set with ``set_config(..., true)`` (``SET LOCAL``),
        so it never leaks to the next borrower of the pooled connection. The
        transaction switches to a restricted role that can neither bypass RLS
        nor own the tables; otherwise it fails closed before any tenant read.
        """
        if not isinstance(tenant_id, str) or not tenant_id.strip() or len(tenant_id) > 128:
            raise FiscalValidationError("tenant RLS scope requires a tenant identifier")
        role = (runtime_role or os.environ.get("NFCORE_TENANT_RLS_RUNTIME_ROLE", "")).strip()
        if not role:
            raise PersistenceStateError("restricted tenant RLS runtime role is required")
        with self._raw_pool.connection() as raw:
            if raw.info.transaction_status.name != "IDLE":
                raise PersistenceStateError("tenant RLS scope requires an idle connection")
            with raw.transaction():
                version = raw.execute(
                    "SELECT 1 FROM fm_schema_migrations WHERE version = %s",
                    (TENANT_RLS_VERSION,),
                ).fetchone()
                if version is None:
                    raise PersistenceStateError("tenant RLS migration v27 is not installed")
                self._restricted_role_check(raw, role, ALL_TENANT_TABLES)
                raw.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
                raw.execute("SELECT set_config(%s, %s, true)", (TENANT_SETTING, tenant_id))
                yield _PostgresCompatConnection(raw)

    @contextmanager
    def economy(self, scope: ExecutionScope, *, read_only: bool = False) -> Iterator[EconomyStore]:
        """Use the existing canonical database, never an independent fiscal database."""
        if os.environ.get("NFCORE_ECONOMY_ENABLED") != "true":
            raise PersistenceStateError("Central de Economia Fiscal is disabled")
        role = os.environ.get("NFCORE_ECONOMY_RUNTIME_ROLE", "").strip()
        if not role:
            raise PersistenceStateError("restricted economy runtime role is required")
        with self._raw_pool.connection() as raw:
            with EconomyStore.transaction(
                raw, scope, runtime_role=role, read_only=read_only,
            ) as store:
                yield store

    def applied_migrations(self) -> tuple[int, ...]:
        with self._raw_pool.connection() as raw:
            try:
                rows = raw.execute(
                    "SELECT version FROM fm_schema_migrations ORDER BY version"
                ).fetchall()
            except UndefinedTable:
                raw.rollback()
                return ()
            return tuple(int(row[0]) for row in rows)

    def require_current_schema(
        self, *, require_bling: bool = False, require_mfa: bool | None = None,
        require_economy: bool | None = None,
        allow_legacy_economy: bool = False,
        require_tenant_rls: bool | None = None,
        allow_pending_a1_rename: bool = False,
        require_fiscal_production_grants: bool | None = None,
    ) -> tuple[int, ...]:
        """Check schema compatibility without DDL or migration side effects.

        In staging/production only the governed migration_guard orchestrator may
        call initialize(). Running services must fail closed on drift/missing
        versions instead of creating tables during startup.
        """
        applied = self.applied_migrations()
        baseline = tuple(range(1, COGNITIVE_QUOTA_VERSION + 1))
        bling_ready = tuple(range(1, BLING_WORKER_POLICY_VERSION + 1))
        nfse_baseline = (*baseline, NFSE_DPS_NUMBERING_VERSION)
        nfse_bling = (*bling_ready, NFSE_DPS_NUMBERING_VERSION)
        a1_nfse_baseline = (*nfse_baseline, A1_DELEGATION_VERSION)
        a1_nfse_bling = (*nfse_bling, A1_DELEGATION_VERSION)
        # Optional Bling 20/21 and additive DPS 22 can be independently
        # installed. Partial Bling installation remains forbidden.
        ready_schemas: tuple[tuple[int, ...], ...] = (
            bling_ready, nfse_bling, a1_nfse_bling,
        ) if require_bling else (
            baseline, bling_ready, nfse_baseline, nfse_bling,
            a1_nfse_baseline, a1_nfse_bling,
        )
        # Additive MFA 24 sits on top of the A1 schemas and is the exact
        # boundary only when NFCORE_HUMAN_MFA=enabled; otherwise it is drift.
        if require_mfa is None:
            require_mfa = os.environ.get("NFCORE_HUMAN_MFA", "").strip().casefold() == "enabled"
        if require_economy is None:
            require_economy = os.environ.get("NFCORE_ECONOMY_ENABLED") == "true"
        if require_mfa:
            ready_schemas = tuple(
                (*schema, HUMAN_MFA_VERSION) for schema in ready_schemas
                if A1_DELEGATION_VERSION in schema
            )
        if require_economy:
            economy_schemas = tuple(
                (*schema, ECONOMY_VERSION) for schema in ready_schemas
                if A1_DELEGATION_VERSION in schema
            )
            ready_schemas = tuple(
                (*schema, RECOVERY_AUTHORITY_VERSION) for schema in economy_schemas
            )
            if allow_legacy_economy:
                ready_schemas += economy_schemas
        if require_tenant_rls is None:
            pool = getattr(self, "_pool", None)
            require_tenant_rls = tenant_rls_enforced() or (
                isinstance(pool, _AccessPool) and pool.enforced
            )
        if require_tenant_rls:
            # Additive v27 sits on top of the A1 schemas; without the explicit
            # flag an installed v27 is drift and fails closed like MFA/economy.
            delegation_boundary = a1_nfse_baseline[-1]
            ready_schemas = tuple(
                (*schema, TENANT_RLS_VERSION) for schema in ready_schemas
                if delegation_boundary in schema
            )
        # Additive v28 renames the v23 table and is required wherever v23 is
        # installed. Only the governed migration planner may validate a source
        # that still waits for it (allow_pending_a1_rename); services never do.
        pending_rename = tuple(
            schema for schema in ready_schemas if A1_DELEGATION_VERSION in schema
        )
        ready_schemas = (
            *(s for s in ready_schemas if A1_DELEGATION_VERSION not in s),
            *((*schema, A1_DELEGATION_RENAME_VERSION) for schema in pending_rename),
            *(pending_rename if allow_pending_a1_rename else ()),
        )
        if require_fiscal_production_grants is None:
            require_fiscal_production_grants = (
                os.environ.get(FISCAL_PRODUCTION_GRANTS_FLAG, "").strip().casefold()
                == "enabled"
            )
        if require_fiscal_production_grants:
            # Additive v29 is the exact boundary only when governed grants are
            # enabled; otherwise an installed v29 is drift, like MFA/economy.
            ready_schemas = tuple(
                (*schema, FISCAL_PRODUCTION_GRANTS_VERSION) for schema in ready_schemas
            )
        if applied not in ready_schemas:
            raise PersistenceStateError(
                "PostgreSQL schema is not at the certified migration version"
            )

        # The fiscal ledger alone is insufficient: migration 19 also requires
        # both durable quota tables. This check must remain read-only.
        try:
            with self._catalog_connection() as connection:
                tables = connection.execute(
                    "SELECT to_regclass('public.fm_cognitive_token_counters'), "
                    "to_regclass('public.fm_cognitive_token_reservations')"
                ).fetchone()
            if tables is None or len(tables) != 2 or not all(tables):
                raise PersistenceStateError(
                    "PostgreSQL schema is not at the certified migration version"
                )
        except PersistenceStateError:
            raise
        except Exception as exc:
            raise PersistenceStateError(
                "PostgreSQL schema is not at the certified migration version"
            ) from exc
        if NFSE_DPS_NUMBERING_VERSION in applied:
            try:
                with self._catalog_connection() as connection:
                    numbered = connection.execute(
                        "SELECT to_regclass('public.fm_nfse_dps_counters'), "
                        "to_regclass('public.fm_nfse_dps_reservations')"
                    ).fetchone()
                if numbered is None or len(numbered) != 2 or not all(numbered):
                    raise PersistenceStateError("DPS serial tables are missing")
            except PersistenceStateError:
                raise
            except Exception as exc:
                raise PersistenceStateError("DPS serial schema is not ready") from exc
        if A1_DELEGATION_VERSION in applied:
            # v28 renamed the table and its index; a pre-v28 source (planner only)
            # still carries the v23 names.
            delegation_catalog = (
                A1_DELEGATION_CATALOG_SQL if A1_DELEGATION_RENAME_VERSION in applied
                else A1_DELEGATION_PRE_RENAME_CATALOG_SQL
            )
            try:
                with self._catalog_connection() as connection:
                    delegation = connection.execute(delegation_catalog).fetchone()
                if delegation is None or len(delegation) != 2 or not all(delegation):
                    raise PersistenceStateError("A1 delegation schema is incomplete")
            except PersistenceStateError:
                raise
            except Exception as exc:
                raise PersistenceStateError("A1 delegation schema is not ready") from exc
        if require_economy:
            try:
                with self._catalog_connection() as connection:
                    if RECOVERY_AUTHORITY_VERSION in applied:
                        barrier = connection.execute(
                            RECOVERY_AUTHORITY_CHECK_SQL,
                            (list(RECOVERY_AUTHORITY_TABLES), RECOVERY_AUTHORITY_BODY),
                        ).fetchone()
                        if barrier != (len(RECOVERY_AUTHORITY_TABLES), 1):
                            raise PersistenceStateError("recovery authority barrier is incomplete")
                    economy_rows = connection.execute(
                        "SELECT relname, relrowsecurity, relforcerowsecurity "
                        "FROM pg_class WHERE oid IN ("
                        "SELECT to_regclass('public.' || name) FROM unnest(?::text[]) AS name)",
                        (list(TABLES),),
                    ).fetchall()
                    policies = connection.execute(
                        "SELECT tablename, policyname, cmd, permissive, roles::text, "
                        "qual, with_check FROM pg_policies "
                        "WHERE schemaname='public' AND tablename=ANY(?::text[])",
                        (list(TABLES),),
                    ).fetchall()
                    indexes = connection.execute(
                        "SELECT c.relname FROM pg_class AS c JOIN pg_index AS i "
                        "ON c.oid=i.indexrelid JOIN pg_namespace AS n ON n.oid=c.relnamespace "
                        "WHERE n.nspname='public' AND i.indisvalid AND i.indisready "
                        "AND c.relname=ANY(?::text[])",
                        (list(ECONOMY_INDEXES),),
                    ).fetchall()
                expected_policies = {
                    (table, name, command) for table in TABLES
                    for name, command in (("economy_select", "SELECT"),
                                          ("economy_insert", "INSERT"))
                }
                if (
                    {str(row[0]) for row in economy_rows if row[1] and row[2]} != set(TABLES)
                    or {str(row[0]) for row in indexes} != set(ECONOMY_INDEXES)
                    or {(str(row[0]), str(row[1]), str(row[2])) for row in policies}
                    != expected_policies
                    or any(
                        row[3] != "PERMISSIVE" or row[4] != "{public}"
                        or not is_scope_predicate(row[5] if row[2] == "SELECT" else row[6])
                        or (row[6] is not None if row[2] == "SELECT" else row[5] is not None)
                        for row in policies
                    )
                ):
                    raise PersistenceStateError("economy scope isolation schema is incomplete")
            except PersistenceStateError:
                raise
            except Exception as exc:
                raise PersistenceStateError("economy schema is not ready") from exc
        if require_tenant_rls:
            self._require_tenant_rls_catalog()
        if not require_bling:
            return applied
        try:
            with self._catalog_connection() as connection:
                tables = connection.execute(
                    "SELECT to_regclass('public.fm_bling_installations'), "
                    "to_regclass('public.fm_bling_oauth_flows'), "
                    "to_regclass('public.fm_bling_credentials'), "
                    "to_regclass('public.fm_bling_active_partition_unique')"
                ).fetchone()
                columns = connection.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'fm_bling_installations' "
                    "AND column_name IN ('authorized_status_id', 'rejected_status_id')"
                ).fetchall()
            if (
                tables is None or len(tables) != 4 or not all(tables)
                or {str(row[0]) for row in columns}
                != {'authorized_status_id', 'rejected_status_id'}
            ):
                raise PersistenceStateError("Bling installation schema is incomplete")
        except PersistenceStateError:
            raise
        except Exception as exc:
            raise PersistenceStateError("Bling installation schema is incomplete") from exc
        return applied

    def _require_tenant_rls_catalog(self) -> None:
        """Read-only: every installed tenant table enforces FORCE RLS on app.tenant_id.

        Allowed policies per table: exactly one ``tenant_isolation`` for PUBLIC on
        ``app.tenant_id`` and, when enforced at runtime, one ``system_access`` for
        the configured dedicated system role. Anything else is drift.
        """
        try:
            with self._catalog_connection() as connection:
                rows = connection.execute(
                    "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity "
                    "FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = current_schema() AND c.relname = ANY(?::text[])",
                    (list(ALL_TENANT_TABLES),),
                ).fetchall()
                policies = connection.execute(
                    "SELECT tablename, policyname, cmd, permissive, roles::text, qual, "
                    "with_check FROM pg_policies WHERE schemaname = current_schema() "
                    "AND tablename = ANY(?::text[])",
                    (list(ALL_TENANT_TABLES),),
                ).fetchall()
                roles = connection.execute(
                    "SELECT rolname, rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb, "
                    "(SELECT count(*) FROM pg_class c JOIN pg_namespace n "
                    "ON n.oid = c.relnamespace WHERE n.nspname = current_schema() "
                    "AND c.relname = ANY(?::text[]) "
                    "AND pg_has_role(r.rolname, c.relowner, 'MEMBER')) "
                    "FROM pg_roles r WHERE rolname = ANY(?::text[])",
                    (list(ALL_TENANT_TABLES), list(self._pool.roles or ())),
                ).fetchall()
        except Exception as exc:
            raise PersistenceStateError("tenant RLS schema is not ready") from exc
        tenant_qual = f"NULLIF(current_setting('{TENANT_SETTING}'::text, true), ''::text)"
        installed = {str(row[0]) for row in rows}
        # Optional groups are checked whenever installed: Bling, MFA and the
        # delegated A1 table (its v28 name; require_current_schema proves it exists).
        core = set(ALL_TENANT_TABLES) - set(A1_DELEGATION_TABLES) - {
            table for table in ALL_TENANT_TABLES
            if table.startswith(("fm_bling_", "fm_human_mfa_"))
        }
        system_role = self._pool.roles[1] if self._pool.roles else None
        by_table: dict[str, list[tuple[object, ...]]] = {}
        for policy in policies:
            by_table.setdefault(str(policy[0]), []).append(tuple(policy))
        for row in rows:
            table = str(row[0])
            entries = by_table.get(table, [])
            tenant = [
                e for e in entries
                if e[1] == TENANT_POLICY and e[2] == "ALL" and e[3] == "PERMISSIVE"
                and e[4] == "{public}" and isinstance(e[5], str) and tenant_qual in e[5]
                and e[6] == e[5]
            ]
            system = [
                e for e in entries
                if e[1] == SYSTEM_POLICY and e[2] == "ALL" and e[3] == "PERMISSIVE"
                and system_role is not None and e[4] == "{" + system_role + "}"
                and e[5] == "true" and e[6] == "true"
            ]
            if (
                row[1] is not True or row[2] is not True or len(tenant) != 1
                or len(entries) != len(tenant) + len(system)
                or (system_role is not None and len(system) != 1)
            ):
                raise PersistenceStateError("tenant RLS isolation schema is incomplete")
        if not core <= installed:
            raise PersistenceStateError("tenant RLS isolation schema is incomplete")
        if self._pool.roles is not None:
            found = {str(row[0]): (row[1], row[2]) for row in roles}
            if set(found) != set(self._pool.roles) or any(
                privileged or owned for privileged, owned in found.values()
            ):
                raise PersistenceStateError("tenant RLS runtime roles are not restricted")

    def unit_of_work(self) -> PostgresFiscalUnitOfWork:
        return PostgresFiscalUnitOfWork(self)

    def __call__(self) -> PostgresFiscalUnitOfWork:
        return self.unit_of_work()

    def human_accounts(self) -> PostgresHumanAccountRepository:
        return PostgresHumanAccountRepository(self)

    def human_administration(self) -> PostgresHumanAdministrationStore:
        return PostgresHumanAdministrationStore(self)

    def human_mfa(self) -> PostgresHumanMfaStore:
        # MFA challenges and step-ups are resolved from the session, by account.
        return PostgresHumanMfaStore(self._auth_connection)

    def web_sessions(self) -> PostgresWebSessionRepository:
        return PostgresWebSessionRepository(self)

    def password_resets(self) -> PostgresPasswordResetRepository:
        return PostgresPasswordResetRepository(self)

    @contextmanager
    def first_platform_admin_bootstrap_guard(
        self, *, account_id: str, email: str
    ) -> Iterator[None]:
        """Serialize the one-time bootstrap; never grant authority to existing accounts.

        Lock is held across the canonical commercial provisioner and the final
        privilege/audit transaction. Only this canonical persistence adapter uses SQL.
        """
        with self._pool.connection() as raw:
            acquired = raw.execute("SELECT pg_try_advisory_lock(638051840337)").fetchone()
            raw.commit()
            if acquired is None or acquired[0] is not True:
                raise PersistenceStateError("first platform admin bootstrap lock unavailable")
            try:
                # Fail closed if another account/admin occupies this database.
                conflict = raw.execute(
                    """
                    SELECT 1 FROM fm_human_accounts
                    WHERE platform_admin <> 0 OR account_id <> %s OR email <> %s
                    LIMIT 1
                    """,
                    (account_id, email),
                ).fetchone()
                raw.commit()
                if conflict is not None:
                    raise PersistenceStateError("first platform admin bootstrap denied")
                yield
            finally:
                raw.rollback()
                raw.execute("SELECT pg_advisory_unlock(638051840337)")
                raw.commit()

    def promote_first_platform_admin(
        self, *, account_id: str, email: str, tenant_id: str, now: datetime
    ) -> None:
        """Commit elevation and audit in one canonical PostgreSQL unit of work."""
        if now.tzinfo is None or now.utcoffset() is None:
            raise PersistenceStateError("bootstrap audit clock must be timezone aware")
        with self() as uow:
            raw = uow._raw_connection
            if raw is None:
                raise PersistenceStateError("bootstrap unit of work unavailable")
            raw.execute("SELECT pg_advisory_xact_lock(638051840338)")
            if (
                raw.execute(
                    "SELECT 1 FROM fm_human_accounts WHERE platform_admin <> 0 LIMIT 1"
                ).fetchone()
                is not None
            ):
                raise PersistenceStateError("platform administrator already exists")
            row = raw.execute(
                """
                SELECT tenant_id, role, enabled, platform_admin
                FROM fm_human_accounts WHERE account_id = %s AND email = %s FOR UPDATE
                """,
                (account_id, email),
            ).fetchone()
            if row is None or (
                str(row[0]) != tenant_id
                or str(row[1]) != PortalRole.OWNER.value
                or int(row[2]) != 1
                or int(row[3]) != 0
            ):
                raise PersistenceStateError("bootstrap owner identity unavailable")
            updated = raw.execute(
                """
                UPDATE fm_human_accounts SET platform_admin = 1
                WHERE account_id = %s AND email = %s AND tenant_id = %s
                    AND platform_admin = 0
                """,
                (account_id, email, tenant_id),
            )
            if updated.rowcount != 1:
                raise PersistenceStateError("bootstrap privilege update denied")
            uow.control_plane.append_audit(
                ControlPlaneAuditEvent(
                    event_id=uuid4().hex,
                    occurred_at=now,
                    actor_id="production-bootstrap",
                    action=ControlPlaneAuditAction.HUMAN_ACCOUNT_UPDATED,
                    target_type="human_account",
                    target_id=account_id,
                    correlation_id="production-first-platform-admin",
                    tenant_id=tenant_id,
                )
            )
            uow.commit()

    def pricing_catalog(self) -> PostgresPricingCatalogRepository:
        return PostgresPricingCatalogRepository(self)

    def commercial_release_catalog(self) -> PostgresCommercialReleaseRepository:
        return PostgresCommercialReleaseRepository(self)


class PostgresHumanAccountRepository:
    def __init__(self, database: PostgresFiscalDatabase) -> None:
        self._database = database

    @staticmethod
    def _account(row: tuple[object, ...]) -> HumanAccount:
        raw_units = row[5]
        unit_ids: frozenset[str] | None
        if raw_units is None:
            unit_ids = None
        else:
            decoded = json.loads(str(raw_units))
            if not isinstance(decoded, list) or not all(isinstance(item, str) for item in decoded):
                raise PersistenceStateError("persisted human unit_ids_json is invalid")
            unit_ids = frozenset(cast(list[str], decoded))
        return HumanAccount(
            account_id=str(row[0]),
            email=str(row[1]),
            password_hash=str(row[2]),
            tenant_id=str(row[3]),
            role=PortalRole(str(row[4])),
            unit_ids=unit_ids,
            enabled=bool(int(cast(int, row[6]))),
            session_epoch=int(cast(int, row[7])),
            platform_admin=bool(int(cast(int, row[8]))),
        )

    def by_email(self, email: str) -> HumanAccount | None:
        normalized = email.strip().casefold()
        with self._database._system_raw("auth") as raw:
            row = raw.execute(
                """
                SELECT account_id, email, password_hash, tenant_id, role,
                       unit_ids_json, enabled, session_epoch, platform_admin
                FROM fm_human_accounts WHERE email = %s
                """,
                (normalized,),
            ).fetchone()
        return None if row is None else self._account(cast(tuple[object, ...], row))

    def by_id(self, account_id: str) -> HumanAccount | None:
        normalized = account_id.strip()
        with self._database._system_raw("auth") as raw:
            row = raw.execute(
                """
                SELECT account_id, email, password_hash, tenant_id, role,
                       unit_ids_json, enabled, session_epoch, platform_admin
                FROM fm_human_accounts WHERE account_id = %s
                """,
                (normalized,),
            ).fetchone()
        return None if row is None else self._account(cast(tuple[object, ...], row))

    def save(self, account: HumanAccount) -> None:
        if not isinstance(account, HumanAccount):
            raise ValueError("account must be HumanAccount")
        units_json = None if account.unit_ids is None else json.dumps(sorted(account.unit_ids))
        with self._database._system_raw("auth") as raw:
            try:
                raw.execute(
                    """
                    INSERT INTO fm_human_accounts (
                        account_id, email, password_hash, tenant_id, role, unit_ids_json,
                        enabled, session_epoch, platform_admin
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (account_id) DO UPDATE SET
                        email = EXCLUDED.email,
                        password_hash = EXCLUDED.password_hash,
                        tenant_id = EXCLUDED.tenant_id,
                        role = EXCLUDED.role,
                        unit_ids_json = EXCLUDED.unit_ids_json,
                        enabled = EXCLUDED.enabled,
                        session_epoch = EXCLUDED.session_epoch,
                        platform_admin = EXCLUDED.platform_admin
                    """,
                    (
                        account.account_id,
                        account.email,
                        account.password_hash,
                        account.tenant_id,
                        account.role.value,
                        units_json,
                        int(account.enabled),
                        account.session_epoch,
                        int(account.platform_admin),
                    ),
                )
                raw.commit()
            except IntegrityError as exc:
                raw.rollback()
                raise ValueError("email is already assigned to another account") from exc


class PostgresHumanAdministrationStore:
    """Atomic PostgreSQL adapter for tenant human-account administration."""

    def __init__(self, database: PostgresFiscalDatabase) -> None:
        self._database = database

    @staticmethod
    def _row_account(row: tuple[object, ...]) -> HumanAccount:
        return PostgresHumanAccountRepository._account(row)

    def by_email(self, email: str) -> HumanAccount | None:
        return PostgresHumanAccountRepository(self._database).by_email(email)

    def by_id(self, account_id: str) -> HumanAccount | None:
        return PostgresHumanAccountRepository(self._database).by_id(account_id)

    def list_for_tenant(self, tenant_id: str) -> tuple[HumanAccount, ...]:
        normalized = tenant_id.strip()
        with self._database._pool.connection() as raw:
            rows = raw.execute(
                """
                SELECT account_id, email, password_hash, tenant_id, role,
                       unit_ids_json, enabled, session_epoch, platform_admin
                FROM fm_human_accounts
                WHERE tenant_id = %s
                ORDER BY email, account_id
                """,
                (normalized,),
            ).fetchall()
        return tuple(self._row_account(cast(tuple[object, ...], row)) for row in rows)

    def command_target(self, tenant_id: str, correlation_id: str) -> tuple[str, str] | None:
        with self._database._pool.connection() as raw:
            row = raw.execute(
                """
                SELECT action, target_id
                FROM fm_control_plane_audit
                WHERE tenant_id = %s AND correlation_id = %s
                ORDER BY occurred_at, event_id
                LIMIT 1
                """,
                (tenant_id.strip(), correlation_id.strip()),
            ).fetchone()
        if row is None:
            return None
        return str(row[0]), str(row[1])

    @staticmethod
    def _claim_command(
        raw: Connection[Any],
        *,
        tenant_id: str,
        correlation_id: str,
    ) -> None:
        raw.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (tenant_id + "|" + correlation_id,),
        )
        previous = raw.execute(
            """
            SELECT event_id
            FROM fm_control_plane_audit
            WHERE tenant_id = %s AND correlation_id = %s
            LIMIT 1
            FOR UPDATE
            """,
            (tenant_id, correlation_id),
        ).fetchone()
        if previous is not None:
            raise HumanAdministrationConflictError("idempotency key was already used")

    @staticmethod
    def _append_audit(
        raw: Connection[Any],
        *,
        action: ControlPlaneAuditAction,
        account: HumanAccount,
        actor_id: str,
        correlation_id: str,
        occurred_at: datetime,
    ) -> None:
        raw.execute(
            """
            INSERT INTO fm_control_plane_audit (
                event_id, occurred_at, actor_id, action, target_type,
                target_id, correlation_id, tenant_id, unit_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL)
            """,
            (
                f"audit-{uuid4().hex}",
                occurred_at.isoformat(),
                actor_id,
                action.value,
                "human-account",
                account.account_id,
                correlation_id,
                account.tenant_id,
            ),
        )

    def create(
        self,
        account: HumanAccount,
        *,
        actor_id: str,
        correlation_id: str,
        occurred_at: datetime,
    ) -> HumanAccount:
        units_json = None if account.unit_ids is None else json.dumps(sorted(account.unit_ids))
        try:
            with self._database._pool.connection() as raw:
                with raw.transaction():
                    self._claim_command(
                        raw,
                        tenant_id=account.tenant_id,
                        correlation_id=correlation_id,
                    )
                    collision = raw.execute(
                        """
                        SELECT account_id
                        FROM fm_human_accounts
                        WHERE account_id = %s OR email = %s
                        LIMIT 1
                        FOR UPDATE
                        """,
                        (account.account_id, account.email),
                    ).fetchone()
                    if collision is not None:
                        raise HumanAdministrationConflictError("human account already exists")
                    raw.execute(
                        """
                        INSERT INTO fm_human_accounts (
                            account_id, email, password_hash, tenant_id, role, unit_ids_json,
                            enabled, session_epoch, platform_admin
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0)
                        """,
                        (
                            account.account_id,
                            account.email,
                            account.password_hash,
                            account.tenant_id,
                            account.role.value,
                            units_json,
                            int(account.enabled),
                            account.session_epoch,
                        ),
                    )
                    self._append_audit(
                        raw,
                        action=ControlPlaneAuditAction.HUMAN_ACCOUNT_CREATED,
                        account=account,
                        actor_id=actor_id,
                        correlation_id=correlation_id,
                        occurred_at=occurred_at,
                    )
        except IntegrityError as exc:
            raise HumanAdministrationConflictError("human account already exists") from exc
        return account

    def update(
        self,
        account: HumanAccount,
        *,
        expected_session_epoch: int,
        actor_id: str,
        correlation_id: str,
        occurred_at: datetime,
    ) -> HumanAccount:
        units_json = None if account.unit_ids is None else json.dumps(sorted(account.unit_ids))
        with self._database._pool.connection() as raw:
            with raw.transaction():
                self._claim_command(
                    raw,
                    tenant_id=account.tenant_id,
                    correlation_id=correlation_id,
                )
                current_row = raw.execute(
                    """
                    SELECT account_id, email, password_hash, tenant_id, role,
                           unit_ids_json, enabled, session_epoch, platform_admin
                    FROM fm_human_accounts
                    WHERE account_id = %s
                    FOR UPDATE
                    """,
                    (account.account_id,),
                ).fetchone()
                if current_row is None:
                    raise HumanAdministrationNotFoundError("human account was not found")
                current = self._row_account(cast(tuple[object, ...], current_row))
                if current.tenant_id != account.tenant_id:
                    raise HumanAdministrationNotFoundError("human account was not found")
                if current.platform_admin:
                    raise HumanAdministrationConflictError(
                        "platform authority cannot be changed by tenant admin"
                    )
                if current.session_epoch != expected_session_epoch:
                    raise HumanAdministrationConflictError("human account version changed")

                if (
                    current.role is PortalRole.OWNER
                    and current.enabled
                    and (account.role is not PortalRole.OWNER or not account.enabled)
                ):
                    owner_rows = raw.execute(
                        """
                        SELECT account_id
                        FROM fm_human_accounts
                        WHERE tenant_id = %s AND role = %s AND enabled = 1
                        FOR UPDATE
                        """,
                        (account.tenant_id, PortalRole.OWNER.value),
                    ).fetchall()
                    if not any(str(row[0]) != current.account_id for row in owner_rows):
                        raise HumanAdministrationConflictError(
                            "tenant must retain at least one enabled owner"
                        )

                changed = raw.execute(
                    """
                    UPDATE fm_human_accounts
                    SET role = %s,
                        unit_ids_json = %s,
                        enabled = %s,
                        session_epoch = %s
                    WHERE account_id = %s AND tenant_id = %s AND session_epoch = %s
                    """,
                    (
                        account.role.value,
                        units_json,
                        int(account.enabled),
                        account.session_epoch,
                        account.account_id,
                        account.tenant_id,
                        expected_session_epoch,
                    ),
                )
                if changed.rowcount != 1:
                    raise HumanAdministrationConflictError("human account version changed")
                raw.execute(
                    "UPDATE fm_web_sessions SET revoked = 1 WHERE account_id = %s",
                    (account.account_id,),
                )
                raw.execute(
                    "UPDATE fm_password_resets SET used = 1 WHERE account_id = %s AND used = 0",
                    (account.account_id,),
                )
                self._append_audit(
                    raw,
                    action=ControlPlaneAuditAction.HUMAN_ACCOUNT_UPDATED,
                    account=account,
                    actor_id=actor_id,
                    correlation_id=correlation_id,
                    occurred_at=occurred_at,
                )
        return account


class PostgresWebSessionRepository:
    def __init__(self, database: PostgresFiscalDatabase) -> None:
        self._database = database

    @staticmethod
    def _session(row: tuple[object, ...]) -> WebSessionRecord:
        return WebSessionRecord(
            session_id=str(row[0]),
            account_id=str(row[1]),
            session_token_sha256=str(row[2]),
            csrf_token_sha256=str(row[3]),
            session_epoch=int(cast(int, row[4])),
            created_at=datetime.fromisoformat(str(row[5])),
            expires_at=datetime.fromisoformat(str(row[6])),
            revoked=bool(int(cast(int, row[7]))),
        )

    def by_token_digest(self, session_token_sha256: str) -> WebSessionRecord | None:
        with self._database._system_raw("auth") as raw:
            row = raw.execute(
                """
                SELECT session_id, account_id, session_token_sha256, csrf_token_sha256,
                       session_epoch, created_at, expires_at, revoked
                FROM fm_web_sessions WHERE session_token_sha256 = %s
                """,
                (session_token_sha256,),
            ).fetchone()
        return None if row is None else self._session(cast(tuple[object, ...], row))

    def save(self, session: WebSessionRecord) -> None:
        if not isinstance(session, WebSessionRecord):
            raise ValueError("session must be WebSessionRecord")
        with self._database._system_raw("auth") as raw:
            raw.execute(
                """
                INSERT INTO fm_web_sessions (
                    session_id, account_id, session_token_sha256, csrf_token_sha256,
                    session_epoch, created_at, expires_at, revoked
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (session_id) DO UPDATE SET
                    account_id = EXCLUDED.account_id,
                    session_token_sha256 = EXCLUDED.session_token_sha256,
                    csrf_token_sha256 = EXCLUDED.csrf_token_sha256,
                    session_epoch = EXCLUDED.session_epoch,
                    created_at = EXCLUDED.created_at,
                    expires_at = EXCLUDED.expires_at,
                    revoked = EXCLUDED.revoked
                """,
                (
                    session.session_id,
                    session.account_id,
                    session.session_token_sha256,
                    session.csrf_token_sha256,
                    session.session_epoch,
                    session.created_at.isoformat(),
                    session.expires_at.isoformat(),
                    int(session.revoked),
                ),
            )
            raw.commit()

    def revoke(self, session_id: str) -> None:
        with self._database._system_raw("auth") as raw:
            raw.execute(
                "UPDATE fm_web_sessions SET revoked = 1 WHERE session_id = %s",
                (session_id.strip(),),
            )
            raw.commit()

    def revoke_account(self, account_id: str) -> None:
        with self._database._system_raw("auth") as raw:
            raw.execute(
                "UPDATE fm_web_sessions SET revoked = 1 WHERE account_id = %s",
                (account_id.strip(),),
            )
            raw.commit()


class PostgresPasswordResetRepository:
    def __init__(self, database: PostgresFiscalDatabase) -> None:
        self._database = database

    @staticmethod
    def _record(row: tuple[object, ...]) -> PasswordResetRecord:
        return PasswordResetRecord(
            reset_id=str(row[0]),
            account_id=str(row[1]),
            token_sha256=str(row[2]),
            created_at=datetime.fromisoformat(str(row[3])),
            expires_at=datetime.fromisoformat(str(row[4])),
            used=bool(int(cast(int, row[5]))),
        )

    def by_token_digest(self, token_sha256: str) -> PasswordResetRecord | None:
        with self._database._system_raw("auth") as raw:
            row = raw.execute(
                """
                SELECT reset_id, account_id, token_sha256, created_at, expires_at, used
                FROM fm_password_resets WHERE token_sha256 = %s
                """,
                (token_sha256,),
            ).fetchone()
        return None if row is None else self._record(cast(tuple[object, ...], row))

    def save(self, record: PasswordResetRecord) -> None:
        if not isinstance(record, PasswordResetRecord):
            raise ValueError("record must be PasswordResetRecord")
        with self._database._system_raw("auth") as raw:
            raw.execute(
                """
                INSERT INTO fm_password_resets (
                    reset_id, account_id, token_sha256, created_at, expires_at, used
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (reset_id) DO UPDATE SET
                    account_id = EXCLUDED.account_id,
                    token_sha256 = EXCLUDED.token_sha256,
                    created_at = EXCLUDED.created_at,
                    expires_at = EXCLUDED.expires_at,
                    used = EXCLUDED.used
                """,
                (
                    record.reset_id,
                    record.account_id,
                    record.token_sha256,
                    record.created_at.isoformat(),
                    record.expires_at.isoformat(),
                    int(record.used),
                ),
            )
            raw.commit()

    def mark_used(self, reset_id: str) -> None:
        with self._database._system_raw("auth") as raw:
            raw.execute(
                "UPDATE fm_password_resets SET used = 1 WHERE reset_id = %s",
                (reset_id.strip(),),
            )
            raw.commit()

    def invalidate_account(self, account_id: str) -> None:
        with self._database._system_raw("auth") as raw:
            raw.execute(
                """
                UPDATE fm_password_resets
                SET used = 1
                WHERE account_id = %s AND used = 0
                """,
                (account_id.strip(),),
            )
            raw.commit()


def production_database_from_env(
    environ: Iterable[tuple[str, str]] | None = None,
) -> PostgresFiscalDatabase:
    """Build production persistence from environment, failing closed on SQLite."""

    values = dict(os.environ.items() if environ is None else environ)
    backend = values.get("NFCORE_PERSISTENCE_BACKEND", "").strip().casefold()
    if backend != "postgres":
        raise PersistenceStateError("production persistence backend must be postgres")
    dsn = values.get("NFCORE_DATABASE_URL", "").strip()
    if not dsn:
        raise PersistenceStateError("NFCORE_DATABASE_URL is required for PostgreSQL")
    return PostgresFiscalDatabase(dsn)
