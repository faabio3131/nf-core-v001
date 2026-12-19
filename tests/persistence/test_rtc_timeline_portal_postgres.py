"""R1-RTC C5 em PostgreSQL real: a linha do tempo da reforma por empresa na
Central de Economia, com a mesma sessão, unidade e CSRF do Portal.

Só leitura: a rota não grava nada, não estima valor e não inventa alíquota.
"""
import os
from datetime import UTC, date, datetime, timedelta
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from test_economy_schema_postgres import _scope, _t12_register_issuer
from test_icms_compensation_fund_postgres import FACTS
from test_icms_fund_portal_postgres import _Reader

from kordena_fiscal.application.icms_compensation_fund_service import record_fund_triage
from kordena_fiscal.cognitive.composition import build_cognitive_router
from kordena_fiscal.cognitive.rtc_timeline_api import _regime, build_rtc_timeline_runner
from kordena_fiscal.domain import Cnpj, FiscalValidationError, TaxRegimeCode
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

ROUTE = "/v1/portal/cognitive/economy/rtc-timeline"


def _web(database, scope, *, configured=True):
    reader = _Reader(database)
    password = "synthetic-c5-test-password"
    hasher = ScryptPasswordHasher()
    account = HumanAccount(
        account_id="c5-owner", email="owner@example.com",
        password_hash=hasher.hash(password), tenant_id=scope.tenant_id,
        role=PortalRole.OWNER, unit_ids=frozenset({scope.unit_id}),
    )
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((account,)),
        sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
        session_ttl=timedelta(hours=8),
    )
    router = build_cognitive_router(
        identity, reader, {"NFCORE_COGNITIVE_ENABLED": "true"},
        rtc_timeline_runner=build_rtc_timeline_runner(
            reader, database.economy, database,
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
        ROUTE, json=body,
        headers={CSRF_HEADER: web.cookies.get(CSRF_COOKIE)} if csrf else {},
    )


def _counter(admin, schema_name):
    def count():
        return admin.execute(sql.SQL("SELECT count(*) FROM {}.fm_economy_snapshots").format(
            sql.Identifier(schema_name))).fetchone()[0]
    return count


def test_real_postgres_rtc_timeline_portal_journey(monkeypatch):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for R1-RTC C5")
    suffix = uuid4().hex
    schema_name, role_name = "c5_test_" + suffix, "c5_role_" + suffix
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
            scope = _scope(tenant="tenant-c5")
            _t12_register_issuer(database, scope)
            _journey(database, scope, _counter(admin, schema_name))
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))
            admin.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role_name)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role_name)))


def _journey(database, scope, snapshot_rows):
    base = {"unit_id": scope.unit_id, "environment": scope.environment.value,
            "competence": "2026-12-01"}
    owner = _web(database, scope)
    anonymous = TestClient(owner.app, base_url="https://nfcore.test")
    assert _post(anonymous, base, csrf=False).status_code == 401
    assert _post(owner, base, csrf=False).status_code == 403
    assert _post(owner, base | {"unit_id": "foreign"}).status_code == 403
    assert _post(owner, base | {"tenant_id": "fake"}).status_code == 400
    assert _post(owner, base | {"regime": "LUCRO_REAL"}).status_code == 400
    assert _post(_web(database, scope, configured=False), base).status_code == 503

    before = snapshot_rows()
    answer = _post(owner, base)
    assert answer.status_code == 200, answer.text
    timeline = answer.json()
    assert snapshot_rows() == before
    assert timeline["regime"] == "SIMPLES"
    assert timeline["inputs"] == {
        "competence": "2026-12-01", "regime_source": "federal_regime_declaration",
        "taxes": ["ICMS", "PIS_COFINS"], "taxes_source": "profile_registrations",
        "icms_fund_records": 0, "simples_election": None,
    }
    assert [row["year"] for row in timeline["years"]] == list(range(2026, 2034))
    assert timeline["status"] == "insufficient_basis"
    assert "simples_ibs_cbs_election_evidence_required" in timeline["reason_codes"]
    assert timeline["years"][1]["ibs_cbs_regime"]["mode"] == "election_evidence_required"
    assert all(row["icms_fund"] is None for row in timeline["years"])
    # No invented rate: from 2029 the reference rates stay pending.
    assert timeline["years"][3]["cbs"] == {"rate": None, "status": "reference_rate_not_published"}
    assert timeline["estimated_cents"] is None and timeline["realized_cents"] is None
    assert timeline["human_review_required"] is True
    codes = [step["code"] for step in timeline["next_steps"]]
    assert "simples_ibs_cbs_election_evidence_required" in codes
    assert codes[-1] == "ipi_not_inferred"
    assert all(step["text"] and "{" not in step["text"] for step in timeline["next_steps"])

    with database.economy(scope) as store:
        saved = record_fund_triage(
            store, Cnpj("12345678000195"), date(2026, 12, 1), FACTS,
            datetime.now(UTC).date(),
        )
    assert saved["created"] is True
    after = _post(owner, base).json()
    assert after["inputs"]["icms_fund_records"] == 1
    by_year = {row["year"]: row["icms_fund"] for row in after["years"]}
    assert by_year[2026] == by_year[2028] == "habilitation_window"
    assert by_year[2029] == by_year[2032] == "compensation_period"
    assert by_year[2033] is None
    assert "icms_fund_triage_open" in [step["code"] for step in after["next_steps"]]


class _Reviewed:
    def __init__(self, regime):
        self.regime = regime


def test_regime_falls_back_to_crt_and_says_so():
    from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime

    class _Profile:
        cnpj = Cnpj("12345678000195")
        tax_regime = TaxRegimeCode.NORMAL

    def missing(issuer, competence):
        raise FiscalValidationError("no federal regime declarations were supplied")

    assert _regime(missing, _Profile, date(2026, 12, 1)) == ("NORMAL", "profile_crt")
    assert _regime(
        lambda issuer, competence: _Reviewed(FederalIncomeTaxRegime.LUCRO_REAL),
        _Profile, date(2026, 12, 1),
    ) == ("LUCRO_REAL", "federal_regime_declaration")
    _Profile.tax_regime = TaxRegimeCode.MEI
    assert _regime(
        lambda issuer, competence: _Reviewed(FederalIncomeTaxRegime.SIMPLES_NACIONAL),
        _Profile, date(2026, 12, 1),
    ) == ("MEI", "profile_crt")
