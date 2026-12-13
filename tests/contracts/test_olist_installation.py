"""Olist internal installation and OAuth state use canonical database/auth CAS."""

from __future__ import annotations

import hashlib
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest

from kordena_fiscal.connectors.olist_v3_api import OlistApiError, OlistSandboxAccountReadBudget
from kordena_fiscal.connectors.olist_v3_oauth import OlistTokenSet
from kordena_fiscal.contingency.outbox import FiscalOutboxStatus
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalEnvironment,
    FiscalUnitId,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding, canonical_erp_json
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress
from kordena_fiscal.integrations.erp_registry import ErpConnectorRuntime, ErpRegistryError
from kordena_fiscal.integrations.erp_review_worker import build_erp_review_worker
from kordena_fiscal.integrations.olist_authenticated_source import OlistAuthenticatedSnapshotSource
from kordena_fiscal.integrations.olist_installation import OlistSandboxInstallationAuthority
from kordena_fiscal.integrations.olist_oauth_lifecycle import (
    OlistAccountProof,
    OlistSandboxOAuthLifecycle,
)
from kordena_fiscal.integrations.olist_v3 import (
    OlistReviewRequired,
    OlistSandboxIngress,
    olist_sandbox_registry,
)
from kordena_fiscal.integrations.olist_v3_pull import (
    OlistCollectedDetail,
    OlistCollectedPage,
    OlistSandboxPull,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    HumanIdentityService,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.security.human_mfa import HumanMfaService, InMemoryHumanMfaStore
from kordena_fiscal.security.s2s import (
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
)
from kordena_fiscal.vault.local_signing_vault import LocalSigningVault


@pytest.fixture(params=["sqlite", "postgres"])
def db(request, tmp_path):
    if request.param == "postgres":
        dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
        if not dsn:
            pytest.skip("real PostgreSQL CI DSN is required")
        result = PostgresFiscalDatabase(dsn)
    else:
        result = SqliteFiscalDatabase(tmp_path / "olist-authority.sqlite3")
    result.initialize()
    try:
        yield result
    finally:
        if request.param == "postgres":
            result.close()


class World:
    def __init__(self, db):
        self.db = db
        self.now = datetime.now(UTC)
        identifier = uuid4().hex
        self.host = HostScope(HostNamespace("olist"), "account-" + identifier, "branch-1")
        canonical = FiscalAccountBinding(
            "olist-" + identifier, self.host,
            FiscalAccountId("tenant-" + identifier), FiscalUnitId("unit-1"),
        )
        self.scope = canonical.to_execution_scope(
            environment=FiscalEnvironment.HOMOLOGATION, correlation_id="olist-authority-test",
        )
        self.binding = ErpInstallationBinding(
            self.scope, "olist", "Olist ERP", "v3", "installation-1",
            "account-1", "11222333000181", "branch-1",
        )
        with db() as uow:
            uow.control_plane.add_organization(
                FiscalOrganization(self.scope.tenant_id, "Synthetic Olist"),
            )
            uow.control_plane.add_unit(FiscalUnitRegistration(
                self.scope.tenant_id, self.scope.unit_id, "Synthetic unit",
            ))
            uow.bindings.add(canonical)
            uow.commit()
        account = HumanAccount(
            account_id="olist-admin", email="olist-admin@example.test",
            password_hash="synthetic-unused-hash", tenant_id=self.scope.tenant_id,
            role=PortalRole.OWNER, unit_ids=frozenset({self.scope.unit_id}),
            platform_admin=True,
        )
        self.identity = HumanIdentityService(
            accounts=InMemoryHumanAccountRepository((account,)),
            sessions=InMemoryWebSessionRepository(), password_hasher=ScryptPasswordHasher(),
        )
        self.mfa_store = InMemoryHumanMfaStore()
        self.mfa = HumanMfaService(store=self.mfa_store, encryption_key=bytes(range(32)))
        self.account = account
        self.session = self.new_session(step_up=True)

    def new_session(self, *, step_up):
        session = self.identity.issue_session(self.account, now=self.now)
        actor = self.identity.authenticate_session(
            session_token=session.session_token, now=self.now,
        )
        if step_up:
            self.mfa_store.record_step_up(actor.session_id, self.account.account_id, self.now)
        return session

    def authority(self, *, enabled=True, environment="test"):
        return OlistSandboxInstallationAuthority(
            self.db, self.host, self.identity, self.mfa, runtime_environment=environment,
            enabled=enabled, clock=lambda: self.now,
        )

    def credentials(self, session=None):
        session = session or self.session
        return {"session_token": session.session_token, "csrf_token": session.csrf_token}

    def change(self, revision, *, active=True, binding=None, operations=None, credentials=None):
        return self.authority().change(
            binding or self.binding, operations or frozenset({"read-product", "read-sale"}),
            active=active, expected_revision=revision,
            **(credentials or self.credentials()),
        )


def test_durable_installation_scope_consent_and_cas(db):
    world = World(db)
    assert world.authority().resolve_active(world.scope) is None
    first = world.change(0)
    assert world.authority().resolve_active(world.scope) == first
    assert world.authority(enabled=False).resolve_active(world.scope) is None
    assert world.authority(environment="production").resolve_active(world.scope) is None
    runtime = ErpConnectorRuntime(
        olist_sandbox_registry(), world.authority(), sandbox_enabled=True,
    )
    resolved = runtime.resolve_facts(world.scope, "installation-1", "read-sale")
    assert resolved.selection == first
    for scope in (
        replace(world.scope, tenant_id="foreign"),
        replace(world.scope, unit_id="foreign"),
        replace(world.scope, host_namespace="foreign"),
        replace(world.scope, environment=FiscalEnvironment.PRODUCTION),
    ):
        assert world.authority().resolve_active(scope) is None
    with pytest.raises(ErpRegistryError):
        runtime.resolve_facts(world.scope, "installation-1", "read-company")
    with pytest.raises(OlistReviewRequired):
        world.change(0)
    with pytest.raises(OlistReviewRequired):
        world.change(1, binding=replace(world.binding, external_branch_id="other"))
    with pytest.raises(OlistReviewRequired):
        world.change(1, operations=frozenset({"write-xml"}))
    paused = world.change(1, active=False)
    assert not paused.active and paused.configuration_revision == 2
    assert world.authority().resolve_active(world.scope) is None
    resumed = world.change(2, operations=frozenset({"read-product"}))
    assert resumed.configuration_revision == 3
    assert world.authority().resolve_active(world.scope) == resumed
    with pytest.raises(ErpRegistryError):
        runtime.resolve_facts(world.scope, "installation-1", "read-sale")
    with db() as uow:
        events = uow.control_plane.list_audit(world.scope.tenant_id)
        assert len([event for event in events if event.target_type == "erp_installation"]) == 3


def test_oauth_state_bound_to_session_revision_and_single_consumption(db):
    world = World(db)
    first = world.change(0)
    authority = world.authority()
    args = (world.scope, "installation-1")
    state = authority.begin_oauth(*args, **world.credentials())
    digest = hashlib.sha256(state.encode()).hexdigest()
    with db() as uow:
        receipt = uow.commercial.configuration_receipt(world.scope, "erp-olist-oauth:" + digest)
        assert receipt is not None and receipt["consumed"] is False
        assert state not in repr(receipt)
        assert "access_token" not in receipt and "refresh_token" not in receipt
    other_session = world.new_session(step_up=True)
    with pytest.raises(OlistReviewRequired):
        authority.consume_oauth(*args, state, **world.credentials(other_session))
    assert world.authority().consume_oauth(*args, state, **world.credentials()) == first
    with pytest.raises(OlistReviewRequired):
        world.authority().consume_oauth(*args, state, **world.credentials())
    stale = authority.begin_oauth(*args, **world.credentials())
    world.change(1, active=False)
    world.change(2)
    with pytest.raises(OlistReviewRequired):
        authority.consume_oauth(*args, stale, **world.credentials())
    expired = authority.begin_oauth(*args, **world.credentials())
    world.now += timedelta(minutes=6)
    # Renew step-up so expiry, not missing MFA, is the rejecting authority.
    actor = world.identity.authenticate_session(
        session_token=world.session.session_token, now=world.now,
    )
    world.mfa_store.record_step_up(actor.session_id, world.account.account_id, world.now)
    with pytest.raises(OlistReviewRequired, match="expired"):
        authority.consume_oauth(*args, expired, **world.credentials())


def test_installation_denies_missing_csrf_and_step_up(db):
    world = World(db)
    with pytest.raises(OlistReviewRequired):
        world.change(0, credentials={**world.credentials(), "csrf_token": "invalid"})
    no_mfa = world.new_session(step_up=False)
    with pytest.raises(OlistReviewRequired):
        world.change(0, credentials=world.credentials(no_mfa))
    assert world.authority().resolve_active(world.scope) is None


def test_persisted_authority_composes_with_same_transaction_ingress_and_worker(db):
    world = World(db)
    selected = world.change(0, operations=frozenset({"read-product"}))
    authority = world.authority()
    runtime = ErpConnectorRuntime(
        olist_sandbox_registry(), authority, sandbox_enabled=True,
    )
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"o" * 32},
        ), signing_key_id="test-key",
    )

    class SecurityAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    def adapter():
        return OlistSandboxIngress(runtime, ErpDurableIngress(
            runtime, db, SecurityAuthority(),
            limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
        ), security)

    raw = canonical_erp_json({
        "id": 71, "sku": "SKU-71", "descricao": "Synthetic product", "unidade": "UN",
    })
    kwargs = {
        "captured_at": world.now, "observed_at": world.now,
        "competence": world.now.strftime("%Y-%m"), "request_id": "read-1",
    }
    args = (world.scope, "installation-1", "product", raw)
    first = adapter().receive(*args, **kwargs)
    replay = adapter().receive(*args, **kwargs)
    assert replay.semantic_replay and replay.delivery_replay
    assert replay.outbox_entry_id == first.outbox_entry_id
    worker = build_erp_review_worker(db, world.authority(), world.scope, lambda: world.now)
    result = worker.run_once(now=world.now)
    assert len(result) == 1
    assert result[0].entry_id == first.outbox_entry_id
    assert result[0].status is FiscalOutboxStatus.SUCCEEDED
    assert worker.run_once(now=world.now) == ()
    world.change(1, active=False)
    with pytest.raises(ErpRegistryError):
        adapter().receive(*args, **kwargs)


@pytest.mark.parametrize("failure", ["none", "timeout", "pause", "wrong-account", "in-flight"])
def test_oauth_encrypted_rotation_fencing_and_recovery(db, tmp_path, failure):
    world = World(db)
    selected = world.change(0)
    authority = world.authority()
    key = bytes(range(32))
    directory = tmp_path / "olist-token-vault"
    directory.mkdir(mode=0o700)
    calls = []
    service = None

    class Transport:
        def exchange(self, code, *, now):
            assert code == "synthetic-code"
            calls.append("exchange")
            return self.tokens("one", now)

        def refresh(self, refresh_token, *, now):
            assert refresh_token == "synthetic-refresh-one"
            calls.append("refresh")
            if failure == "timeout":
                raise TimeoutError("synthetic-refresh-one")
            if failure == "pause":
                world.change(1, active=False)
            if failure == "in-flight":
                with pytest.raises(OlistReviewRequired):
                    service.access_token(world.scope, "installation-1")
            return self.tokens("two", now)

        @staticmethod
        def tokens(suffix, now):
            return OlistTokenSet(
                "synthetic-access-" + suffix, "synthetic-refresh-" + suffix,
                now + timedelta(minutes=1), now + timedelta(hours=2),
                frozenset({"openid"}),
            )

    class Verify:
        def verify(self, selection, access_token):
            binding = selection.binding
            company = (
                "wrong" if failure == "wrong-account" and access_token.endswith("two")
                else binding.external_company_id
            )
            return OlistAccountProof(
                binding.external_account_id, company, binding.external_branch_id,
                selection.enabled_operations,
            )

    def restarted():
        return OlistSandboxOAuthLifecycle(
            world.authority(), db, LocalSigningVault(directory=directory, master_key=key),
            Transport(), Verify(), runtime_environment="test", enabled=True,
            clock=lambda: world.now,
        )

    args = (world.scope, "installation-1")
    state = authority.begin_oauth(*args, **world.credentials())
    service = restarted()
    service.complete(*args, state, "synthetic-code", **world.credentials())
    with pytest.raises(OlistReviewRequired):
        service.complete(*args, state, "synthetic-code", **world.credentials())
    assert service.access_token(*args) == "synthetic-access-one"
    assert restarted().access_token(*args) == "synthetic-access-one"
    assert calls == ["exchange"]
    secret_files = list(directory.iterdir())
    assert len(secret_files) == 1
    assert b"synthetic-access" not in secret_files[0].read_bytes()
    assert b"synthetic-refresh" not in secret_files[0].read_bytes()
    with db() as uow:
        receipts = uow.commercial.list_configuration_receipts(
            world.scope, "erp-olist-oauth-token-",
        )
        assert len(receipts) == 1
        assert receipts[0]["version"] == 1
        assert receipts[0]["status"] == "active"
        assert "synthetic-access" not in repr(receipts)
        assert "synthetic-refresh" not in repr(receipts)

    world.now += timedelta(seconds=40)
    if failure in {"none", "in-flight"}:
        assert restarted().access_token(*args) == "synthetic-access-two"
        assert len(list(directory.iterdir())) == 2
        assert restarted().access_token(*args) == "synthetic-access-two"
        world.change(1, active=False)
    else:
        with pytest.raises(OlistReviewRequired, match="fresh authorization"):
            restarted().access_token(*args)
    with pytest.raises(OlistReviewRequired):
        restarted().access_token(*args)
    assert calls == ["exchange", "refresh"]
    assert authority.resolve_active(world.scope) != selected or failure in {
        "timeout", "wrong-account",
    }
    if failure in {"timeout", "wrong-account"}:
        fresh_state = authority.begin_oauth(*args, **world.credentials())
        restarted().complete(*args, fresh_state, "synthetic-code", **world.credentials())
        assert restarted().access_token(*args) == "synthetic-access-one"
        assert calls == ["exchange", "refresh", "exchange"]


def test_oauth_lifecycle_disabled_never_calls_provider(db, tmp_path):
    world = World(db)
    world.change(0)
    authority = world.authority()
    args = (world.scope, "installation-1")
    state = authority.begin_oauth(*args, **world.credentials())

    class Denied:
        def exchange(self, *args, **kwargs):
            pytest.fail("disabled composition called exchange")

        def refresh(self, *args, **kwargs):
            pytest.fail("disabled composition called refresh")

        def verify(self, *args, **kwargs):
            pytest.fail("disabled composition called verifier")

    vault = LocalSigningVault(directory=tmp_path, master_key=bytes(range(32)))
    for environment, enabled in (("test", False), ("production", True)):
        service = OlistSandboxOAuthLifecycle(
            authority, db, vault, Denied(), Denied(), runtime_environment=environment,
            enabled=enabled, clock=lambda: world.now,
        )
        with pytest.raises(OlistReviewRequired):
            service.complete(*args, state, "synthetic-code", **world.credentials())
        with pytest.raises(OlistReviewRequired):
            service.access_token(*args)


def test_projected_capture_survives_restart_before_ingress_and_replay(db):
    world = World(db)
    selected = world.change(0, operations=frozenset({"read-product"}))
    runtime = ErpConnectorRuntime(
        olist_sandbox_registry(), world.authority(), sandbox_enabled=True,
    )
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"c" * 32},
        ), signing_key_id="test-key",
    )

    class SecurityAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    calls = []

    class Source:
        def collect(self, resolved, kind, *, limit, offset):
            calls.append(offset)
            assert kind == "product"
            identifier = 71 + offset
            detail = canonical_erp_json({
                "id": identifier, "sku": "SKU-71",
                "descricao": "Synthetic product", "unidade": "UN",
            })
            page = canonical_erp_json({
                "itens": [{"id": identifier}],
                "paginacao": {"limit": limit, "offset": offset, "total": 2},
            })
            return OlistCollectedPage(page, (
                OlistCollectedDetail(detail, world.now, world.now, world.now.strftime("%Y-%m")),
            ))

    def adapter():
        ingress = ErpDurableIngress(
            runtime, db, SecurityAuthority(),
            limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
        )
        pull = OlistSandboxPull(
            runtime, ingress, Source(), security, lambda: world.now,
            limit=1, capture_factory=db,
        )
        return ingress, pull

    args = (world.scope, "installation-1", "read-product", "catalog")
    ingress, pull = adapter()
    request = ingress.next_page_request(*args, 0)
    resolved = runtime.resolve_facts(*args[:3])
    transport = pull.transport(resolved)
    assert transport is not None and request is not None
    transport.fetch(request)
    # Simulate a crash after immutable capture but before ERP-06 commit.
    assert calls == [0]
    world.now += timedelta(seconds=1)
    first = adapter()[1].pull_next(*args, 0, now=world.now)
    assert first is not None and not first.replay
    replay = adapter()[1].pull_next(*args, 0, now=world.now)
    assert replay is not None and replay.replay
    assert first.checkpoint_id == replay.checkpoint_id
    assert first.records[0].outbox_entry_id == replay.records[0].outbox_entry_id
    assert calls == [0]
    second = adapter()[1].pull_next(*args, 1, now=world.now)
    assert second is not None and second.next_cursor is None
    assert adapter()[1].pull_next(*args, 2, now=world.now) is None
    assert calls == [0, 1]
    world.change(1, active=False)
    with pytest.raises(ErpRegistryError):
        adapter()[1].pull_next(*args, 0, now=world.now)


@pytest.mark.parametrize("scenario", [
    "success", "pause", "disabled", "missing-product-permission", "rate-limit",
    "slow-page", "rescan",
])
def test_authenticated_wire_to_durable_capture_and_recovery(db, tmp_path, scenario):
    world = World(db)
    operations = frozenset({"read-sale", "read-product"})
    if scenario == "missing-product-permission":
        operations = frozenset({"read-sale"})
    selected = world.change(0, operations=operations)
    authority = world.authority()
    runtime = ErpConnectorRuntime(
        olist_sandbox_registry(), authority, sandbox_enabled=True,
    )
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(
            active_key_id="test-key", keys={"test-key": b"a" * 32},
        ), signing_key_id="test-key",
    )

    class SecurityAuthority:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    class OAuth:
        def exchange(self, code, *, now):
            assert code == "synthetic-code"
            return OlistTokenSet(
                "synthetic-access", "synthetic-refresh",
                now + timedelta(hours=1), now + timedelta(hours=2),
                frozenset({"openid"}),
            )

        def refresh(self, *args, **kwargs):
            pytest.fail("unexpected refresh")

    class Verify:
        def verify(self, selection, access_token):
            assert access_token == "synthetic-access"
            return OlistAccountProof(
                selection.binding.external_account_id, selection.binding.external_company_id,
                selection.binding.external_branch_id, selection.enabled_operations,
            )

    vault = LocalSigningVault(directory=tmp_path, master_key=bytes(range(32)))

    def lifecycle():
        return OlistSandboxOAuthLifecycle(
            authority, db, vault, OAuth(), Verify(), runtime_environment="test",
            enabled=True, clock=lambda: world.now,
        )

    args = (world.scope, "installation-1")
    state = authority.begin_oauth(*args, **world.credentials())
    lifecycle().complete(*args, state, "synthetic-code", **world.credentials())
    budget_now = [100.0]
    budget = OlistSandboxAccountReadBudget(max_requests=10, clock=lambda: budget_now[0])
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200
    response.getheaders.return_value = [
        ("X-RateLimit-Limit", "120"), ("X-RateLimit-Remaining", "100"),
        ("X-RateLimit-Reset", "05"),
    ]
    product = {"id": 71, "sku": "SKU-71", "descricao": "Synthetic product", "unidade": "UN"}
    sale = {
        "id": 91, "situacao": 3, "origemPedido": 0, "data": world.now.date().isoformat(),
        "cliente": {"id": 41, "nome": "Synthetic customer", "tipoPessoa": "J",
                    "cpfCnpj": "11222333000181"},
        "itens": [{"produto": {"id": 71, "sku": "SKU-71",
                              "descricao": "Synthetic product"},
                   "quantidade": 1, "valorUnitario": 10}],
        "valorTotalProdutos": 10, "valorFrete": 0, "valorDesconto": 0,
        "valorOutrasDespesas": 0, "valorTotalPedido": 10,
    }
    page = {"itens": [{"id": 91}], "paginacao": {"limit": 1, "offset": 0, "total": 1}}
    if scenario == "rate-limit":
        response.getheaders.return_value[1] = ("X-RateLimit-Remaining", "0")
    payloads = iter([page, page, sale, product] if scenario == "rate-limit" else [
        page, sale, product,
    ])

    def read(_maximum):
        payload = next(payloads)
        if scenario == "pause":
            world.change(1, active=False)
        if scenario == "slow-page":
            world.now += timedelta(seconds=45)
        return canonical_erp_json(payload)

    response.read.side_effect = read
    factory = Mock(return_value=connection)
    ingress = ErpDurableIngress(
        runtime, db, SecurityAuthority(),
        limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
    )

    def pull(*, enabled=True, environment="test"):
        return OlistAuthenticatedSnapshotSource(
            runtime, lifecycle(), budget, lambda: world.now, connection_factory=factory,
            runtime_environment=environment, enabled=enabled and scenario != "disabled",
        ).pull(ingress, security, db, limit=1)

    job = (*args, "read-sale", "sales")
    if scenario not in {"success", "rate-limit", "slow-page", "rescan"}:
        with pytest.raises((OlistReviewRequired, ErpRegistryError)):
            pull().pull_next(*job, 0, now=world.now)
        assert connection.request.call_count == (1 if scenario == "pause" else 0)
        return

    if scenario == "rate-limit":
        with pytest.raises(OlistApiError) as error:
            pull().pull_next(*job, 0, now=world.now)
        assert error.value.status == 429
        assert connection.request.call_count == 1
        pending = ingress.next_page_request(*job, 0)
        assert pending is not None and pending.sequence == 0 and pending.cursor is None
        budget_now[0] += 60
        response.getheaders.return_value[1] = ("X-RateLimit-Remaining", "100")
        connection.request.reset_mock()
        world.now += timedelta(seconds=1)

    if scenario == "slow-page":
        started = world.now
        first = pull().pull_next(*job, 0, now=started)
        assert first is not None and not first.replay
        assert world.now >= started + timedelta(seconds=135)
    else:
        resolved = runtime.resolve_facts(*args, "read-sale")
        request = ingress.next_page_request(*job, 0)
        transport = pull().transport(resolved)
        assert request is not None and transport is not None
        transport.fetch(request)
    assert [call.args[:2] for call in connection.request.call_args_list] == [
        ("GET", "/public-api/v3/pedidos?limit=1&offset=0"),
        ("GET", "/public-api/v3/pedidos/91"),
        ("GET", "/public-api/v3/produtos/71"),
    ]
    for call in connection.request.call_args_list:
        assert call.kwargs["headers"]["Authorization"] == "Bearer synthetic-access"
    world.now += timedelta(seconds=1)
    receipt = pull().pull_next(*job, 0, now=world.now)
    assert receipt is not None and receipt.next_cursor is None
    if scenario == "slow-page":
        assert receipt.replay and receipt.checkpoint_id == first.checkpoint_id
    replay = pull().pull_next(*job, 0, now=world.now)
    assert replay is not None and replay.replay
    assert replay.checkpoint_id == receipt.checkpoint_id
    assert connection.request.call_count == 3
    for enabled, environment in ((False, "test"), (True, "production")):
        with pytest.raises(OlistReviewRequired):
            pull(enabled=enabled, environment=environment).pull_next(*job, 0, now=world.now)
    assert connection.request.call_count == 3
    if scenario == "rescan":
        world.now += timedelta(minutes=2)
        budget_now[0] += 120
        payloads = iter([page, sale, product])
        repeated = pull().pull_next(*args, "read-sale", "sales-rescan", 0, now=world.now)
        assert repeated is not None and not repeated.replay
        assert repeated.records[0].semantic_replay
        assert not repeated.records[0].delivery_replay
        assert repeated.records[0].outbox_entry_id == receipt.records[0].outbox_entry_id
        assert repeated.checkpoint_id != receipt.checkpoint_id
        assert connection.request.call_count == 6
