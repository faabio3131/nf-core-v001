"""Olist internal installation and OAuth state use canonical database/auth CAS."""

from __future__ import annotations

import hashlib
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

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
from kordena_fiscal.integrations.olist_installation import OlistSandboxInstallationAuthority
from kordena_fiscal.integrations.olist_v3 import (
    OlistReviewRequired,
    OlistSandboxIngress,
    olist_sandbox_registry,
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
