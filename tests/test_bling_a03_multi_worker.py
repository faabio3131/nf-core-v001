"""A-03 acceptance: exact partition claims, per-unit policy and fail-closed worker."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from support.tenant_rls import with_tenant_rls
from test_bling_a02_oauth import FakeOAuthClient

from kordena_fiscal.application.bling_operations import (
    BlingOperationalError,
    BlingOperationsService,
)
from kordena_fiscal.application.bling_orders import PROCESS_ORDER, BlingOrders
from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.connectors.bling_oauth import BlingOAuthError
from kordena_fiscal.contingency import (
    FiscalDispatchResult,
    FiscalDispatchStatus,
    FiscalOutboxService,
    FiscalOutboxStatus,
)
from kordena_fiscal.contingency.outbox import OutboxClaimSelection
from kordena_fiscal.domain import (
    ExecutionScope,
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalEnvironment,
    FiscalUnitId,
    FiscalValidationError,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.integrations.bling_contracts import BlingInstallationState
from kordena_fiscal.integrations.erp_registry import ErpConnectorRuntime, ErpRegistryError
from kordena_fiscal.persistence.bling_installations import BlingInstallationRepository
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.persistence.sqlite import SqliteFiscalDatabase
from kordena_fiscal.runtime.bling_multi_worker import BlingMultiTenantWorkerComposition
from kordena_fiscal.runtime.bling_multitenant_ingress import build_multitenant_bling_ingress
from kordena_fiscal.runtime.bling_oauth_service import (
    BlingOAuthService,
    BlingOAuthUnavailable,
    BlingTokenCipher,
)
from kordena_fiscal.runtime.bling_status import build_bling_status_router
from kordena_fiscal.runtime.bling_universal import (
    BLING_KEY,
    BlingUniversalInstallationAuthority,
    bling_native_registry,
    require_bling_operation,
)
from kordena_fiscal.runtime.config import RuntimeConfigurationError
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.worker_composition import build_production_worker_runtime
from kordena_fiscal.security.s2s import (
    CallerIdentity,
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
    WorkloadAuthenticator,
    WorkloadCredentialRecord,
)


@contextmanager
def database_fixture(tmp_path: Path, backend: str):
    if backend == "sqlite":
        db = SqliteFiscalDatabase(tmp_path / "bling-a03.sqlite")
        db.initialize(enable_bling=True)
        yield db
        return

    import psycopg
    from psycopg.sql import SQL, Identifier

    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN", "").strip()
    if not dsn:
        pytest.skip("isolated PostgreSQL is provided by CI")
    schema = "bling_a03_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(SQL("CREATE SCHEMA {}").format(Identifier(schema)))
    parsed = urlsplit(dsn)
    query = dict(parse_qsl(parsed.query))
    query["options"] = f"-c search_path={schema}"
    isolated = urlunsplit(parsed._replace(query=urlencode(query, quote_via=quote)))
    db = None
    try:
        db = PostgresFiscalDatabase(isolated, min_pool_size=1, max_pool_size=4)
        db.initialize(enable_bling=True)
        assert db.applied_migrations() == with_tenant_rls((*range(1, 22), 22, 23, 28))
        yield db
    finally:
        if db is not None:
            db.close()
        with psycopg.connect(dsn, autocommit=True) as connection:
            connection.execute(SQL("DROP SCHEMA {} CASCADE").format(Identifier(schema)))


def setup_installations(db):
    with db() as uow:
        for tenant in ("a", "b"):
            for unit in ("1", "2"):
                uow.bindings.add(FiscalAccountBinding(
                    binding_id=f"bind-{tenant}-{unit}",
                    host_scope=HostScope(HostNamespace("bling"), tenant, unit),
                    fiscal_account_id=FiscalAccountId(f"fiscal-{tenant}"),
                    fiscal_unit_id=FiscalUnitId(f"fiscal-{unit}"),
                ))
        uow.commit()
    store = BlingInstallationRepository(db)
    result = []
    for tenant in ("a", "b"):
        for unit in ("1", "2"):
            host = HostScope(HostNamespace("bling"), tenant, unit)
            created = store.create(
                host_scope=host,
                company_id=f"company-{tenant}-{unit}",
                environment=FiscalEnvironment.HOMOLOGATION,
            )
            scope = FiscalApplicationService(db).resolve_scope(
                host, environment=FiscalEnvironment.HOMOLOGATION,
                correlation_id="bling-a03",
            )
            connected = store.transition(
                scope, created.installation_id, expected_revision=1,
                state=BlingInstallationState.CONNECTED,
            )
            ready = store.configure_status_mapping(
                scope, connected.installation_id, expected_revision=2,
                authorized_status_id=100 + len(result),
                rejected_status_id=200 + len(result),
            )
            result.append((ready, scope))
    return store, result


class Succeed:
    def __init__(self, scope: ExecutionScope, observed: list[str]):
        self.scope = scope
        self.observed = observed

    def dispatch(self, job):
        assert job.scope.identity_partition_key == self.scope.identity_partition_key
        self.observed.append(job.entry_id)
        return FiscalDispatchResult(
            FiscalDispatchStatus.SUCCEEDED, reference="synthetic-durable-confirmation",
        )


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_worker_claims_four_partitions_exactly_once(tmp_path: Path, backend: str) -> None:
    with database_fixture(tmp_path, backend) as db:
        store, views = setup_installations(db)
        observed: list[str] = []
        for index, (_, scope) in enumerate(views):
            with db() as uow:
                FiscalOutboxService(uow.outbox).enqueue(
                    scope=scope, operation=PROCESS_ORDER,
                    deduplication_key=f"a03-job-{index}",
                    payload=f"payload-{index}".encode(),
                    created_at=datetime.now(UTC),
                )
                uow.commit()

        comp = BlingMultiTenantWorkerComposition(db, store, oauth=object())
        def scoped_factory(view):
            scope = comp._scope(view)
            return build_production_worker_runtime(
                uow_factory=db,
                handlers={PROCESS_ORDER: Succeed(scope, observed)},
                environment="production",
                batch_size=1,
                claim_selection=OutboxClaimSelection(
                    scope=scope, operations=frozenset({PROCESS_ORDER}),
                ),
            )
        comp._scoped_factory = scoped_factory
        outcome = comp.run_cycle()
        assert (outcome.claimed, outcome.succeeded, outcome.retry_wait) == (4, 4, 0)
        assert len(observed) == len(set(observed)) == 4
        assert comp.run_cycle().claimed == 0
        with db() as uow:
            assert uow.outbox.counts_by_status()[FiscalOutboxStatus.SUCCEEDED] == 4


def test_one_active_company_per_canonical_outbox_partition(tmp_path: Path) -> None:
    with database_fixture(tmp_path, "sqlite") as db:
        store, views = setup_installations(db)
        first, scope = views[0]
        second = store.create(
            host_scope=HostScope(HostNamespace("bling"), "a", "1"),
            company_id="different-company",
            environment=FiscalEnvironment.HOMOLOGATION,
        )
        with pytest.raises(sqlite3.IntegrityError):
            store.transition(
                scope, second.installation_id, expected_revision=1,
                state=BlingInstallationState.CONNECTED,
            )
        assert (
            store.get_for_scope(scope, first.installation_id).state
            is BlingInstallationState.CONNECTED
        )
        assert (
            store.get_for_scope(scope, second.installation_id).state
            is BlingInstallationState.NOT_CONFIGURED
        )


def test_status_config_fails_closed_on_cross_tenant_and_stale_cas(tmp_path: Path) -> None:
    with database_fixture(tmp_path, "sqlite") as db:
        store, views = setup_installations(db)
        first, scope = views[0]
        other_scope = views[2][1]
        assert store.status_mapping_for_scope(scope, first.installation_id) == (100, 200)
        assert store.status_mapping_for_scope(other_scope, first.installation_id) is None
        with pytest.raises(PersistenceConflictError):
            store.configure_status_mapping(
                other_scope, first.installation_id, expected_revision=first.revision,
                authorized_status_id=300, rejected_status_id=400,
            )
        with pytest.raises(FiscalValidationError):
            store.configure_status_mapping(
                scope, first.installation_id, expected_revision=first.revision,
                authorized_status_id=True, rejected_status_id=400,
            )


def test_worker_rejects_missing_mapping_and_stale_binding(tmp_path: Path) -> None:
    with database_fixture(tmp_path, "sqlite") as db:
        store, views = setup_installations(db)
        view, scope = views[0]
        with db.connection() as connection:
            connection.execute(
                "UPDATE fm_bling_installations SET authorized_status_id = NULL "
                "WHERE installation_id = ?", (view.installation_id,),
            )
            connection.commit()
        comp = BlingMultiTenantWorkerComposition(db, store, oauth=object())
        with pytest.raises(RuntimeConfigurationError):
            comp._scoped_worker(view)
        with db.connection() as connection:
            connection.execute(
                "UPDATE fm_fiscal_bindings SET fiscal_account_id = 'drifted' "
                "WHERE external_tenant_id = 'a' AND external_unit_id = '1' "
                "AND host_namespace = 'bling'"
            )
            connection.commit()
        with pytest.raises(RuntimeConfigurationError):
            comp._scope(view)
        assert scope.tenant_id != "drifted"


def test_oauth_unavailable_leaves_fiscal_outbox_unclaimed(tmp_path: Path) -> None:
    with database_fixture(tmp_path, "sqlite") as db:
        store, views = setup_installations(db)
        _, scope = views[0]
        with db() as uow:
            FiscalOutboxService(uow.outbox).enqueue(
                scope=scope, operation=PROCESS_ORDER,
                deduplication_key="oauth-recovery-preserve",
                payload=b"oauth-recovery", created_at=datetime.now(UTC),
            )
            uow.commit()

        class UnavailableOAuth:
            def access_token(self, scope: ExecutionScope, installation_id: str) -> str:
                raise RuntimeError("provider unavailable - do not claim")

        worker = BlingMultiTenantWorkerComposition(db, store, oauth=UnavailableOAuth())
        assert worker.run_cycle().claimed == 0
        with db() as uow:
            counts = uow.outbox.counts_by_status()
            entries = uow.outbox.list_for_scope(scope)
        assert counts[FiscalOutboxStatus.PENDING] == 1
        assert entries[0].attempt_count == 0


def test_worker_registry_cursor_and_pause(tmp_path: Path) -> None:
    with database_fixture(tmp_path, "sqlite") as db:
        store, views = setup_installations(db)
        ids = []
        cursor = ""
        while True:
            page, cursor = store.list_connected_for_worker(after=cursor, limit=1)
            ids.extend(v.installation_id for v in page)
            if cursor is None:
                break
        assert len(ids) == len(set(ids)) == 4
        view, scope = views[0]
        store.transition(
            scope, view.installation_id, expected_revision=view.revision,
            state=BlingInstallationState.PAUSED,
        )
        active, _ = store.list_connected_for_worker()
        assert len(active) == 3
        assert all(v.installation_id != view.installation_id for v in active)


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_universal_native_bling_resolves_existing_authority_and_hmac(
    tmp_path, backend, monkeypatch,
):
    with database_fixture(tmp_path, backend) as db:
        store, views = setup_installations(db)
        view, scope = views[0]
        app_service = FiscalApplicationService(db)
        registry = bling_native_registry()
        descriptor = registry.require(BLING_KEY)
        assert descriptor.engine == "native_bling_v3"
        operations = ("receive_order_event", "fetch_order", "verify_oauth_company", "set_status")
        for operation in operations:
            result = require_bling_operation(store, app_service, scope, view, operation)
            assert result.descriptor == descriptor
            assert result.selection.binding.installation_id == view.installation_id
            assert result.selection.binding.external_company_id == view.company_id
            assert result.selection.configuration_revision == view.revision
        authority = BlingUniversalInstallationAuthority(store, app_service, view)
        runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
        with pytest.raises(ErpRegistryError):
            runtime.resolve_facts(scope, view.installation_id, "fetch_order")
        with pytest.raises(ErpRegistryError):
            runtime.resolve_mirror(scope, view.installation_id, "set_status")
        for other_scope in (
            views[2][1],
            views[1][1],
            replace(scope, host_namespace="other"),
            replace(scope, environment=FiscalEnvironment.PRODUCTION),
        ):
            with pytest.raises(ErpRegistryError):
                require_bling_operation(store, app_service, other_scope, view, "fetch_order")
        # Binding authority is mandatory, even when the installation row and
        # supplied fiscal scope are otherwise valid.
        with monkeypatch.context() as patch:
            patch.setattr(store, "host_binding", lambda installation_id: None)
            with pytest.raises(ErpRegistryError):
                require_bling_operation(store, app_service, scope, view, "fetch_order")
        with monkeypatch.context() as patch:
            patch.setattr(
                store, "host_binding",
                lambda installation_id: HostScope(HostNamespace("bling"), "a", "2"),
            )
            with pytest.raises(ErpRegistryError):
                require_bling_operation(store, app_service, scope, view, "fetch_order")
        with pytest.raises(ErpRegistryError):
            require_bling_operation(store, app_service, scope, view, "import_xml")

        key = b"synthetic-universal-bling-key-only"

        class Secret:
            def webhook_secret(self, installation_id):
                assert installation_id == view.installation_id
                return key

        body = json.dumps({
            "eventId": "universal-event-1", "companyId": view.company_id,
            "data": {"id": 101}, "event": "order.created",
            "date": datetime.now(UTC).isoformat(), "version": "v1",
        }).encode()
        signature = "sha256=" + hmac.new(key, body, hashlib.sha256).hexdigest()
        app = FastAPI()
        app.include_router(build_multitenant_bling_ingress(app_service, store, Secret()))
        url = f"/webhooks/bling/installations/{view.installation_id}"
        headers = {"X-Bling-Signature-256": signature}
        with TestClient(app) as client:
            assert client.post(url, content=body, headers=headers).status_code == 202
            assert client.post(url, content=body, headers=headers).status_code == 202
            assert client.post(url, content=body + b" ", headers=headers).status_code == 400
        with db() as uow:
            entries = uow.outbox.list_for_scope(scope)
            assert len(entries) == 1
            assert entries[0].operation == PROCESS_ORDER
        updated = store.configure_status_mapping(
            scope, view.installation_id, expected_revision=view.revision,
            authorized_status_id=700, rejected_status_id=701,
        )
        with pytest.raises(ErpRegistryError):
            require_bling_operation(store, app_service, scope, view, "fetch_order")
        assert require_bling_operation(
            store, app_service, scope, updated, "set_status",
        ).selection.configuration_revision == updated.revision
        store.transition(
            scope, updated.installation_id, expected_revision=updated.revision,
            state=BlingInstallationState.PAUSED,
        )
        with pytest.raises(ErpRegistryError):
            require_bling_operation(store, app_service, scope, updated, "fetch_order")

@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_native_oauth_setup_and_recovery_recheck_exact_binding(
    tmp_path, backend, monkeypatch,
):
    with database_fixture(tmp_path, backend) as db:
        store, views = setup_installations(db)
        view, scope = views[0]
        pending = store.transition(
            scope, view.installation_id, expected_revision=view.revision,
            state=BlingInstallationState.NOT_CONFIGURED,
        )
        client = FakeOAuthClient()
        seen = []
        svc = BlingOAuthService(
            db, store, BlingTokenCipher(b"K" * 32), client,
            lambda token, company: seen.append((token, company)),
            required_scopes=frozenset({"pedidos_vendas"}),
            webhook_secret="synthetic-erp08-oauth-secret",
        )
        with monkeypatch.context() as patch:
            patch.setattr(store, "host_binding", lambda installation_id: None)
            with pytest.raises(BlingOAuthUnavailable):
                svc.begin(scope, pending.installation_id, actor_id="a", session_id="s")
        assert client.exchange_calls == 0
        state = svc.begin(
            scope, pending.installation_id, actor_id="a", session_id="s",
        ).split("state=")[1]
        # A state issued before a pause cannot be used to reconnect silently.
        pending = store.transition(
            scope, pending.installation_id, expected_revision=pending.revision,
            state=BlingInstallationState.PAUSED,
        )
        with pytest.raises(BlingOAuthUnavailable):
            svc.complete(scope, state=state, code="approved", actor_id="a", session_id="s")
        assert client.exchange_calls == 0
        state = svc.begin(
            scope, pending.installation_id, actor_id="a", session_id="s",
        ).split("state=")[1]
        exchange = client.exchange

        def drift(code):
            tokens = exchange(code)
            store.transition(
                scope, pending.installation_id, expected_revision=pending.revision,
                state=BlingInstallationState.PAUSED,
            )
            return tokens

        with monkeypatch.context() as patch:
            patch.setattr(client, "exchange", drift)
            with pytest.raises(BlingOAuthUnavailable):
                svc.complete(scope, state=state, code="approved", actor_id="a", session_id="s")
        assert seen == []
        with db.connection() as connection:
            assert connection.execute(
                "SELECT token_revision FROM fm_bling_credentials WHERE installation_id = ?",
                (pending.installation_id,),
            ).fetchone() is None
        with pytest.raises(BlingOAuthUnavailable):
            svc.complete(scope, state=state, code="approved", actor_id="a", session_id="s")
        state = svc.begin(
            scope, pending.installation_id, actor_id="a", session_id="s",
        ).split("state=")[1]
        svc.complete(scope, state=state, code="approved", actor_id="a", session_id="s")
        assert seen == [("access-one", pending.company_id)]
        assert svc.access_token(scope, pending.installation_id) == "access-one"
        active = store.get_for_scope(scope, pending.installation_id)
        assert active is not None

        def fetch_with_drift(order_id, token):
            store.configure_status_mapping(
                scope, active.installation_id, expected_revision=active.revision,
                authorized_status_id=501, rejected_status_id=502,
            )
            return {"id": order_id, "itens": [], "total": "1.00"}

        operations = BlingOperationsService(
            db, store, svc, fetch=fetch_with_drift, verify=lambda token, company: None,
        )
        with pytest.raises(BlingOperationalError, match="BLING_RECOVERY_REQUIRED"):
            operations.reconcile(
                scope, active.installation_id, 105, request_id="drift", actor_id="operator",
            )
        assert BlingOrders(db, scope, active.company_id).get(105) is None


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_native_s2s_result_reuses_query_authority_and_rejects_ambiguity(tmp_path, backend):
    with database_fixture(tmp_path, backend) as db:
        store, views = setup_installations(db)
        view, scope = views[0]
        other, other_scope = views[2]
        now = datetime.now(UTC)
        for record, partition in ((view, scope), (other, other_scope)):
            BlingOrders(db, partition, record.company_id).stage(
                9001, {"id": 9001, "contato": {"nome": record.company_id}, "itens": []},
                event_id="s2s-result", now=now,
            )
        caller = CallerIdentity(
            caller_id="synthetic", host_namespace=HostNamespace("bling"),
            capabilities=frozenset({FiscalCapability.QUERY}),
            environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
            scope_grants=(HostScopeGrant(tenant_id="a", unit_id="1"),),
        )
        credential = WorkloadCredentialRecord.from_secret(
            credential_id="synthetic", caller=caller, secret="s" * 40,
            valid_from=now - timedelta(days=1), expires_at=now + timedelta(days=1),
        )
        security = CanonicalBridgeSecurityBoundary(
            authenticator=WorkloadAuthenticator((credential,)),
            authorizer=S2SAuthorizer(
                bindings=CanonicalFiscalOperationPath(FiscalApplicationService(db)),
                audit_sink=InMemorySecurityAuditSink(),
            ),
        )
        app = FastAPI()
        app.include_router(build_bling_status_router(db, None, security, installations=store))
        headers = {
            "Authorization": "Bearer " + "s" * 40,
            "X-FM-Workload-Credential-Id": "synthetic",
            "X-FM-Host-Namespace": "bling",
            "X-FM-Tenant-Id": "a",
            "X-FM-Unit-Id": "1",
            "X-FM-Environment": "homologation",
            "X-Correlation-Id": "result",
        }
        url = "/v1/integrations/bling/orders/9001"
        with TestClient(app) as client:
            response = client.get(url, headers=headers)
            assert response.status_code == 200
            assert response.json()["snapshot_sha256"] == BlingOrders(
                db, scope, view.company_id,
            ).get(9001)["snapshot_sha256"]
            assert view.company_id not in response.text
            assert other.company_id not in response.text
            assert client.get(url, headers={**headers, "X-FM-Tenant-Id": "b"}).status_code == 403
            store.create(
                host_scope=HostScope(HostNamespace("bling"), "a", "1"),
                company_id="ambiguous-history",
                environment=FiscalEnvironment.HOMOLOGATION,
            )
            assert client.get(url, headers=headers).status_code == 404

@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_native_oauth_stale_refresh_and_revoke_preserve_newer_authority(
    tmp_path, backend, monkeypatch,
):
    with database_fixture(tmp_path, backend) as db:
        store, views = setup_installations(db)
        view, scope = views[0]
        client = FakeOAuthClient()
        svc = BlingOAuthService(
            db, store, BlingTokenCipher(b"K" * 32), client,
            lambda token, company: None,
            required_scopes=frozenset({"pedidos_vendas"}),
            webhook_secret="synthetic-erp08-revoke-secret",
        )

        def connect():
            state = svc.begin(
                scope, view.installation_id, actor_id="a", session_id="s",
            ).split("state=")[1]
            svc.complete(scope, state=state, code="approved", actor_id="a", session_id="s")

        connect()
        active = store.get_for_scope(scope, view.installation_id)
        assert active is not None
        with db.connection() as connection:
            connection.execute(
                "UPDATE fm_bling_credentials SET access_expires_at = ? WHERE installation_id = ?",
                ((datetime.now(UTC) - timedelta(minutes=2)).isoformat(), view.installation_id),
            )
            connection.commit()

        def stale_refresh(token):
            store.transition(
                scope, view.installation_id, expected_revision=active.revision,
                state=BlingInstallationState.PAUSED,
            )
            raise BlingOAuthError(retryable=False, needs_reauth=True)

        with monkeypatch.context() as patch:
            patch.setattr(client, "refresh", stale_refresh)
            with pytest.raises(BlingOAuthUnavailable):
                svc.access_token(scope, view.installation_id)
        paused = store.get_for_scope(scope, view.installation_id)
        assert paused is not None and paused.state is BlingInstallationState.PAUSED

        def revoke_then_reconnect(token):
            connect()

        with monkeypatch.context() as patch:
            patch.setattr(client, "revoke", revoke_then_reconnect, raising=False)
            with pytest.raises(PersistenceConflictError):
                svc.revoke_local(scope, view.installation_id)
        assert svc.access_token(scope, view.installation_id) == "access-one"
        with db.connection() as connection:
            row = connection.execute(
                "SELECT token_revision FROM fm_bling_credentials WHERE installation_id = ?",
                (view.installation_id,),
            ).fetchone()
        assert row is not None and int(row[0]) == 2

@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
@pytest.mark.parametrize("pause_at", ["never", "intake", "issue"])
def test_native_multitenant_worker_real_composition(
    tmp_path, backend, pause_at, monkeypatch,
):
    """Real ingress, OAuth, scoped worker, portal approval and status outbox.

    Only the external provider/certificate boundaries are synthetic. In
    particular, do not replace the worker's scoped factory or the outbox.
    """
    from unittest.mock import Mock

    from test_bling_workflow import RAW, Transport, prepare

    from kordena_fiscal.gateway import FiscalGatewayClient
    from kordena_fiscal.runtime import bling_worker
    from kordena_fiscal.runtime.bling_operations import build_bling_operations_router
    from kordena_fiscal.runtime.provider_issuance_handler import build_provider_issuance_handler
    from kordena_fiscal.security.human_identity import (
        HumanAccount,
        HumanIdentityService,
        InMemoryHumanAccountRepository,
        InMemoryWebSessionRepository,
        PortalRole,
        ScryptPasswordHasher,
    )
    from kordena_fiscal.web import create_app

    with database_fixture(tmp_path, backend) as db:
        store, views = setup_installations(db)
        view, scope = views[0]
        for other, partition in views[1:]:
            store.transition(
                partition, other.installation_id, expected_revision=other.revision,
                state=BlingInstallationState.PAUSED,
            )
        application = FiscalApplicationService(db)
        secret = "synthetic-worker-journey-hmac"
        oauth = BlingOAuthService(
            db, store, BlingTokenCipher(b"K" * 32), FakeOAuthClient(),
            lambda token, company: None,
            required_scopes=frozenset({"pedidos_vendas"}),
            webhook_secret=secret,
        )
        state = oauth.begin(
            scope, view.installation_id, actor_id="operator", session_id="synthetic-session",
        ).split("state=")[1]
        oauth.complete(
            scope, state=state, code="approved",
            actor_id="operator", session_id="synthetic-session",
        )
        active = store.get_for_scope(scope, view.installation_id)
        assert active is not None
        orders = BlingOrders(db, scope, active.company_id)
        provider = Transport()
        remote = {**RAW, "situacao": {"id": 1}}
        calls = []
        writes = []

        def fetch(order_id, token):
            assert order_id == 9001 and token == "access-one"
            calls.append(order_id)
            if (pause_at == "intake" and len(calls) == 1) or (
                pause_at == "issue" and len(calls) == 2
            ):
                store.transition(
                    scope, active.installation_id, expected_revision=active.revision,
                    state=BlingInstallationState.PAUSED,
                )
            return {**remote}

        def update(order_id, status_id, token):
            assert order_id == 9001 and token == "access-one" and status_id == 100
            writes.append((order_id, status_id))
            remote["situacao"] = {"id": status_id}

        # Reuse the real canonical provider issuance handler, with a synthetic
        # fiscal transport in place of real SEFAZ/A1 configuration.
        def fiscal_factory(*, certificate_vault):
            assert certificate_vault is not None
            return lambda service: {
                "issueFiscalDocument": build_provider_issuance_handler(
                    service,
                    resolve_prepared=service.load_prepared_document_authorization,
                    gateway=FiscalGatewayClient(provider),
                ),
            }

        monkeypatch.setattr(bling_worker, "fetch_sales_order", fetch)
        monkeypatch.setattr(bling_worker, "update_sales_order_status", update)
        monkeypatch.setattr(bling_worker, "build_runtime_fiscal_handler_factory", fiscal_factory)
        worker = BlingMultiTenantWorkerComposition(db, store, oauth, vault=Mock())

        password = "synthetic-native-worker-journey"
        hasher = ScryptPasswordHasher()
        identity = HumanIdentityService(
            accounts=InMemoryHumanAccountRepository((HumanAccount(
                account_id="operator", email="operator@example.test",
                password_hash=hasher.hash(password), tenant_id=scope.tenant_id,
                role=PortalRole("owner"), unit_ids=frozenset({scope.unit_id}),
            ),)),
            sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
        )
        app = create_app(human_identity=identity)
        app.include_router(build_multitenant_bling_ingress(application, store, oauth))
        app.include_router(build_bling_operations_router(
            identity, store, BlingOperationsService(db, store, oauth),
        ))
        body = json.dumps({
            "eventId": "native-worker-journey", "companyId": active.company_id,
            "event": "order.created", "data": {"id": 9001},
            "date": datetime.now(UTC).isoformat(), "version": "v1",
        }).encode()
        signed = {"X-Bling-Signature-256": "sha256=" + hmac.digest(
            secret.encode(), body, "sha256",
        ).hex()}
        webhook = f"/webhooks/bling/installations/{active.installation_id}"
        detail = f"/v1/portal/integrations/bling/installations/{active.installation_id}/orders/9001"
        with TestClient(app, base_url="https://nfcore.test") as client:
            assert client.post(webhook, content=body, headers=signed).status_code == 202
            assert client.post(webhook, content=body, headers=signed).status_code == 202
            first = worker.run_cycle()
            assert first.claimed == 1
            assert calls == [9001] and provider.calls == 0 and writes == []
            if pause_at == "intake":
                assert first.succeeded == 0
                assert orders.get(9001) is None
                assert worker.run_cycle().claimed == 0
                return
            assert first.succeeded == 1
            row = orders.get(9001)
            assert row is not None and row["state"] == "review_required"
            for other, partition in views[1:]:
                assert BlingOrders(db, partition, other.company_id).get(9001) is None

            assert client.post("/v1/auth/login", json={
                "email": "operator@example.test", "password": password,
            }).status_code == 200
            assert client.get(detail).json()["order"]["snapshot_sha256"] == row["snapshot_sha256"]
            prepare(application, scope)
            decision = {"snapshot_sha256": row["snapshot_sha256"], "document_id": "doc-test"}
            assert client.post(detail + "/approve-prepared", json=decision).status_code == 403
            csrf = {"X-CSRF-Token": client.cookies.get("nfcore_csrf")}
            approved = client.post(detail + "/approve-prepared", json=decision, headers=csrf)
            assert approved.status_code == 200 and approved.json()["order"]["state"] == "queued"
            second = worker.run_cycle()
            assert second.claimed == 1
            if pause_at == "issue":
                assert calls == [9001, 9001]
                assert second.succeeded == 0 and provider.calls == 0 and writes == []
                assert orders.get(9001)["state"] == "queued"
                assert worker.run_cycle().claimed == 0
                return

            assert second.succeeded == 1 and provider.calls == 1
            third = worker.run_cycle()
            assert third.claimed == third.succeeded == 1
            assert calls == [9001, 9001, 9001] and writes == [(9001, 100)]
            assert orders.get(9001)["state"] == "authorized"
            assert client.get(detail).json()["order"]["state"] == "authorized"
            assert client.post(webhook, content=body, headers=signed).status_code == 202
            assert worker.run_cycle().claimed == 0
            assert provider.calls == 1 and writes == [(9001, 100)]
