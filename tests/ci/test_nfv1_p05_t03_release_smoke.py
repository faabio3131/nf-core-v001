"""NFV1-P05-T03 — contrato do smoke de release (8 verificações do roteiro R2/C1).

Duas camadas:

* HTTP (verificações 1–6) contra uma API falsa em memória, sem rede: o cenário
  nominal passa e cada defeito de segurança/isolamento reprova a verificação certa;
* banco e Worker (verificações 7–8) contra PostgreSQL real com tenant RLS aplicado,
  somente na passada ``NFCORE_TEST_TENANT_RLS`` da CI (papéis restritos provisionados).
"""

from __future__ import annotations

import json
import os
import runpy
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit
from uuid import uuid4

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "release_smoke.py"
smoke = runpy.run_path(str(SCRIPT))

API = "https://api.smoke.invalid"
PORTAL = "https://portal.smoke.invalid"
FIXED_NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


@dataclass
class FakeApi:
    """Minimal stand-in for the NFCore API/Portal, with injectable defects."""

    defects: frozenset[str] = frozenset()
    accounts: dict[str, tuple[str, str]] = field(default_factory=lambda: {
        "a@smoke.invalid": ("secret-a", "tenant-a"),
        "b@smoke.invalid": ("secret-b", "tenant-b"),
    })
    units: dict[str, list[str]] = field(default_factory=lambda: {"tenant-a": [], "tenant-b": []})

    def tenant_for(self, email: str) -> str:
        tenant = self.accounts[email][1]
        return "tenant-a" if "same_tenant" in self.defects else tenant


@dataclass
class FakeSession:
    api: FakeApi
    cookies: dict[str, str] = field(default_factory=dict)

    def cookie(self, name: str) -> str | None:
        return self.cookies.get(name)

    def _reply(self, status: int, body: Any = None) -> Any:
        raw = b"" if body is None else json.dumps(body).encode()
        return smoke["Reply"](status, raw)

    def request(
        self,
        method: str,
        url: str,
        *,
        body: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        api = self.api
        headers = dict(headers or {})
        path = urlsplit(url).path
        tenant = self.cookies.get("tenant")
        if url.startswith(PORTAL):
            return self._reply(503 if "portal_down" in api.defects else 200)
        if path in {"/health/live", "/health/ready"}:
            return self._reply(503 if "not_ready" in api.defects else 200, {"status": "ok"})
        if path == "/runtime/profile":
            environment = "production" if "bad_profile" in api.defects else "staging"
            return self._reply(200, {
                "environment": environment, "persistence_backend": "postgres",
                "fiscal_production_activated": False, "https_required": True,
                "secret_backend_profile": "external",
            })
        if path == "/v1/auth/login":
            assert body is not None
            record = api.accounts.get(str(body["email"]))
            if record is None or record[0] != body["password"]:
                return self._reply(401, {"detail": {"code": "INVALID_CREDENTIALS"}})
            self.cookies = {"tenant": api.tenant_for(str(body["email"])),
                            smoke["CSRF_COOKIE"]: uuid4().hex}
            return self._reply(200, {"account": {}})
        if path == "/v1/auth/password-reset/request":
            assert body is not None
            known = str(body["email"]) in api.accounts
            if "recovery_enumerates" in api.defects and not known:
                return self._reply(202, {"status": "unknown"})
            return self._reply(202, {"status": "accepted"})
        if path == "/v1/portal/bootstrap":
            if tenant is None:
                return self._reply(200 if "bootstrap_open" in api.defects else 401)
            return self._reply(200, {"tenant": tenant})
        if tenant is None:
            return self._reply(401)
        if path == "/v1/auth/me":
            return self._reply(200, {"account": {"tenant_id": tenant}})
        if path == "/v1/portal/surfaces/units":
            rows = list(api.units[tenant])
            if "units_leak" in api.defects and tenant == "tenant-b":
                rows = rows + list(api.units["tenant-a"])
            return self._reply(200, {"rows": [{"unit_id": unit} for unit in rows]})
        if path == "/v1/portal/operations/onboardUnit":
            assert body is not None
            csrf_ok = headers.get(smoke["CSRF_HEADER"]) == self.cookies[smoke["CSRF_COOKIE"]]
            if not csrf_ok and "csrf_bypass" not in api.defects:
                return self._reply(403, {"detail": {"code": "CSRF_REJECTED"}})
            unit = str(body["unit_id"])
            if unit not in api.units[tenant]:
                api.units[tenant].append(unit)
            return self._reply(200, {"status": "onboarded", "unit_id": unit})
        return self._reply(404)


def _context(api: FakeApi, **overrides: Any) -> Any:
    accounts = (
        smoke["Account"]("A", "a@smoke.invalid", "secret-a"),
        smoke["Account"]("B", "b@smoke.invalid", "secret-b"),
    )
    values: dict[str, Any] = {
        "api": API, "portal": PORTAL, "expected_environment": "staging",
        "accounts": accounts, "new_session": lambda: FakeSession(api),
        "now": lambda: FIXED_NOW,
    }
    values.update(overrides)
    return smoke["SmokeContext"](**values)


def _statuses(report: Mapping[str, Any]) -> dict[str, str]:
    return {item["id"]: item["status"] for item in report["checks"]}


def test_http_checks_pass_against_a_healthy_release() -> None:
    report = smoke["run_smoke"](_context(FakeApi()))
    statuses = _statuses(report)
    assert list(statuses) == list(smoke["CHECK_IDS"])
    assert all(statuses[check] == "PASS" for check in smoke["CHECK_IDS"][:6])
    # Without a database URL the Worker and DB checks are not silently skipped.
    assert statuses["7_worker_outbox_cycle"] == "FAIL"
    assert statuses["8_database_schema_and_rls"] == "FAIL"
    assert report["result"] == "FAIL"


@pytest.mark.parametrize(
    ("defect", "failed"),
    [
        ("not_ready", "1_api_health"),
        ("bad_profile", "2_runtime_profile"),
        ("portal_down", "3_portal_and_anonymous_bootstrap"),
        ("bootstrap_open", "3_portal_and_anonymous_bootstrap"),
        ("same_tenant", "4_login_two_tenants"),
        ("recovery_enumerates", "5_password_recovery"),
        ("csrf_bypass", "6_unit_onboarding"),
        ("units_leak", "6_unit_onboarding"),
    ],
)
def test_each_defect_fails_its_own_check(defect: str, failed: str) -> None:
    report = smoke["run_smoke"](_context(FakeApi(defects=frozenset({defect}))))
    assert _statuses(report)[failed] == "FAIL"
    assert report["result"] == "FAIL"


def test_wrong_password_fails_login_without_leaking_it() -> None:
    accounts = (
        smoke["Account"]("A", "a@smoke.invalid", "not-the-password"),
        smoke["Account"]("B", "b@smoke.invalid", "secret-b"),
    )
    report = smoke["run_smoke"](_context(FakeApi(), accounts=accounts))
    assert _statuses(report)["4_login_two_tenants"] == "FAIL"
    assert "not-the-password" not in json.dumps(report)


def test_totp_matches_rfc6238_reference_vector() -> None:
    # RFC 6238 appendix B, SHA-1, T=59 s -> 94287082 (last six digits 287082).
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert smoke["_totp"](secret, datetime.fromtimestamp(59, tz=UTC)) == "287082"


@pytest.mark.parametrize(
    "args",
    [
        ["--api", "http://api.invalid", "--portal", PORTAL],
        ["--api", API, "--portal", "http://portal.invalid"],
        ["--api", API, "--portal", PORTAL, "--environment", "production"],
    ],
)
def test_cli_refuses_plain_http_and_production(
    args: list[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    for label in ("A", "B"):
        monkeypatch.setenv(f"NFCORE_SMOKE_{label}_EMAIL", f"{label}@smoke.invalid")
        monkeypatch.setenv(f"NFCORE_SMOKE_{label}_PASSWORD", "x")
    assert smoke["main"](args) == 1


# --- PostgreSQL with tenant RLS enforced (CI tenant-RLS pass) -----------------

_DSN = os.environ.get("NFCORE_TEST_POSTGRES_DSN")


def _rls_ready() -> bool:
    from kordena_fiscal.persistence.postgres import tenant_rls_enforced

    return bool(_DSN) and tenant_rls_enforced()


requires_rls_postgres = pytest.mark.skipif(
    not _rls_ready(),
    reason="exige NFCORE_TEST_POSTGRES_DSN e a passada NFCORE_TEST_TENANT_RLS (papéis restritos)",
)


@pytest.fixture
def rls_database_url() -> Iterator[str]:
    import psycopg
    from psycopg import sql

    assert _DSN is not None
    name = f"nfcore_p05_t03_{uuid4().hex[:10]}"
    with psycopg.connect(_DSN, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    parts = urlsplit(_DSN)
    url = urlunsplit(parts._replace(path="/" + quote(name)))
    try:
        yield url
    finally:
        with psycopg.connect(_DSN, autocommit=True) as admin:
            admin.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
            )


@requires_rls_postgres
def test_worker_and_database_checks_on_rls_postgres(rls_database_url: str) -> None:
    from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
    from kordena_fiscal.domain import FiscalEnvironment
    from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
    from kordena_fiscal.tenant_access import request_access, system_access, tenant_access

    database = PostgresFiscalDatabase(rls_database_url)
    try:
        with system_access("bootstrap"):
            database.initialize()
        for tenant, unit in (("tenant-smoke-a", "smoke-unit-a"), ("tenant-smoke-b", "unit-b")):
            with tenant_access(tenant), database.unit_of_work() as uow:
                uow.control_plane.add_organization(
                    FiscalOrganization(tenant_id=tenant, legal_name=f"{tenant} Ltda")
                )
                uow.control_plane.add_unit(FiscalUnitRegistration(
                    tenant_id=tenant, unit_id=unit, display_name=unit,
                    enabled_environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
                ))
                uow.commit()
        applied = database.applied_migrations()
    finally:
        database.close()
    if 28 not in applied:
        pytest.skip(f"initialize() desta base não instala a v28: {applied}")

    ctx = _context(FakeApi(), database_url=rls_database_url)
    ctx.tenants = {"A": "tenant-smoke-a", "B": "tenant-smoke-b"}
    ctx.smoke_unit = "smoke-unit-a"
    # A fresh holder without override: exactly what the standalone script sees.
    with request_access():
        worker = smoke["check_worker_cycle"](ctx)
        db = smoke["check_database"](ctx)
    assert worker["processed_by"] == "canonical_worker_runtime"
    assert worker["status"] == "succeeded" and worker["attempts"] == 1
    assert db["applied_max"] >= 28
    assert db["unbound_pool"] == "refused"
    assert db["tenant_role_without_tenant_rows"] == 0
