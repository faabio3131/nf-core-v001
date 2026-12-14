from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from test_erp_credentials import (
    ErpDurableIngress,
    FixedWindowRateLimiter,
    InMemoryWebhookKeyRing,
    WebhookSecurity,
    _persist_inventory_installation,
    _World,
)

from kordena_fiscal.integrations.sap_odata import (
    Attestation,
    Capture,
    Deployment,
    ErpContractError,
    Review,
    canonical_erp_json,
    sha,
)

MODES = """normal expired tls csrf stale grant lost timeout conflict metadata identifier edition
account branch tenant duplicate malformed revoke
etag unchanged deny revision mismatch rate invalid""".split()


def journey(db, adapter, key, settings, identifier, row, mode):
    xml = (
        '<edmx:Edmx Version="4.0" xmlns:edmx="http://docs.oasis-open.org/odata/ns/edmx">'
        "<edmx:DataServices>"
        '<Schema xmlns="http://docs.oasis-open.org/odata/ns/edm" Namespace="Test">'
    )
    container = ""
    for name, fields in adapter.requirements.items():
        xml += f'<EntityType Name="{name}">'
        for k, v in fields.items():
            xml += f'<Property Name="{k}" Type="{v}"/>'
        xml += "</EntityType>"
        container += f'<EntitySet Name="{name}" EntityType="Test.{name}"/>'
    raw = (
        xml
        + '<EntityContainer Name="Service">'
        + container
        + "</EntityContainer></Schema></edmx:DataServices></edmx:Edmx>"
    ).encode()
    profile = Deployment("sap.example.test", *settings, sha(raw), "integration", 1)
    if mode in {"metadata", "identifier", "edition"}:
        with pytest.raises(Review):
            if mode == "metadata":
                changed = raw.replace(b"Edm.String", b"Edm.Boolean")
                adapter.metadata(replace(profile, metadata_sha256=sha(changed)), changed)
            elif mode == "identifier":
                adapter.path(profile, "../x")
            else:
                adapter.path(replace(profile, edition="unknown"), identifier)
        return
    world = _World(db, tenant_id=f"sap-{uuid4().hex}", sap=True)
    world.binding = replace(
        world.binding,
        provider=key.provider,
        product=key.product,
        product_version=key.product_version,
        external_company_id="11222333000181",
        external_account_id=profile.account,
        external_branch_id=profile.branch,
    )

    def snapshot():
        return canonical_erp_json(row)

    field = adapter.edit_field
    body = canonical_erp_json({field: "New"})
    row["@odata.etag"] = '"1"' if mode != "etag" else "*"
    approval = (sha(snapshot()), sha(body)) if mode != "grant" else None
    authority, selected, args = _persist_inventory_installation(
        world,
        sap=(
            adapter,
            dict(profile=profile, metadata=raw, identifier=identifier, approval=approval),
        ),
    )
    if mode == "revoke":
        authority.configure(**{**args, "active": False, "expected_revision": 1})
    if mode == "stale":
        row[field] = "Changed"
    if mode == "invalid":
        if adapter.kind == "sale":
            row["TotalNetAmount"] = "1.00"
        else:
            row["FederalTaxID"] = "00000000000000"
    if mode == "mismatch":
        row["SalesOrder" if adapter.kind == "sale" else "CardCode"] = "wrong"

    class Service:
        writes = 0

        def verify(self, s, url):
            d = replace(profile, **{mode: "other"}) if mode in {"account", "branch"} else profile
            return Attestation(
                selected,
                d,
                adapter.method,
                world.now,
                world.now + timedelta(seconds=0 if mode == "expired" else 60),
                url,
                mode != "tls",
                mode != "deny",
                mode != "csrf",
                None if mode == "basis" else sha(snapshot()),
            )

        def read(self, url):
            assert url == "https://sap.example.test" + adapter.path(profile, identifier)
            if mode == "duplicate":
                return 200, b'{"x":1,"x":2}'
            if mode == "malformed":
                return 200, b"["
            return (429 if mode == "rate" else 200), snapshot()

        def patch(self, url, etag, payload):
            assert etag == '"1"' and payload == body
            self.writes += 1
            if mode == "conflict":
                return 412
            if mode != "lost":
                row[field] = "New"
                if mode != "unchanged":
                    row["@odata.etag"] = '"2"'
            if mode in {"timeout", "lost"}:
                raise TimeoutError
            return 204

    sim = Service()
    capture = Capture(authority, selected, profile, identifier, sim, sim)
    if mode == "revision":
        capture = replace(capture, selection=replace(selected, configuration_revision=9))
    if mode == "tenant":
        b = replace(selected.binding, scope=replace(selected.binding.scope, tenant_id="other"))
        capture = replace(capture, selection=replace(selected, binding=b))
    if mode not in {"normal", "timeout"}:
        for _ in range(1 if mode == "unchanged" else 2):
            with pytest.raises(ErpContractError):
                capture.patch("New", "2026-12")
        assert sim.writes == int(mode in {"lost", "conflict", "unchanged"})
        return
    for _ in range(2):
        assert capture.patch("New", "2026-12") == snapshot()
    assert sim.writes == 1
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(active_key_id="test-key", keys={"test-key": b"s" * 32}),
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
            world.runtime,
            ingress,
            security,
            captured_at=world.now,
            observed_at=world.now,
            request_id="sap-1",
            competence="2026-12",
        )

    first = receive()
    second = receive()
    assert first.outbox_entry_id == second.outbox_entry_id and second.delivery_replay
