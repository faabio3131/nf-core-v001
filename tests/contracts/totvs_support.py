"""Synthetic TOTVS deployments using the ERP-04 real sandbox gateway."""

from dataclasses import replace
from uuid import uuid4

import pytest
from test_erp_credentials import (
    ErpCredentialError,
    ErpCredentialMethod,
    ErpDurableIngress,
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
    _persist_inventory_installation,
    _World,
)

from kordena_fiscal.integrations.totvs_sandbox import (
    Capture,
    ErpContractError,
    Profile,
    Proof,
    ReviewRequired,
    canonical_erp_json,
    digest,
)

MODES = [
    "normal",
    "revoke",
    "mismatch",
    "edition",
    "branch",
    "code",
    "timeout",
    "lost",
    "deny",
    "wrong-key",
    "stale",
    "alias",
    "scope",
    "bad-json",
    "duplicate",
    "rate",
    "foreign",
    "digest",
    "grant",
    "expired",
    "document",
    "disabled",
    "identity",
    "tenant",
    "unit",
    "host",
    "environment",
]


def journey(db, adapter, profile: Profile, customer, row, mode):
    if mode == "edition":
        with pytest.raises(ReviewRequired):
            adapter.route(
                replace(profile, key=replace(profile.key, product_version="other")), customer
            )
        return
    if mode == "code":
        with pytest.raises(ReviewRequired):
            adapter.route(profile, "../other")
        return
    world = _World(
        db,
        ErpCredentialMethod.OAUTH2,
        tenant_id=f"tv-{uuid4().hex}",
        totvs=(adapter, profile, customer),
    )
    world.verifier.proof = replace(
        world.verifier.proof, issuer=profile.issuer, scopes=frozenset({profile.scope})
    )

    def snapshot():
        return canonical_erp_json(row)

    expected = canonical_erp_json({**row, adapter.alias: "New"})
    approval = (digest(snapshot()), digest(expected)) if mode != "deny" else None
    authority, selected, args = _persist_inventory_installation(
        world, totvs=(adapter, dict(profile=profile, customer=customer, approval=approval))
    )
    capture = Capture(authority, selected, profile, customer)
    if mode == "scope":
        world.verifier.proof = replace(world.verifier.proof, scopes=frozenset({"other"}))
    if mode == "expired":
        from datetime import timedelta

        world.now += timedelta(hours=2)
    if mode in {"scope", "expired"}:
        with pytest.raises((ErpCredentialError, ErpContractError)), world.prepare():
            pytest.fail("Unexpected credential")
        return
    if mode == "stale":
        row["name"] = "Changed"
    if mode == "identity":
        row["code" if adapter.resource == "protheus" else "id"] = "wrong"

    class Service:
        writes = 0

        def get(self, url, params):
            assert (url, params) == adapter.route(profile, customer)
            if mode == "bad-json":
                return 200, b"["
            if mode == "duplicate":
                return 200, b'{"name":"a","name":"b"}'
            return (429 if mode == "rate" else 200), snapshot()

        def submit(self, method, url, body):
            assert method == adapter.verb and body == expected and url == world.url
            self.writes += 1
            if mode != "lost":
                row[adapter.alias] = "New"
            if mode in {"lost", "timeout"}:
                raise TimeoutError
            return 200

    class Verifier:
        def verify(self, selection, identifier, raw):
            assert selection == selected and identifier == customer
            return Proof(
                replace(selected, configuration_revision=3) if mode == "foreign" else selected,
                replace(profile, branch="other") if mode == "branch" else profile,
                "bad" if mode == "document" else "11222333000181",
                customer,
                "0" * 64 if mode == "digest" else digest(raw),
            )

    sim = Service()
    verifier = Verifier()
    with world.prepare() as key:
        assert key.header()[0] == "Authorization"
        if mode == "revoke":
            authority.configure(**{**args, "expected_revision": 1, "active": False})
        if mode in {"tenant", "unit", "host", "environment"}:
            from kordena_fiscal.domain import FiscalEnvironment

            changes = {
                "tenant": {"tenant_id": "other"},
                "host": {"host_namespace": "other"},
                "unit": {"unit_id": "other"},
                "environment": {"environment": FiscalEnvironment.PRODUCTION},
            }
            other = replace(
                selected.binding, scope=replace(selected.binding.scope, **changes[mode])
            )
            capture = replace(capture, selection=replace(selected, binding=other))
        if mode == "disabled":
            capture = replace(capture, selection=replace(selected, active=False))
        if mode == "grant":
            capture = replace(capture, customer_id=customer[:-1] + "8")
        if mode == "mismatch":
            capture = replace(capture, profile=replace(profile, contract_sha256="f" * 64))
        if mode == "wrong-key":
            world.revoke_egress()
        if mode not in {"normal", "timeout"}:
            for _ in range(2):
                with pytest.raises((ErpContractError, ErpCredentialError)):
                    capture.return_alias(key, sim, verifier, "Other" if mode == "alias" else "New")
            assert sim.writes == int(mode == "lost")
            return
        for _ in range(2):
            assert capture.return_alias(key, sim, verifier, "New") == expected
        assert sim.writes == 1
        security = WebhookSecurity(
            key_resolver=InMemoryWebhookKeyRing(
                active_key_id="test-key", keys={"test-key": b"s" * 32}
            ),
            signing_key_id="test-key",
        )

        class Signatures:
            def verification_security(self, resolved):
                return security if resolved.selection == selected else None

        ingress = ErpDurableIngress(
            world.runtime,
            db,
            Signatures(),
            limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
        )

        def receive():
            return capture.collect(
                key,
                sim,
                verifier,
                world.runtime,
                ingress,
                security,
                captured_at=world.now,
                observed_at=world.now,
                request_id="tv-1",
                competence="2026-12",
            )

        first = receive()
        second = receive()
        assert first.outbox_entry_id == second.outbox_entry_id and second.delivery_replay
