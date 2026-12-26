"""P0 tenant RLS v27: FORCE row level security keyed on SET LOCAL app.tenant_id.

Real PostgreSQL proof of isolation between Tenant A and Tenant B for read,
write, update and delete, and of fail-closed denial when ``app.tenant_id`` is
not set. The CI database role is a superuser (it bypasses RLS by design), so
every assertion runs under a freshly created NOSUPERUSER NOBYPASSRLS role that
does not own the tables.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.persistence.human_mfa_schema import HUMAN_MFA_VERSION
from kordena_fiscal.persistence.ports import PersistenceStateError
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.persistence.tenant_rls_schema import (
    ALL_TENANT_TABLES,
    BLING_TABLES,
    CHILD_TENANT_TABLES,
    CORE_TABLES,
    DIRECT_TENANT_TABLES,
    MFA_TABLES,
    NON_TENANT_TABLES,
    TENANT_POLICY,
    TENANT_RLS_NAME,
    TENANT_RLS_SCHEMA,
    TENANT_RLS_VERSION,
    TENANT_SETTING,
)

TENANT_A = "tenant-a"
TENANT_B = "tenant-b"


def test_tenant_rls_migration_is_additive_and_covers_every_table() -> None:
    assert TENANT_RLS_VERSION == 27
    assert TENANT_RLS_NAME == "p0_tenant_rls_force"
    assert len(set(ALL_TENANT_TABLES)) == len(ALL_TENANT_TABLES)
    assert not set(ALL_TENANT_TABLES) & set(NON_TENANT_TABLES)
    assert not any(table.startswith(("fm_economy_", "fm_dp_")) for table in ALL_TENANT_TABLES)
    for table in CORE_TABLES:
        statements = [s for s in TENANT_RLS_SCHEMA if re.search(rf"\b{table}\b", s)]
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in statements
        assert f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY" in statements
        prefix = f"CREATE POLICY {TENANT_POLICY} ON {table} FOR ALL "
        policy = [s for s in statements if s.startswith(prefix)]
        assert len(policy) == 1
        assert f"current_setting('{TENANT_SETTING}', true)" in policy[0]
        assert "WITH CHECK" in policy[0]
    destructive = re.compile(r"\b(DROP|TRUNCATE|DELETE|DISABLE|NO FORCE)\b", re.IGNORECASE)
    assert not any(destructive.search(statement) for statement in TENANT_RLS_SCHEMA)


def test_migration_guard_registers_v27_contiguously(monkeypatch: pytest.MonkeyPatch) -> None:
    import runpy
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "migration_guard.py"
    guard = runpy.run_path(str(script))
    # v27 stays registered; the additive v28 (A1 delegation rename) and the
    # opt-in v29 (governed fiscal production grants) follow it.
    assert guard["validate_policy"]()[-3:] == (TENANT_RLS_VERSION, 28, 29)
    monkeypatch.delenv("NFCORE_FISCAL_PRODUCTION_GRANTS_DB", raising=False)
    monkeypatch.delenv("NFCORE_TENANT_RLS_ENABLED", raising=False)
    assert TENANT_RLS_VERSION not in guard["_active_versions"]((25, 26, 27))
    monkeypatch.setenv("NFCORE_TENANT_RLS_ENABLED", "true")
    assert TENANT_RLS_VERSION in guard["_active_versions"]((25, 26, 27))
    assert all(
        schema[-2:] == (TENANT_RLS_VERSION, 28)
        for schema in guard["_known_fiscal_schemas"]()[-2:]
    )


def _sandbox_dsn(dsn: str, schema_name: str) -> str:
    uri = urlsplit(dsn)
    query = dict(parse_qsl(uri.query, keep_blank_values=True))
    query["options"] = f"-c search_path={schema_name}"
    return urlunsplit(uri._replace(query=urlencode(query, quote_via=quote)))


@pytest.fixture
def rls_database() -> Iterator[tuple[PostgresFiscalDatabase, str, str]]:
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for tenant RLS proof")
    suffix = uuid4().hex
    schema_name = "tenant_rls_" + suffix
    role = "tenant_rls_role_" + suffix
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(
            sql.Identifier(role)
        ))
        # Migration-layer proof with a sandboxed role; runtime enforcement through the
        # access-scoped pool is proven in tests/runtime/test_p0_tenant_rls_runtime_postgres.py.
        database = PostgresFiscalDatabase(
            _sandbox_dsn(dsn, schema_name), max_pool_size=1, enforce_tenant_rls=False,
        )
        try:
            yield database, schema_name, role
        finally:
            database.close()
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))
            admin.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


def _seed_tenant(conn, tenant: str) -> None:
    """Write one row per representative table through the tenant-scoped role."""
    conn.execute(
        "INSERT INTO fm_control_plane_organizations (tenant_id, legal_name) VALUES (?, ?)",
        (tenant, f"Empresa {tenant}"),
    )
    conn.execute(
        "INSERT INTO fm_fiscal_outbox (entry_id, host_namespace, tenant_id, unit_id, "
        "environment, correlation_id, operation, deduplication_key, payload, payload_sha256, "
        "created_at, available_at, status, attempt_count) "
        "VALUES (?, 'fm-nfcore', ?, 'unit', 'homologation', 'corr', 'emit', ?, ?, ?, "
        "'2026-12-21T00:00:00Z', '2026-12-21T00:00:00Z', 'pending', 0)",
        (f"outbox-{tenant}", tenant, f"dedup-{tenant}", b"{}", "0" * 64),
    )
    conn.execute(
        "INSERT INTO fm_fiscal_outbox_ordering (entry_id, ordering_key) VALUES (?, ?)",
        (f"outbox-{tenant}", f"order-{tenant}"),
    )
    conn.execute(
        "INSERT INTO fm_human_accounts (account_id, email, password_hash, tenant_id, role, "
        "unit_ids_json, enabled, session_epoch, platform_admin) "
        "VALUES (?, ?, 'synthetic-hash', ?, 'owner', '[]', 1, 0, 0)",
        (f"account-{tenant}", f"{tenant}@example.test", tenant),
    )
    conn.execute(
        "INSERT INTO fm_web_sessions (session_id, account_id, session_token_sha256, "
        "csrf_token_sha256, session_epoch, created_at, expires_at, revoked) "
        "VALUES (?, ?, ?, ?, 0, '2026-12-21T00:00:00Z', '2026-12-22T00:00:00Z', 0)",
        (f"session-{tenant}", f"account-{tenant}", f"token-{tenant}", f"csrf-{tenant}"),
    )
    conn.execute(
        "INSERT INTO fm_secret_bindings (reference_id, revision, metadata_json) VALUES (?, 1, ?)",
        (f"secret-{tenant}", json.dumps({"tenant_id": tenant, "kind": "certificate"})),
    )
    conn.execute(
        "INSERT INTO fm_fiscal_bindings (binding_id, host_namespace, external_tenant_id, "
        "external_unit_id, fiscal_account_id, fiscal_unit_id) "
        "VALUES (?, 'fm-nfcore', ?, 'unit', ?, 'unit')",
        (f"binding-{tenant}", f"host-{tenant}", tenant),
    )
    conn.execute(
        "INSERT INTO fm_bling_installations (installation_id, company_id, external_tenant_id, "
        "external_unit_id, tenant_id, unit_id, environment, state, revision, created_at, "
        "updated_at) VALUES (?, ?, ?, 'unit', ?, 'unit', 'homologation', 'connected', 1, "
        "'2026-12-21T00:00:00Z', '2026-12-21T00:00:00Z')",
        (f"bling-{tenant}", f"company-{tenant}", f"host-{tenant}", tenant),
    )
    conn.execute(
        "INSERT INTO fm_bling_credentials (installation_id, access_ciphertext, "
        "refresh_ciphertext, access_expires_at, scopes_json, token_revision, updated_at) "
        "VALUES (?, 'cipher', 'cipher', '2026-12-22T00:00:00Z', '[]', 1, "
        "'2026-12-21T00:00:00Z')",
        (f"bling-{tenant}",),
    )
    conn.execute(
        "INSERT INTO fm_human_mfa_tenant_policy (tenant_id, require_all, updated_by, updated_at) "
        "VALUES (?, 1, 'owner', '2026-12-21T00:00:00Z')",
        (tenant,),
    )
    # v28 host-neutral delegated A1 grant table (digest only, synthetic values).
    conn.execute(
        "INSERT INTO fm_a1_delegations (token_sha256, host_namespace, fiscal_tenant_id, "
        "fiscal_unit_id, environment, issuer_cnpj, allowed_origin, issued_by, issued_at, "
        "expires_at) VALUES (?, 'host', ?, 'unit', 'homologation', '11222333000181', "
        "'https://example.test', 'owner', '2026-12-21T00:00:00Z', '2026-12-21T00:05:00Z')",
        (f"digest-{tenant}", tenant),
    )


_VISIBLE = {
    "fm_control_plane_organizations": "tenant_id",
    "fm_fiscal_outbox": "tenant_id",
    "fm_fiscal_outbox_ordering": "ordering_key",
    "fm_human_accounts": "tenant_id",
    "fm_web_sessions": "session_id",
    "fm_secret_bindings": "reference_id",
    "fm_fiscal_bindings": "fiscal_account_id",
    "fm_bling_installations": "tenant_id",
    "fm_bling_credentials": "installation_id",
    "fm_human_mfa_tenant_policy": "tenant_id",
    "fm_a1_delegations": "fiscal_tenant_id",
}


def _visible(conn) -> dict[str, list[str]]:
    return {
        table: sorted(str(row[0]) for row in conn.execute(
            f"SELECT {column} FROM {table}"  # noqa: S608 - fixed test identifiers
        ).fetchall())
        for table, column in _VISIBLE.items()
    }


def test_real_postgres_force_rls_isolates_tenant_a_and_tenant_b(rls_database) -> None:
    database, schema_name, role = rls_database
    assert TENANT_RLS_VERSION not in database.initialize(enable_bling=True, enable_mfa=True)
    with pytest.raises(PersistenceStateError):
        with database.tenant_scope(TENANT_A, runtime_role=role):
            pass  # v27 not installed: no tenant access path exists yet

    assert database.initialize(
        enable_bling=True, enable_mfa=True,
        enable_tenant_rls=True, tenant_rls_runtime_role=role,
    ) == (TENANT_RLS_VERSION,)
    assert database.initialize(enable_bling=True, enable_mfa=True, enable_tenant_rls=True) == ()
    assert database.applied_migrations()[-2:] == (TENANT_RLS_VERSION, 28)
    database._require_tenant_rls_catalog()

    with database.connection() as conn:
        catalog = conn.execute(
            "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policies p WHERE p.schemaname = ? "
            "AND p.tablename = c.relname AND p.policyname = ?) "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = ? AND c.relname = ANY(?::text[])",
            (schema_name, TENANT_POLICY, schema_name, list(ALL_TENANT_TABLES)),
        ).fetchall()
    assert {row[0] for row in catalog} == set(ALL_TENANT_TABLES)
    assert all(row[1] is True and row[2] is True and row[3] == 1 for row in catalog)

    # Write as Tenant A and Tenant B, each only inside its own scope.
    with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
        assert conn.execute(
            "SELECT current_setting(?, true), current_user", (TENANT_SETTING,)
        ).fetchone() == (TENANT_A, role)
        _seed_tenant(conn, TENANT_A)
    with database.tenant_scope(TENANT_B, runtime_role=role) as conn:
        _seed_tenant(conn, TENANT_B)

    # Read isolation: each tenant sees exactly its own rows, including child tables.
    with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
        seen_a = _visible(conn)
    with database.tenant_scope(TENANT_B, runtime_role=role) as conn:
        seen_b = _visible(conn)
    for table in _VISIBLE:
        assert len(seen_a[table]) == 1, table
        assert len(seen_b[table]) == 1, table
        assert seen_a[table] != seen_b[table], table
        assert all(TENANT_B not in value for value in seen_a[table]), table
        assert all(TENANT_A not in value for value in seen_b[table]), table

    # Write isolation: Tenant A cannot insert, update or delete Tenant B rows.
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
            conn.execute(
                "INSERT INTO fm_control_plane_organizations (tenant_id, legal_name) "
                "VALUES (?, 'intrusa')", (TENANT_B,),
            )
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
            conn.execute(
                "INSERT INTO fm_web_sessions (session_id, account_id, session_token_sha256, "
                "csrf_token_sha256, session_epoch, created_at, expires_at, revoked) "
                "VALUES ('cross', ?, 'cross-token', 'cross-csrf', 0, 'x', 'y', 0)",
                (f"account-{TENANT_B}",),
            )
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
            # Moving an own row into another tenant is a write into that tenant.
            conn.execute(
                "UPDATE fm_control_plane_organizations SET tenant_id = ? WHERE tenant_id = ?",
                (TENANT_B, TENANT_A),
            )
    with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
        assert conn.execute(
            "UPDATE fm_control_plane_organizations SET legal_name = 'sequestro' "
            "WHERE tenant_id = ?", (TENANT_B,),
        ).rowcount == 0
        assert conn.execute(
            "DELETE FROM fm_fiscal_outbox_ordering WHERE entry_id = ?", (f"outbox-{TENANT_B}",),
        ).rowcount == 0
        assert conn.execute(
            "DELETE FROM fm_secret_bindings WHERE reference_id = ?", (f"secret-{TENANT_B}",),
        ).rowcount == 0
        assert conn.execute(
            "UPDATE fm_control_plane_organizations SET legal_name = 'A atualizada' "
            "WHERE tenant_id = ?", (TENANT_A,),
        ).rowcount == 1
    with database.tenant_scope(TENANT_B, runtime_role=role) as conn:
        assert _visible(conn) == seen_b
        assert conn.execute(
            "SELECT legal_name FROM fm_control_plane_organizations"
        ).fetchall() == [(f"Empresa {TENANT_B}",)]

    # Fail closed without app.tenant_id: the same restricted role reads nothing
    # and cannot write, also on a pooled connection that served a tenant before.
    with database._pool.connection() as raw, raw.transaction():
        raw.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
        assert raw.execute(
            "SELECT current_setting(%s, true)", (TENANT_SETTING,)
        ).fetchone() in {(None,), ("",)}
        for table in ALL_TENANT_TABLES:
            count = raw.execute(
                sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
            ).fetchone()
            assert count == (0,), table
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        with database._pool.connection() as raw, raw.transaction():
            raw.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
            raw.execute(
                "INSERT INTO fm_control_plane_organizations (tenant_id, legal_name) "
                "VALUES (%s, 'sem contexto')", (TENANT_A,),
            )
    with database._pool.connection() as raw, raw.transaction():
        raw.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
        raw.execute("SELECT set_config(%s, '', true)", (TENANT_SETTING,))
        assert raw.execute("SELECT count(*) FROM fm_human_accounts").fetchone() == (0,)


def test_tenant_scope_refuses_roles_that_bypass_rls(rls_database) -> None:
    database, _schema_name, role = rls_database
    database.initialize(enable_tenant_rls=True, tenant_rls_runtime_role=role)
    bypass = "tenant_rls_bypass_" + uuid4().hex
    dsn = os.environ["NFCORE_TEST_POSTGRES_DSN"]
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN BYPASSRLS").format(sql.Identifier(bypass)))
        try:
            with pytest.raises(FiscalValidationError, match="restricted"):
                with database.tenant_scope(TENANT_A, runtime_role=bypass):
                    pass
            with pytest.raises(FiscalValidationError, match="restricted"):
                database.initialize(tenant_rls_runtime_role=bypass)
        finally:
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(bypass)))
    with pytest.raises(FiscalValidationError, match="tenant identifier"):
        with database.tenant_scope("  ", runtime_role=role):
            pass


def test_optional_modules_installed_after_v27_receive_policies(rls_database) -> None:
    database, schema_name, role = rls_database
    assert database.initialize(enable_tenant_rls=True)[-2:] == (TENANT_RLS_VERSION, 28)
    with database.connection() as conn:
        assert conn.execute(
            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = ? AND c.relname = ANY(?::text[])",
            (schema_name, list(BLING_TABLES + MFA_TABLES)),
        ).fetchone() == (0,)
    database.initialize(enable_bling=True, enable_mfa=True, tenant_rls_runtime_role=role)
    with database.connection() as conn:
        rows = conn.execute(
            "SELECT c.relname, c.relforcerowsecurity FROM pg_class c "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = ? AND c.relname = ANY(?::text[])",
            (schema_name, list(BLING_TABLES + MFA_TABLES)),
        ).fetchall()
    assert {row[0] for row in rows} == set(BLING_TABLES + MFA_TABLES)
    assert all(row[1] is True for row in rows)
    database._require_tenant_rls_catalog()
    with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
        assert conn.execute("SELECT count(*) FROM fm_bling_credentials").fetchone() == (0,)


def test_child_and_direct_tables_are_disjoint_and_named_after_real_columns() -> None:
    direct = {table for table, _column in DIRECT_TENANT_TABLES}
    child = {item[0] for item in CHILD_TENANT_TABLES}
    assert not direct & child
    parents = {item[2] for item in CHILD_TENANT_TABLES}
    assert parents <= direct


class _CatalogReached(Exception):
    pass


@pytest.mark.parametrize(("installed", "required", "accepted"), (
    ((*range(1, 24), TENANT_RLS_VERSION, 28), True, True),
    ((*range(1, 24), TENANT_RLS_VERSION, 28), False, False),
    ((*range(1, 24), 28), True, False),
    ((*range(1, 24), 28), False, True),
    ((*range(1, 25), TENANT_RLS_VERSION, 28), True, True),
    # v23 without the additive v28 rename is never current for a service.
    ((*range(1, 24), TENANT_RLS_VERSION), True, False),
    (tuple(range(1, 24)), False, False),
))
def test_schema_boundary_requires_v27_only_with_explicit_flag(
    monkeypatch: pytest.MonkeyPatch, installed, required, accepted,
) -> None:
    """v27 without NFCORE_TENANT_RLS_ENABLED is drift; the flag without v27 is pending."""
    database = PostgresFiscalDatabase.__new__(PostgresFiscalDatabase)
    monkeypatch.setattr(database, "applied_migrations", lambda: installed)

    def catalog():
        raise _CatalogReached

    monkeypatch.setattr(database, "connection", catalog)
    monkeypatch.delenv("NFCORE_ECONOMY_ENABLED", raising=False)
    with pytest.raises(PersistenceStateError) as error:
        database.require_current_schema(
            require_mfa=HUMAN_MFA_VERSION in installed, require_tenant_rls=required,
        )
    # Accepted boundaries proceed to the read-only catalog checks (stubbed here);
    # rejected ones stop at the version boundary before touching the database.
    assert isinstance(error.value.__cause__, _CatalogReached) is accepted


def test_v28_renames_the_delegation_table_in_place_and_v27_then_covers_it(
    rls_database,
) -> None:
    """Upgrade source at v23 (old name, live row) -> v27 + v28 in one governed run."""
    database, schema_name, role = rls_database
    assert database.initialize()[-2:] == (23, 28)
    with database._raw_pool.connection() as raw:
        # Rebuild the exact pre-v28 source in this disposable sandbox schema.
        raw.execute("ALTER TABLE fm_a1_delegations RENAME TO fm_iron_a1_delegations")
        raw.execute(
            "ALTER INDEX fm_a1_delegations_expires_idx RENAME TO "
            "fm_iron_a1_delegations_expires_idx"
        )
        raw.execute("DELETE FROM fm_schema_migrations WHERE version = 28")
        raw.execute(
            "INSERT INTO fm_iron_a1_delegations (token_sha256, host_namespace, "
            "fiscal_tenant_id, fiscal_unit_id, environment, issuer_cnpj, allowed_origin, "
            "issued_by, issued_at, expires_at) VALUES ('legacy-digest', 'host', %s, 'unit', "
            "'homologation', '11222333000181', 'https://example.test', 'owner', "
            "'2026-12-21T00:00:00Z', '2026-12-21T00:05:00Z')",
            (TENANT_A,),
        )
        raw.commit()

    assert database.initialize(
        enable_tenant_rls=True, tenant_rls_runtime_role=role,
    ) == (TENANT_RLS_VERSION, 28)
    with database._raw_pool.connection() as raw:
        assert raw.execute(
            "SELECT to_regclass('fm_iron_a1_delegations'), "
            "to_regclass('fm_a1_delegations'), to_regclass('fm_a1_delegations_expires_idx')"
        ).fetchone() == (None, "fm_a1_delegations", "fm_a1_delegations_expires_idx")
        forced = raw.execute(
            "SELECT relforcerowsecurity FROM pg_class c JOIN pg_namespace n "
            "ON n.oid = c.relnamespace WHERE n.nspname = %s AND relname = 'fm_a1_delegations'",
            (schema_name,),
        ).fetchone()
    assert forced == (True,)
    database._require_tenant_rls_catalog()
    with database.tenant_scope(TENANT_A, runtime_role=role) as conn:
        assert conn.execute("SELECT token_sha256 FROM fm_a1_delegations").fetchall() == [
            ("legacy-digest",)
        ]
    with database.tenant_scope(TENANT_B, runtime_role=role) as conn:
        assert conn.execute("SELECT count(*) FROM fm_a1_delegations").fetchone() == (0,)
