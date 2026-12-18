"""R1-RTC B9 em PostgreSQL real: a jornada do Fundo de Compensação do ICMS pelo
Portal, com a mesma sessão, unidade, CSRF e step-up do contador da T13."""
import os
from datetime import timedelta
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from test_economy_schema_postgres import _scope, _t12_register_issuer
from test_icms_compensation_fund_postgres import FACTS

from kordena_fiscal.cognitive.composition import build_cognitive_router
from kordena_fiscal.cognitive.icms_fund_api import build_icms_fund_runner
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    HumanIdentityService,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.web import create_app
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER


class _Reader:
    def __init__(self, database):
        self._database = database

    def snapshot(self, *, authority):
        return {}

    def execute(self, **kwargs):
        raise AssertionError("B9 must never execute a fiscal operation")

    def surface(self, *, surface_id, authority, unit_id=None, environment=None, **kwargs):
        if surface_id != "units":
            return ()
        with self._database() as uow:
            unit = uow.control_plane.get_unit(authority.tenant_id, unit_id)
        if unit is None:
            return ()
        return ({"unit_id": unit.unit_id, "tenant_id": unit.tenant_id,
                 "enabled_environments": [e.value for e in unit.enabled_environments]},)


def _web(database, scope, *, role, step_up, configured=True):
    reader = _Reader(database)
    password = "synthetic-b9-test-password"
    hasher = ScryptPasswordHasher()
    account = HumanAccount(
        account_id=f"b9-{role}", email=f"{role}@example.com",
        password_hash=hasher.hash(password), tenant_id=scope.tenant_id,
        role=PortalRole(role), unit_ids=frozenset({scope.unit_id}),
    )
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((account,)),
        sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
        session_ttl=timedelta(hours=8),
    )
    router = build_cognitive_router(
        identity, reader, {"NFCORE_COGNITIVE_ENABLED": "true"},
        icms_fund_runner=build_icms_fund_runner(
            reader, database.economy, database, step_up,
        ) if configured else None,
    )
    web = TestClient(
        create_app(human_identity=identity, portal_executor=reader, cognitive_router=router),
        base_url="https://nfcore.test",
    )
    assert web.post("/v1/auth/login", json={"email": account.email, "password": password}
                    ).status_code == 200
    return web


def _post(web, body, *, csrf=True):
    return web.post(
        "/v1/portal/cognitive/economy/icms-fund", json=body,
        headers={CSRF_HEADER: web.cookies.get(CSRF_COOKIE)} if csrf else {},
    )


def test_real_postgres_icms_fund_portal_journey(monkeypatch):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for R1-RTC B9")
    suffix = uuid4().hex
    schema_name, role_name = "b9_test_" + suffix, "b9_role_" + suffix
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(
            sql.Identifier(role_name)))
        try:
            uri = urlsplit(dsn)
            query = dict(parse_qsl(uri.query, keep_blank_values=True))
            query["options"] = f"-c search_path={schema_name}"
            database = PostgresFiscalDatabase(
                urlunsplit(uri._replace(query=urlencode(query, quote_via=quote))))
            database.initialize(enable_economy=True, economy_runtime_role=role_name)
            monkeypatch.setenv("NFCORE_ECONOMY_ENABLED", "true")
            monkeypatch.setenv("NFCORE_ECONOMY_RUNTIME_ROLE", role_name)
            scope = _scope(tenant="tenant-b9")
            _t12_register_issuer(database, scope)
            _journey(database, scope)
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))
            admin.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role_name)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role_name)))


def _journey(database, scope):
    fresh = False

    def step_up(session_id, instant):
        return fresh and bool(session_id) and instant.tzinfo is not None

    base = {"unit_id": scope.unit_id, "environment": scope.environment.value,
            "competence": "2026-12-01"}
    listing = base | {"action": "list"}
    accountant = _web(database, scope, role="accountant", step_up=step_up)
    owner = _web(database, scope, role="owner", step_up=step_up)
    anonymous = TestClient(accountant.app, base_url="https://nfcore.test")
    assert _post(anonymous, listing, csrf=False).status_code == 401
    assert _post(accountant, listing, csrf=False).status_code == 403
    assert _post(accountant, listing | {"unit_id": "foreign"}).status_code == 403
    assert _post(accountant, listing | {"tenant_id": "fake"}).status_code == 400
    assert _post(accountant, base | {"action": "delete"}).status_code == 400
    assert _post(accountant, listing | {"record_id": "x"}).status_code == 400
    unconfigured = _web(database, scope, role="accountant", step_up=step_up, configured=False)
    assert _post(unconfigured, listing).status_code == 503
    empty = _post(owner, listing)
    assert empty.status_code == 200, empty.text
    assert empty.json()["records"] == [] and empty.json()["can_record"] is False
    assert empty.json()["transmission_authorized"] is False
    assert empty.json()["estimated_cents"] is None

    triage = base | {"action": "triage", "facts": FACTS}
    assert _post(owner, triage).json()["detail"]["code"] == "ACCOUNTANT_REQUIRED"
    no_mfa = _web(database, scope, role="accountant", step_up=None)
    assert _post(no_mfa, triage).status_code == 503
    refused = _post(accountant, triage)
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "STEP_UP_REQUIRED"
    fresh = True
    bad = _post(accountant, base | {"action": "triage", "facts": {"tax": "ICMS"}})
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "ICMS_FUND_EVIDENCE_INVALID"
    created = _post(accountant, triage)
    assert created.status_code == 200, created.text
    record = created.json()
    assert record["created"] is True and record["version"] == 1
    assert record["stage"] == "triage" and record["next_stage"] == "habilitation_requested"
    assert record["can_record"] is True and record["transmission_authorized"] is False
    assert _post(accountant, triage).json()["created"] is False

    milestone = base | {"action": "milestone", "record_id": record["record_id"],
                        "milestone": {"stage": "habilitation_requested", "on": "2027-02-01",
                                      "evidence_reference": "protocolo sintético B9"}}
    assert _post(accountant, milestone | {"milestone": milestone["milestone"] | {
        "stage": "reconciled"}}).status_code == 422
    assert _post(accountant, milestone | {"milestone": milestone["milestone"] | {
        "actor": "forged"}}).status_code == 422
    stepped = _post(accountant, milestone)
    assert stepped.status_code == 200, stepped.text
    assert stepped.json()["stage"] == "habilitation_requested"
    assert [row["version"] for row in stepped.json()["history"]] == [2, 1]

    view = _post(owner, base | {"action": "view", "record_id": record["record_id"]})
    assert view.status_code == 200
    assert view.json()["milestones"][0]["evidence_reference"] == "protocolo sintético B9"
    assert view.json()["can_record"] is False
    listed = _post(owner, listing).json()["records"]
    assert [row["record_id"] for row in listed] == [record["record_id"]]
    assert listed[0]["next_stage"] == "habilitation_decided"
    assert _post(owner, base | {"action": "view", "record_id": "icms-fund-missing"}
                 ).status_code == 422
