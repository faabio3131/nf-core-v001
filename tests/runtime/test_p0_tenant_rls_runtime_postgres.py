"""The application boots and operates with NFCORE_TENANT_RLS_ENABLED=true.

Real PostgreSQL, in an isolated schema with freshly created NOSUPERUSER
NOBYPASSRLS runtime and system roles (the CI login role is a superuser and is
only the schema owner here). Proves, end to end through the runtime app:

* start-up and readiness under enforced tenant RLS (v27 + v28 installed);
* login by e-mail (system ``auth`` purpose) binds the tenant for the request;
* each tenant reads only its own rows through the tenant-scoped role;
* a request or job that binds nothing fails closed instead of reaching data;
* unauthenticated system routes act only under their named purpose;
* the outbox worker claims across tenants under the system ``worker`` purpose;
* a pooled connection never carries a tenant into the next checkout.

All data is synthetic.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.persistence.tenant_rls_schema import TENANT_RLS_VERSION, TENANT_SETTING
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.tenant_access import (
    TenantAccessError,
    request_access,
    route_purpose,
    system_access,
    tenant_access,
)

TENANTS = ("tenant-rls-a", "tenant-rls-b")
PASSWORD = "Synthetic-only-rls-password-1"


@pytest.fixture
def enforced(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, str, str]]:
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for the tenant RLS runtime proof")
    suffix = uuid4().hex[:12]
    schema = "rls_runtime_" + suffix
    tenant_role = "rls_tenant_" + suffix
    system_role = "rls_system_" + suffix
    uri = urlsplit(dsn)
    query = dict(parse_qsl(uri.query, keep_blank_values=True))
    query["options"] = f"-c search_path={schema}"
    sandbox = urlunsplit(uri._replace(query=urlencode(query, quote_via=quote)))
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        for role in (tenant_role, system_role):
            admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(
                sql.Identifier(role)
            ))
        monkeypatch.setenv("NFCORE_TENANT_RLS_ENABLED", "true")
        monkeypatch.setenv("NFCORE_TENANT_RLS_RUNTIME_ROLE", tenant_role)
        monkeypatch.setenv("NFCORE_TENANT_RLS_SYSTEM_ROLE", system_role)
        monkeypatch.setenv("NFCORE_HUMAN_MFA", "disabled")
        try:
            yield sandbox, tenant_role, system_role
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
            for role in (tenant_role, system_role):
                admin.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
                admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


def _seed(database: PostgresFiscalDatabase) -> None:
    for tenant in TENANTS:
        with tenant_access(tenant), database() as uow:
            uow.control_plane.add_organization(
                FiscalOrganization(tenant_id=tenant, legal_name="Empresa " + tenant)
            )
            uow.control_plane.add_unit(FiscalUnitRegistration(
                tenant_id=tenant, unit_id="unit-1", display_name="Matriz",
                enabled_environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
            ))
            uow.commit()
        # Login by e-mail is a named system purpose; saving reuses that repository.
        database.human_accounts().save(HumanAccount(
            "acc-" + tenant, tenant + "@example.test", ScryptPasswordHasher().hash(PASSWORD),
            tenant, PortalRole.OWNER, frozenset({"unit-1"}),
        ))


def test_database_acts_only_for_a_tenant_or_a_named_purpose(enforced) -> None:
    dsn, tenant_role, system_role = enforced
    database = PostgresFiscalDatabase(dsn, max_pool_size=2)
    try:
        assert database.tenant_rls_enforced is True
        with request_access():
            # No principal and no purpose: no connection at all, not an owner fallback.
            with pytest.raises(TenantAccessError):
                with database.connection():
                    pass
        applied = database.initialize()
        assert applied[-2:] == (TENANT_RLS_VERSION, 28)
        database._require_tenant_rls_catalog()
        _seed(database)

        for tenant, other in (TENANTS, TENANTS[::-1]):
            with request_access(), tenant_access(tenant), database() as uow:
                assert uow.control_plane.get_organization(tenant) is not None
                assert uow.control_plane.get_organization(other) is None
            with request_access(), tenant_access(tenant), database.connection() as conn:
                assert conn.execute(
                    "SELECT current_user, current_setting(?, true)", (TENANT_SETTING,)
                ).fetchone() == (tenant_role, tenant)
                assert conn.execute(
                    "SELECT count(*) FROM fm_human_accounts"
                ).fetchone() == (1,)
        # The pool reset clears the role and tenant: the next system checkout on the
        # same (single) connection acts as the system role with no tenant set.
        with request_access(), system_access("worker"), database.connection() as conn:
            assert conn.execute(
                "SELECT current_user, coalesce(current_setting(?, true), '')", (TENANT_SETTING,)
            ).fetchone() == (system_role, "")
            assert conn.execute("SELECT count(*) FROM fm_human_accounts").fetchone() == (2,)
    finally:
        database.close()


def test_runtime_app_boots_and_serves_each_tenant_with_rls_enforced(enforced) -> None:
    from kordena_fiscal.runtime.api import create_runtime_app
    from kordena_fiscal.runtime.config import RuntimeSettings

    dsn, _tenant_role, _system_role = enforced
    database = PostgresFiscalDatabase(dsn, max_pool_size=2)
    try:
        with system_access("bootstrap"):
            database.initialize()
            _seed(database)
    finally:
        database.close()

    app = create_runtime_app(RuntimeSettings.from_mapping({
        "NFCORE_ENVIRONMENT": "test",
        "NFCORE_PERSISTENCE_BACKEND": "postgres",
        "DATABASE_URL": dsn,
    }))
    runtime = app.state.nfcore_runtime
    assert runtime._database_boot_error is False
    assert runtime._composition_boot_error is False
    with TestClient(app, base_url="https://testserver") as web:
        assert web.get("/health/ready").status_code == 200
        assert web.get("/runtime/profile").status_code == 200
        # Portal routes without a session stay closed and never reach tenant data.
        web.cookies.clear()
        assert web.get("/v1/portal/bootstrap").status_code == 401
        for tenant, other in (TENANTS, TENANTS[::-1]):
            web.cookies.clear()
            login = web.post(
                "/v1/auth/login", json={"email": tenant + "@example.test", "password": PASSWORD},
            )
            assert login.status_code == 200, login.text
            bootstrap = web.get("/v1/portal/bootstrap")
            assert bootstrap.status_code == 200, bootstrap.text
            assert tenant in bootstrap.text
            assert other not in bootstrap.text
        web.cookies.clear()
        wrong = web.post(
            "/v1/auth/login",
            json={"email": TENANTS[0] + "@example.test", "password": "not-the-password-1"},
        )
        assert wrong.status_code == 401


def test_unauthenticated_routes_map_to_one_named_purpose_only() -> None:
    assert route_purpose("/health/ready") == "readiness"
    assert route_purpose("/webhooks/bling/installations/abc") == "webhook"
    assert route_purpose("/webhooks/cakto") == "webhook"
    assert route_purpose("/v1/public/trials") == "public_commercial"
    assert route_purpose("/v1/command/commercial/snapshot") == "control_plane"
    # Prefixes are "/"-delimited: lookalikes and portal routes get nothing.
    assert route_purpose("/webhooksX") is None
    assert route_purpose("/healthz") is None
    assert route_purpose("/v1/portal/bootstrap") is None
    assert route_purpose("/v1/auth/login") is None
    assert route_purpose("/v1/admin/pricing") is None
    # The delegated A1 upload is not a system route: only its token lookup is.
    assert route_purpose("/v1/iron/a1/upload") is None


def test_delegated_a1_token_is_found_only_under_its_purpose_then_its_tenant(enforced) -> None:
    from kordena_fiscal.persistence.iron_a1_delegation import IronA1DelegationStore

    dsn, _tenant_role, system_role = enforced
    database = PostgresFiscalDatabase(dsn, max_pool_size=2)
    try:
        database.initialize()
        store = IronA1DelegationStore(database.connection)
        origin = "https://app.ironfitcore.example"
        with request_access(), tenant_access(TENANTS[0]):
            token, _ = store.issue(
                host_namespace="fm.iron", tenant_id=TENANTS[0], unit_id="unit-1",
                environment="homologation", issuer_cnpj="11222333000181",
                allowed_origin=origin, issued_by="user-owner-1",
            )
        with request_access("/v1/iron/a1/upload"):
            # The upload request itself is unbound: no fallback reaches the table.
            with pytest.raises(TenantAccessError):
                store.lookup_scope(token=token, origin=origin)
            with system_access("a1_delegation"), database.connection() as conn:
                assert conn.execute("SELECT current_user").fetchone() == (system_role,)
            with system_access("a1_delegation"):
                record = store.lookup_scope(token=token, origin=origin)
            assert record is not None and record["tenant_id"] == TENANTS[0]
            # The other tenant cannot see or consume it; its own tenant can, once.
            with tenant_access(TENANTS[1]):
                assert store.consume(token=token, origin=origin) is None
            with tenant_access(record["tenant_id"]):
                assert store.consume(token=token, origin=origin) == record
                assert store.consume(token=token, origin=origin) is None
    finally:
        database.close()


def test_outbox_worker_claims_every_tenant_under_the_worker_purpose(enforced) -> None:
    from kordena_fiscal.contingency import FiscalOutboxService
    from kordena_fiscal.domain import ExecutionScope

    dsn, _tenant_role, system_role = enforced
    database = PostgresFiscalDatabase(dsn, max_pool_size=2)
    try:
        with system_access("bootstrap"):
            database.initialize()
        now = datetime.now(UTC)
        for tenant in TENANTS:
            scope = ExecutionScope(
                tenant_id=tenant, unit_id="unit-1", environment=FiscalEnvironment.HOMOLOGATION,
                correlation_id="corr-" + tenant,
            )
            with request_access(), tenant_access(tenant), database() as uow:
                FiscalOutboxService(uow.outbox).enqueue(
                    scope=scope, operation="synthetic.proof",
                    deduplication_key="dedup-" + tenant, payload=b'{"proof":"synthetic"}',
                    created_at=now,
                )
                uow.commit()
            with request_access(), tenant_access(tenant), database() as uow:
                assert len(uow.outbox.list_for_scope(scope)) == 1
        with request_access():
            with pytest.raises(TenantAccessError):
                with database() as uow:
                    uow.outbox.counts_by_status()
            with system_access("worker"), database() as uow:
                assert sum(uow.outbox.counts_by_status().values()) == 2
            with system_access("worker"), database.connection() as conn:
                assert conn.execute("SELECT current_user").fetchone() == (system_role,)
    finally:
        database.close()
