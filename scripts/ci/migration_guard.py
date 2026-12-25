"""Govern schema migration execution for staging and production runtimes."""

from __future__ import annotations

import argparse
import hashlib
import os
import re

from kordena_fiscal.persistence.bling_installation_schema import (
    BLING_INSTALLATION_NAME,
    BLING_INSTALLATION_SCHEMA,
    BLING_INSTALLATION_VERSION,
)
from kordena_fiscal.persistence.bling_worker_policy_schema import (
    BLING_WORKER_POLICY_NAME,
    BLING_WORKER_POLICY_SCHEMA,
    BLING_WORKER_POLICY_VERSION,
)
from kordena_fiscal.persistence.cakto import (
    CAKTO_SCHEMA_NAME,
    CAKTO_SCHEMA_STATEMENTS,
    CAKTO_SCHEMA_VERSION,
    postgres_cakto_commercial_database,
)
from kordena_fiscal.persistence.cognitive_quota_schema import (
    COGNITIVE_QUOTA_NAME,
    COGNITIVE_QUOTA_SCHEMA,
    COGNITIVE_QUOTA_VERSION,
)
from kordena_fiscal.persistence.command_commercial_schema import (
    COMMAND_COMMERCIAL_NAME,
    COMMAND_COMMERCIAL_SCHEMA,
    COMMAND_COMMERCIAL_VERSION,
)
from kordena_fiscal.persistence.commercial_period_schema import (
    COMMERCIAL_PERIOD_NAME,
    COMMERCIAL_PERIOD_SCHEMA,
    COMMERCIAL_PERIOD_VERSION,
)
from kordena_fiscal.persistence.customer_configuration_schema import (
    CUSTOMER_CONFIGURATION_NAME,
    CUSTOMER_CONFIGURATION_SCHEMA,
    CUSTOMER_CONFIGURATION_VERSION,
)
from kordena_fiscal.persistence.economy_schema import (
    ECONOMY_NAME,
    ECONOMY_SCHEMA,
    ECONOMY_VERSION,
)
from kordena_fiscal.persistence.fiscal_production_grant_schema import (
    FISCAL_PRODUCTION_GRANTS_FLAG,
    FISCAL_PRODUCTION_GRANTS_NAME,
    FISCAL_PRODUCTION_GRANTS_SCHEMA,
    FISCAL_PRODUCTION_GRANTS_VERSION,
)
from kordena_fiscal.persistence.fiscal_scope_schema import (
    FISCAL_SCOPE_NAME,
    FISCAL_SCOPE_SCHEMA,
    FISCAL_SCOPE_VERSION,
)
from kordena_fiscal.persistence.human_mfa_schema import (
    HUMAN_MFA_NAME,
    HUMAN_MFA_SCHEMA,
    HUMAN_MFA_VERSION,
)
from kordena_fiscal.persistence.iron_a1_delegation import (
    A1_DELEGATION_NAME,
    A1_DELEGATION_RENAME_NAME,
    A1_DELEGATION_RENAME_SCHEMA,
    A1_DELEGATION_RENAME_VERSION,
    A1_DELEGATION_SCHEMA,
    A1_DELEGATION_VERSION,
)
from kordena_fiscal.persistence.nfse_dps_numbering_schema import (
    NFSE_DPS_NUMBERING_NAME,
    NFSE_DPS_NUMBERING_SCHEMA,
    NFSE_DPS_NUMBERING_VERSION,
)
from kordena_fiscal.persistence.postgres import (
    _COMMERCIAL_ACQUISITION_SCHEMA,
    _COMMERCIAL_CLAIM_SCHEMA,
    _COMMERCIAL_FULFILLMENT_SCHEMA,
    _COMMERCIAL_LIFECYCLE_SCHEMA,
    _COMMERCIAL_RELEASE_SCHEMA,
    _PRICING_SCHEMA,
    PostgresFiscalDatabase,
    schema_maintenance,
)
from kordena_fiscal.persistence.public_trial_rate_schema import (
    PUBLIC_TRIAL_RATE_NAME,
    PUBLIC_TRIAL_RATE_SCHEMA,
    PUBLIC_TRIAL_RATE_VERSION,
)
from kordena_fiscal.persistence.recovery_authority_schema import (
    RECOVERY_AUTHORITY_NAME,
    RECOVERY_AUTHORITY_SCHEMA,
    RECOVERY_AUTHORITY_VERSION,
)
from kordena_fiscal.persistence.secret_binding_schema import (
    SECRET_BINDING_NAME,
    SECRET_BINDING_SCHEMA,
    SECRET_BINDING_VERSION,
)
from kordena_fiscal.persistence.sqlite import _MIGRATIONS
from kordena_fiscal.persistence.tenant_rls_schema import (
    TENANT_RLS_A1_DELEGATION_SCHEMA,
    TENANT_RLS_BLING_SCHEMA,
    TENANT_RLS_MFA_SCHEMA,
    TENANT_RLS_NAME,
    TENANT_RLS_SCHEMA,
    TENANT_RLS_VERSION,
)

_DESTRUCTIVE = re.compile(
    r"\b(?:DROP\s+(?:TABLE|SCHEMA|DATABASE|COLUMN)|TRUNCATE|DELETE\s+FROM)\b",
    re.IGNORECASE,
)
# Migration 5 predates WP-WEB-09 and was already certified. Its destructive step is
# fingerprint-pinned so changing it, or adding any new destructive migration, fails closed.
_APPROVED_LEGACY_DESTRUCTIVE = {
    (
        5,
        "51652667759562a46b810dde224253444c5dc93916a601dc36205d3f4a8441d5",
    ),
}


def _statement_fingerprint(statement: str) -> str:
    normalized = " ".join(statement.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _reject_unapproved_destructive(
    *,
    version: int,
    name: str,
    statements: tuple[str, ...],
) -> None:
    for statement in statements:
        if not _DESTRUCTIVE.search(statement):
            continue
        fingerprint = _statement_fingerprint(statement)
        if (version, fingerprint) not in _APPROVED_LEGACY_DESTRUCTIVE:
            raise RuntimeError(f"destructive migration blocked: version={version} name={name}")


def validate_policy() -> tuple[int, ...]:
    versions = tuple(migration.version for migration in _MIGRATIONS) + (
        PostgresFiscalDatabase.HUMAN_MIGRATION_VERSION,
        PostgresFiscalDatabase.PRICING_MIGRATION_VERSION,
        PostgresFiscalDatabase.COMMERCIAL_RELEASE_MIGRATION_VERSION,
        PostgresFiscalDatabase.COMMERCIAL_FULFILLMENT_MIGRATION_VERSION,
        PostgresFiscalDatabase.COMMERCIAL_CLAIM_MIGRATION_VERSION,
        PostgresFiscalDatabase.COMMERCIAL_ACQUISITION_MIGRATION_VERSION,
        PostgresFiscalDatabase.COMMERCIAL_LIFECYCLE_MIGRATION_VERSION,
        FISCAL_SCOPE_VERSION,
        CUSTOMER_CONFIGURATION_VERSION,
        COMMAND_COMMERCIAL_VERSION,
        COMMERCIAL_PERIOD_VERSION,
        SECRET_BINDING_VERSION,
        PUBLIC_TRIAL_RATE_VERSION,
        COGNITIVE_QUOTA_VERSION,
        BLING_INSTALLATION_VERSION,
        BLING_WORKER_POLICY_VERSION,
        NFSE_DPS_NUMBERING_VERSION,
        A1_DELEGATION_VERSION,
        HUMAN_MFA_VERSION,
        ECONOMY_VERSION,
        RECOVERY_AUTHORITY_VERSION,
        TENANT_RLS_VERSION,
        A1_DELEGATION_RENAME_VERSION,
        FISCAL_PRODUCTION_GRANTS_VERSION,
    )
    if versions != tuple(range(1, max(versions) + 1)):
        raise RuntimeError(f"migration versions must be contiguous from 1: {versions!r}")

    for migration in _MIGRATIONS:
        _reject_unapproved_destructive(
            version=migration.version,
            name=migration.name,
            statements=migration.statements,
        )
    _reject_unapproved_destructive(
        version=PostgresFiscalDatabase.PRICING_MIGRATION_VERSION,
        name=PostgresFiscalDatabase.PRICING_MIGRATION_NAME,
        statements=_PRICING_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=PostgresFiscalDatabase.COMMERCIAL_RELEASE_MIGRATION_VERSION,
        name=PostgresFiscalDatabase.COMMERCIAL_RELEASE_MIGRATION_NAME,
        statements=_COMMERCIAL_RELEASE_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=PostgresFiscalDatabase.COMMERCIAL_FULFILLMENT_MIGRATION_VERSION,
        name=PostgresFiscalDatabase.COMMERCIAL_FULFILLMENT_MIGRATION_NAME,
        statements=_COMMERCIAL_FULFILLMENT_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=PostgresFiscalDatabase.COMMERCIAL_CLAIM_MIGRATION_VERSION,
        name=PostgresFiscalDatabase.COMMERCIAL_CLAIM_MIGRATION_NAME,
        statements=_COMMERCIAL_CLAIM_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=PostgresFiscalDatabase.COMMERCIAL_ACQUISITION_MIGRATION_VERSION,
        name=PostgresFiscalDatabase.COMMERCIAL_ACQUISITION_MIGRATION_NAME,
        statements=_COMMERCIAL_ACQUISITION_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=PostgresFiscalDatabase.COMMERCIAL_LIFECYCLE_MIGRATION_VERSION,
        name=PostgresFiscalDatabase.COMMERCIAL_LIFECYCLE_MIGRATION_NAME,
        statements=_COMMERCIAL_LIFECYCLE_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=FISCAL_SCOPE_VERSION,
        name=FISCAL_SCOPE_NAME,
        statements=FISCAL_SCOPE_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=CAKTO_SCHEMA_VERSION,
        name=CAKTO_SCHEMA_NAME,
        statements=CAKTO_SCHEMA_STATEMENTS,
    )
    _reject_unapproved_destructive(
        version=CUSTOMER_CONFIGURATION_VERSION,
        name=CUSTOMER_CONFIGURATION_NAME,
        statements=CUSTOMER_CONFIGURATION_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=COMMAND_COMMERCIAL_VERSION, name=COMMAND_COMMERCIAL_NAME,
        statements=COMMAND_COMMERCIAL_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=COMMERCIAL_PERIOD_VERSION, name=COMMERCIAL_PERIOD_NAME,
        statements=COMMERCIAL_PERIOD_SCHEMA,
    )
    _reject_unapproved_destructive(version=SECRET_BINDING_VERSION,
        name=SECRET_BINDING_NAME, statements=SECRET_BINDING_SCHEMA)
    _reject_unapproved_destructive(
        version=PUBLIC_TRIAL_RATE_VERSION,
        name=PUBLIC_TRIAL_RATE_NAME,
        statements=PUBLIC_TRIAL_RATE_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=COGNITIVE_QUOTA_VERSION,
        name=COGNITIVE_QUOTA_NAME,
        statements=COGNITIVE_QUOTA_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=BLING_INSTALLATION_VERSION,
        name=BLING_INSTALLATION_NAME,
        statements=BLING_INSTALLATION_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=BLING_WORKER_POLICY_VERSION,
        name=BLING_WORKER_POLICY_NAME,
        statements=BLING_WORKER_POLICY_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=NFSE_DPS_NUMBERING_VERSION,
        name=NFSE_DPS_NUMBERING_NAME,
        statements=NFSE_DPS_NUMBERING_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=A1_DELEGATION_VERSION,
        name=A1_DELEGATION_NAME,
        statements=A1_DELEGATION_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=HUMAN_MFA_VERSION,
        name=HUMAN_MFA_NAME,
        statements=HUMAN_MFA_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=ECONOMY_VERSION,
        name=ECONOMY_NAME,
        statements=ECONOMY_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=RECOVERY_AUTHORITY_VERSION,
        name=RECOVERY_AUTHORITY_NAME,
        statements=RECOVERY_AUTHORITY_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=A1_DELEGATION_RENAME_VERSION,
        name=A1_DELEGATION_RENAME_NAME,
        statements=A1_DELEGATION_RENAME_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=FISCAL_PRODUCTION_GRANTS_VERSION,
        name=FISCAL_PRODUCTION_GRANTS_NAME,
        statements=FISCAL_PRODUCTION_GRANTS_SCHEMA,
    )
    _reject_unapproved_destructive(
        version=TENANT_RLS_VERSION,
        name=TENANT_RLS_NAME,
        statements=(
            *TENANT_RLS_SCHEMA, *TENANT_RLS_A1_DELEGATION_SCHEMA,
            *TENANT_RLS_BLING_SCHEMA, *TENANT_RLS_MFA_SCHEMA,
        ),
    )
    print(
        "migration policy: PASS "
        f"versions={','.join(str(item) for item in versions)} "
        f"cakto_schema={CAKTO_SCHEMA_VERSION}"
    )
    return versions


def _require_apply_approval(environment: str) -> None:
    if os.getenv("NFCORE_SCHEMA_MIGRATION_APPROVED", "").casefold() != "true":
        raise RuntimeError(
            "schema migration blocked: NFCORE_SCHEMA_MIGRATION_APPROVED=true required"
        )
    production_approval = os.getenv("NFCORE_PRODUCTION_APPROVAL")
    if environment == "production" and production_approval != "PRODUCTION_APPROVED":
        raise RuntimeError(
            "production migration blocked: NFCORE_PRODUCTION_APPROVAL=PRODUCTION_APPROVED required"
        )



def _mfa_enabled() -> bool:
    return os.getenv("NFCORE_HUMAN_MFA", "").strip().casefold() == "enabled"


def _economy_enabled() -> bool:
    return os.getenv("NFCORE_ECONOMY_ENABLED") == "true"


def _tenant_rls_enabled() -> bool:
    return os.getenv("NFCORE_TENANT_RLS_ENABLED") == "true"


def _fiscal_production_grants_enabled() -> bool:
    return os.getenv(FISCAL_PRODUCTION_GRANTS_FLAG, "").strip().casefold() == "enabled"


def _active_versions(versions: tuple[int, ...]) -> tuple[int, ...]:
    optional = {
        HUMAN_MFA_VERSION: _mfa_enabled(),
        ECONOMY_VERSION: _economy_enabled(),
        RECOVERY_AUTHORITY_VERSION: _economy_enabled(),
        TENANT_RLS_VERSION: _tenant_rls_enabled(),
        FISCAL_PRODUCTION_GRANTS_VERSION: _fiscal_production_grants_enabled(),
    }
    return tuple(v for v in versions if optional.get(v, True))


def _check_installed_schema(
    database: PostgresFiscalDatabase, installed: tuple[int, ...],
) -> None:
    # During approved upgrades, validate the installed source rather than
    # demanding an optional target migration before it has been applied.
    bling = BLING_WORKER_POLICY_VERSION in installed
    # Validate the installed tenant RLS state, never the optional target v27.
    rls: dict[str, bool] = {}  # optional keyword arguments, only when relevant
    if _tenant_rls_enabled() or TENANT_RLS_VERSION in installed:
        rls["require_tenant_rls"] = TENANT_RLS_VERSION in installed
    # A source that still waits for the additive v28 rename is a valid upgrade
    # source for the planner/apply; services never accept it.
    if (
        A1_DELEGATION_VERSION in installed
        and A1_DELEGATION_RENAME_VERSION not in installed
    ):
        rls["allow_pending_a1_rename"] = True
    # Validate the installed v29 state, never the optional target v29.
    if (
        _fiscal_production_grants_enabled()
        or FISCAL_PRODUCTION_GRANTS_VERSION in installed
    ):
        rls["require_fiscal_production_grants"] = (
            FISCAL_PRODUCTION_GRANTS_VERSION in installed
        )
    if _mfa_enabled() or _economy_enabled():
        database.require_current_schema(
            require_bling=bling,
            require_mfa=HUMAN_MFA_VERSION in installed,
            require_economy=ECONOMY_VERSION in installed,
            allow_legacy_economy=(
                ECONOMY_VERSION in installed and RECOVERY_AUTHORITY_VERSION not in installed
            ),
            **rls,
        )
    else:
        database.require_current_schema(require_bling=bling, **rls)


def _known_fiscal_schemas() -> tuple[tuple[int, ...], ...]:
    """Exact migration boundaries; Bling 20/21 is an independent pair."""
    baseline = tuple(range(1, COGNITIVE_QUOTA_VERSION + 1))
    bling = tuple(range(1, BLING_WORKER_POLICY_VERSION + 1))
    dps = (*baseline, NFSE_DPS_NUMBERING_VERSION)
    dps_bling = (*bling, NFSE_DPS_NUMBERING_VERSION)
    a1 = (*dps, A1_DELEGATION_VERSION)
    a1_bling = (*dps_bling, A1_DELEGATION_VERSION)
    known = (baseline, bling, dps, dps_bling, a1, a1_bling)
    if _economy_enabled():
        # An existing economy-only installation can later add optional MFA.
        known = (
            *known, (*a1, ECONOMY_VERSION), (*a1_bling, ECONOMY_VERSION),
            (*a1, ECONOMY_VERSION, RECOVERY_AUTHORITY_VERSION),
            (*a1_bling, ECONOMY_VERSION, RECOVERY_AUTHORITY_VERSION),
        )
    if _mfa_enabled():
        known = (*known, (*a1, HUMAN_MFA_VERSION), (*a1_bling, HUMAN_MFA_VERSION))
        if _economy_enabled():
            known = (
                *known, (*a1, HUMAN_MFA_VERSION, ECONOMY_VERSION),
                (*a1_bling, HUMAN_MFA_VERSION, ECONOMY_VERSION),
                (*a1, HUMAN_MFA_VERSION, ECONOMY_VERSION, RECOVERY_AUTHORITY_VERSION),
                (*a1_bling, HUMAN_MFA_VERSION, ECONOMY_VERSION, RECOVERY_AUTHORITY_VERSION),
            )
    if _tenant_rls_enabled():
        # Additive tenant RLS v27 on top of every A1-based boundary, keeping
        # the (plain, Bling) pair order so the release boundary stays last.
        known = (*known, *(
            (*schema, TENANT_RLS_VERSION) for schema in known
            if A1_DELEGATION_VERSION in schema
        ))
    # Additive v28 (host-neutral A1 delegation table) completes every A1-based
    # boundary. Sources without it stay known as upgrade sources; the release
    # boundaries (the last pair) carry it.
    known = (*known, *(
        (*schema, A1_DELEGATION_RENAME_VERSION) for schema in known
        if A1_DELEGATION_VERSION in schema
    ))
    if _fiscal_production_grants_enabled():
        # Opt-in v29 (governed fiscal production grants) on top of every v28
        # boundary; appended last so the release pair becomes the v29 pair.
        known = (*known, *(
            (*schema, FISCAL_PRODUCTION_GRANTS_VERSION) for schema in known
            if A1_DELEGATION_RENAME_VERSION in schema
        ))
    return known


def _release_schemas(*, enable_bling: bool) -> tuple[tuple[int, ...], ...]:
    """v23 release boundary; additive MFA v24 only when NFCORE_HUMAN_MFA=enabled."""
    current, current_bling = _known_fiscal_schemas()[-2:]
    return (current_bling,) if enable_bling else (current, current_bling)


def plan_staging() -> None:
    """Read-only plan using the canonical migration authorities.

    An unknown, out-of-order or newer installed version is NOT safe to upgrade.
    Missing Cakto tracking table is the expected uninitialized Cakto state.
    """
    expected = _active_versions(validate_policy())
    if os.getenv("NFCORE_ENVIRONMENT") != "staging":
        raise RuntimeError("schema preflight is restricted to staging")
    if os.getenv("RAILWAY_SERVICE_ID", "").strip():
        raise RuntimeError("schema preflight must execute outside service startup")
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("schema preflight requires DATABASE_URL")
    database = PostgresFiscalDatabase(dsn)
    try:
        before = database.applied_migrations()
        valid_sequences = _known_fiscal_schemas()
        if not any(before == variant[:len(before)] for variant in valid_sequences):
            raise RuntimeError("schema preflight blocked: unexpected fiscal migration sequence")
        with database.connection() as connection:
            available = connection.execute(
                "SELECT to_regclass('public.fm_cakto_schema_migrations')"
            ).fetchone()
            if available is None:
                raise RuntimeError("schema preflight blocked: PostgreSQL catalog unavailable")
            if available[0] is None:
                cakto = ()
            else:
                rows = connection.execute(
                    "SELECT version FROM fm_cakto_schema_migrations ORDER BY version"
                ).fetchall()
                cakto = tuple(int(row[0]) for row in rows)
        expected_cakto = tuple(range(1, CAKTO_SCHEMA_VERSION + 1))
        if cakto != expected_cakto[:len(cakto)]:
            raise RuntimeError("schema preflight blocked: unexpected Cakto migration sequence")
    finally:
        database.close()
    print(
        "schema preflight: PASS READ_ONLY "
        f"fiscal_installed={before} fiscal_pending={tuple(v for v in expected if v not in before)} "
        f"cakto_installed={cakto} cakto_pending={expected_cakto[len(cakto):]}"
    )



def _assert_cakto_current(database: PostgresFiscalDatabase) -> None:
    """Check Cakto migration tracking without applying DDL or DML."""
    with database.connection() as connection:
        row = connection.execute(
            "SELECT to_regclass('public.fm_cakto_schema_migrations')"
        ).fetchone()
        if row is None or row[0] is None:
            raise RuntimeError("production schema has missing Cakto tracking table")
        rows = connection.execute(
            "SELECT version FROM fm_cakto_schema_migrations ORDER BY version"
        ).fetchall()
    cakto = tuple(int(item[0]) for item in rows)
    if cakto != tuple(range(1, CAKTO_SCHEMA_VERSION + 1)):
        raise RuntimeError("production schema has pending/drifted Cakto migrations")


def plan_production_bling() -> None:
    """Read-only plan for Bling, DPS v22 and delegated A1 v23.

    The Bling 20/21 pair remains optional; v23 follows v22. Partial Bling,
    gaps, drift, missing tables and Cakto mismatch fail closed before DDL.
    """
    expected = validate_policy()
    if os.getenv("NFCORE_ENVIRONMENT") != "production":
        raise RuntimeError("Bling production plan requires production environment")
    if os.getenv("RAILWAY_SERVICE_ID", "").strip():
        raise RuntimeError("Bling production plan must execute outside service startup")
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("Bling production plan requires DATABASE_URL")
    expected = _active_versions(expected)
    if expected != _active_versions(tuple(range(1, A1_DELEGATION_RENAME_VERSION + 1))):
        raise RuntimeError("Bling production migration policy changed unexpectedly")
    database = PostgresFiscalDatabase(dsn)
    try:
        installed = database.applied_migrations()
        if installed not in _known_fiscal_schemas():
            raise RuntimeError("Bling production migration plan blocked: drift or partial schema")
        _check_installed_schema(database, installed)
        _assert_cakto_current(database)
    finally:
        database.close()
    pending = tuple(version for version in expected if version not in installed)
    print(
        "Bling production migration plan: PASS READ_ONLY "
        f"installed={','.join(map(str, installed))} "
        f"pending={','.join(map(str, pending)) or 'NONE'} "
        "approval_required=true; no DDL executed"
    )


def assert_current_production() -> None:
    """Read-only gate: permit a code-only deploy only with exact current schema.

    This command never runs migrations. Pending or drifted schemas require
    separately approved migration workflow before any deploy.
    """
    validate_policy()
    if os.getenv("NFCORE_ENVIRONMENT") != "production":
        raise RuntimeError("production schema assertion requires production environment")
    if os.getenv("RAILWAY_SERVICE_ID", "").strip():
        raise RuntimeError("production schema assertion must run outside service startup")
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("production schema assertion requires DATABASE_URL")
    database = PostgresFiscalDatabase(dsn)
    try:
        before = database.applied_migrations()
        # The deployed NFCore now contains native DPS issuance. The previous
        # legacy 1..19 / Bling 1..21 allowances could report a false PASS
        # without the durable DPS v22 tables; production would then accept
        # code that cannot reserve a canonical NFS-e series.
        # This check is read-only: migrations must be approved separately.
        enable_bling = os.getenv("NFCORE_BLING_INSTALLATIONS_ENABLED") == "true"
        ready = _release_schemas(enable_bling=enable_bling)
        if before not in ready:
            raise RuntimeError(
                "production schema has pending/drifted fiscal migrations; "
                "DPS v22 required; A1 delegation v23 and its v28 rename required "
                "for this release"
            )
        # Verify the installed catalogs, including optional Bling when
        # present. The adapter performs only SELECT catalog queries.
        database.require_current_schema(
            require_bling=BLING_WORKER_POLICY_VERSION in before
        )
        _assert_cakto_current(database)
    finally:
        database.close()
    print("production schema: PASS READ_ONLY CURRENT; no migration needed")


def apply() -> None:
    validate_policy()
    environment = os.getenv("NFCORE_ENVIRONMENT", "").strip().casefold()
    if environment not in {"staging", "production"}:
        raise RuntimeError("schema migration apply is restricted to staging/production profiles")
    # Railway service preDeployCommand must not be a second migration authority.
    # Only the external governed orchestrator, after a proven backup, may apply.
    if os.getenv("RAILWAY_SERVICE_ID", "").strip():
        raise RuntimeError(
            "schema migration blocked: Railway service preDeploy is not an authorized executor"
        )
    _require_apply_approval(environment)
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        raise RuntimeError("schema migration blocked: DATABASE_URL is required")

    database = PostgresFiscalDatabase(dsn)
    try:
        before = database.applied_migrations()
        enable_bling = os.getenv("NFCORE_BLING_INSTALLATIONS_ENABLED") == "true"
        if environment == "production":
            # Production is never a fresh-install/repair target, regardless of
            # the optional Bling flag. Check the exact source before DDL.
            if before not in _known_fiscal_schemas():
                raise RuntimeError(
                    "production migration blocked: partial or drifted schema"
                )
            _check_installed_schema(database, before)
            _assert_cakto_current(database)
        rls_role: str | None = None
        system_role: str | None = None
        if _tenant_rls_enabled():
            rls_role = os.getenv("NFCORE_TENANT_RLS_RUNTIME_ROLE", "").strip() or None
            system_role = os.getenv("NFCORE_TENANT_RLS_SYSTEM_ROLE", "").strip() or None
            if rls_role is None or system_role is None:
                raise RuntimeError(
                    "tenant RLS migration requires restricted runtime and system roles"
                )
        if _economy_enabled():
            runtime_role = os.getenv("NFCORE_ECONOMY_RUNTIME_ROLE", "").strip()
            if not runtime_role:
                raise RuntimeError("economy migration requires a restricted runtime role")
            applied = database.initialize(
                enable_bling=enable_bling, enable_mfa=_mfa_enabled(),
                enable_economy=True, economy_runtime_role=runtime_role,
                enable_tenant_rls=_tenant_rls_enabled(), tenant_rls_runtime_role=rls_role,
                tenant_rls_system_role=system_role,
                enable_fiscal_production_grants=_fiscal_production_grants_enabled(),
            )
        else:
            applied = database.initialize(
                enable_bling=enable_bling, enable_mfa=_mfa_enabled(),
                enable_tenant_rls=_tenant_rls_enabled(), tenant_rls_runtime_role=rls_role,
                tenant_rls_system_role=system_role,
                enable_fiscal_production_grants=_fiscal_production_grants_enabled(),
            )
        after = database.require_current_schema(
            require_bling=enable_bling or BLING_WORKER_POLICY_VERSION in before
        )
        if after not in _release_schemas(enable_bling=enable_bling):
            raise RuntimeError(
                "schema migration did not reach the exact v22/v23/v28/v29 release boundary"
            )
        cakto = postgres_cakto_commercial_database(database)
        cakto_changed = cakto.initialize()
        cakto_versions = cakto.require_current_schema()
    finally:
        database.close()
    print(
        "schema migration: PASS "
        f"environment={environment} before={before} applied={applied} after={after} "
        f"cakto_changed={cakto_changed} cakto_versions={cakto_versions}"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check-policy", action="store_true")
    action.add_argument("--plan-staging", action="store_true")
    action.add_argument("--plan-production-bling", action="store_true")
    action.add_argument("--assert-current-production", action="store_true")
    action.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    # The governed migration tool is the only schema-owner path (see
    # kordena_fiscal.persistence.postgres.schema_maintenance); services never are.
    with schema_maintenance():
        if args.check_policy:
            validate_policy()
        elif args.plan_staging:
            plan_staging()
        elif args.assert_current_production:
            assert_current_production()
        elif args.plan_production_bling:
            plan_production_bling()
        else:
            apply()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
