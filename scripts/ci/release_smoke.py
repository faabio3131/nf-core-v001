#!/usr/bin/env python3
"""NFV1-P05-T03 — smoke da release (roteiro de 8 verificações, Master v4.2 R2/C1).

Executa, contra uma API/Portal já implantados (staging ou ensaio isolado), as oito
verificações do roteiro P05-T03:

1. ``/health/live`` e ``/health/ready`` da API;
2. ``/runtime/profile`` (ambiente esperado, PostgreSQL, produção fiscal desligada);
3. Portal ``/`` = 200 e ``/v1/portal/bootstrap`` sem sessão = 401;
4. login de duas contas de teste (tenants A e B) e bootstrap de cada uma, com
   isolamento entre os tenants;
5. recuperação de senha: 202 e resposta idêntica para conta existente e inexistente;
6. onboarding de uma unidade de teste pelo Portal (CSRF + Idempotency-Key), visível
   só no tenant A;
7. Worker: ciclo durável do outbox canônico no banco alvo, em partição exclusiva do
   smoke, sem chamada externa; opcionalmente o comando de saúde do Worker implantado;
8. banco: migrations 27 e 28 aplicadas, catálogo FORCE RLS conforme e acesso sem
   tenant recusado.

Regras: só HTTPS; credenciais apenas por variável de ambiente, nunca no Git; nenhuma
emissão fiscal, pagamento, provedor externo ou alteração de RLS. O resultado de cada
verificação é gravado em JSON (``--evidence``). Qualquer verificação não executada ou
reprovada faz o comando sair com código diferente de zero.

Variáveis: ``NFCORE_SMOKE_A_EMAIL``/``NFCORE_SMOKE_A_PASSWORD`` e
``NFCORE_SMOKE_B_EMAIL``/``NFCORE_SMOKE_B_PASSWORD`` (contas OWNER sintéticas de dois
tenants distintos); ``NFCORE_SMOKE_A_TOTP_SECRET``/``NFCORE_SMOKE_B_TOTP_SECRET``
(base32, só se a conta tiver MFA); ``NFCORE_SMOKE_DATABASE_URL`` (verificações 7 e 8;
o login do app, que age por ``SET ROLE`` como a API) e as variáveis de RLS do runtime
(``NFCORE_TENANT_RLS_ENABLED``, ``NFCORE_TENANT_RLS_RUNTIME_ROLE``,
``NFCORE_TENANT_RLS_SYSTEM_ROLE``).
"""

from __future__ import annotations

import argparse
import base64
import http.cookiejar
import json
import os
import shlex
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

CSRF_COOKIE = "nfcore_csrf"
CSRF_HEADER = "X-CSRF-Token"
SMOKE_OPERATION = "nfcore_release_smoke"
REQUIRED_MIGRATIONS = (27, 28)
CHECK_IDS = (
    "1_api_health",
    "2_runtime_profile",
    "3_portal_and_anonymous_bootstrap",
    "4_login_two_tenants",
    "5_password_recovery",
    "6_unit_onboarding",
    "7_worker_outbox_cycle",
    "8_database_schema_and_rls",
)


class SmokeFailure(RuntimeError):
    """One verification failed; the message is safe to persist (no secrets)."""


@dataclass(frozen=True)
class Reply:
    status: int
    body: bytes

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SmokeFailure(f"resposta não é JSON (HTTP {self.status})") from exc


class Session(Protocol):
    """One browser-like client: keeps its own cookies, sends nothing implicit."""

    def request(
        self,
        method: str,
        url: str,
        *,
        body: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Reply: ...

    def cookie(self, name: str) -> str | None: ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class UrllibSession:
    """Real HTTPS client with an isolated cookie jar (no ~/.netrc, no proxies' auth)."""

    def __init__(self, *, ca_file: str | None, timeout: float) -> None:
        context = ssl.create_default_context(cafile=ca_file)
        self._jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=context),
            urllib.request.HTTPCookieProcessor(self._jar),
            _NoRedirect(),
        )
        self._timeout = timeout

    def request(
        self,
        method: str,
        url: str,
        *,
        body: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Reply:
        if not url.startswith("https://"):
            raise SmokeFailure("smoke exige HTTPS")
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Accept", "application/json, text/html;q=0.9")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        for key, value in (headers or {}).items():
            request.add_header(key, value)
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                return Reply(int(response.status), response.read())
        except urllib.error.HTTPError as exc:
            return Reply(int(exc.code), exc.read())
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = type(exc).__name__
            raise SmokeFailure(f"falha de transporte em {method} {url}: {reason}") from exc

    def cookie(self, name: str) -> str | None:
        for item in self._jar:
            if item.name == name:
                return item.value
        return None


@dataclass(frozen=True)
class Account:
    label: str
    email: str
    password: str
    totp_secret: str | None = None


@dataclass
class SmokeContext:
    api: str
    portal: str
    expected_environment: str
    accounts: tuple[Account, Account]
    new_session: Callable[[], Session]
    database_url: str | None = None
    worker_health_command: str | None = None
    now: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    # Filled while running, consumed by later checks.
    sessions: dict[str, Session] = field(default_factory=dict)
    tenants: dict[str, str] = field(default_factory=dict)
    smoke_unit: str | None = None


def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise SmokeFailure(message)


def _totp(secret_base32: str, instant: datetime) -> str:
    # Same RFC 6238 parameters as kordena_fiscal.security.totp (SHA-1, 30 s, 6 dígitos);
    # duplicated here so the probe runs from an operator machine without the package.
    import hashlib
    import hmac
    import struct

    padded = secret_base32.strip().replace(" ", "").upper()
    padded += "=" * (-len(padded) % 8)
    key = base64.b32decode(padded)
    counter = int(instant.timestamp()) // 30
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code:06d}"


def check_api_health(ctx: SmokeContext) -> dict[str, Any]:
    probe = ctx.new_session()
    live = probe.request("GET", f"{ctx.api}/health/live")
    _expect(live.status == 200, f"/health/live HTTP {live.status}")
    ready = probe.request("GET", f"{ctx.api}/health/ready")
    _expect(ready.status == 200, f"/health/ready HTTP {ready.status}")
    return {"live": live.status, "ready": ready.status}


def check_runtime_profile(ctx: SmokeContext) -> dict[str, Any]:
    profile = ctx.new_session().request("GET", f"{ctx.api}/runtime/profile")
    _expect(profile.status == 200, f"/runtime/profile HTTP {profile.status}")
    body = profile.json()
    expected = {
        "environment": ctx.expected_environment,
        "persistence_backend": "postgres",
        "fiscal_production_activated": False,
    }
    for key, value in expected.items():
        _expect(body.get(key) == value, f"runtime profile {key}={body.get(key)!r}")
    return {key: body.get(key) for key in (*expected, "https_required", "secret_backend_profile")}


def check_portal(ctx: SmokeContext) -> dict[str, Any]:
    anonymous = ctx.new_session()
    root = anonymous.request("GET", f"{ctx.portal}/")
    _expect(root.status == 200, f"Portal / HTTP {root.status}")
    bootstrap = anonymous.request("GET", f"{ctx.api}/v1/portal/bootstrap")
    _expect(
        bootstrap.status == 401,
        f"bootstrap sem sessão HTTP {bootstrap.status} (esperado 401)",
    )
    return {"portal_root": root.status, "anonymous_bootstrap": bootstrap.status}


def _login(ctx: SmokeContext, account: Account) -> Session:
    session = ctx.new_session()
    login = session.request(
        "POST",
        f"{ctx.api}/v1/auth/login",
        body={"email": account.email, "password": account.password},
    )
    _expect(login.status == 200, f"login {account.label} HTTP {login.status}")
    body = login.json()
    if isinstance(body, dict) and "mfa" in body:
        challenge = body["mfa"]
        _expect(
            isinstance(challenge, dict) and challenge.get("purpose") == "verify",
            f"login {account.label} exige MFA sem cadastro concluído",
        )
        _expect(account.totp_secret is not None, f"login {account.label} exige TOTP")
        assert account.totp_secret is not None
        verified = session.request(
            "POST",
            f"{ctx.api}/v1/auth/mfa/verify",
            body={
                "challenge": challenge["challenge"],
                "code": _totp(account.totp_secret, ctx.now()),
            },
        )
        _expect(verified.status == 200, f"MFA {account.label} HTTP {verified.status}")
    _expect(session.cookie(CSRF_COOKIE) is not None, f"login {account.label} sem cookie CSRF")
    return session


def _units(ctx: SmokeContext, session: Session) -> list[str]:
    units = session.request("GET", f"{ctx.api}/v1/portal/surfaces/units")
    _expect(units.status == 200, f"superfície de unidades HTTP {units.status}")
    rows = units.json().get("rows")
    _expect(isinstance(rows, list), "superfície de unidades sem rows")
    return [str(row.get("unit_id")) for row in rows if isinstance(row, dict)]


def check_login_two_tenants(ctx: SmokeContext) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for account in ctx.accounts:
        session = _login(ctx, account)
        me = session.request("GET", f"{ctx.api}/v1/auth/me")
        _expect(me.status == 200, f"/v1/auth/me {account.label} HTTP {me.status}")
        tenant = me.json().get("account", {}).get("tenant_id")
        _expect(isinstance(tenant, str) and bool(tenant), f"{account.label} sem tenant")
        bootstrap = session.request("GET", f"{ctx.api}/v1/portal/bootstrap")
        _expect(
            bootstrap.status == 200,
            f"bootstrap autenticado {account.label} HTTP {bootstrap.status}",
        )
        ctx.sessions[account.label] = session
        ctx.tenants[account.label] = tenant
        result[account.label] = {"bootstrap": bootstrap.status, "units": len(_units(ctx, session))}
    _expect(
        ctx.tenants["A"] != ctx.tenants["B"],
        "as duas contas de teste pertencem ao mesmo tenant",
    )
    shared = set(_units(ctx, ctx.sessions["A"])) & set(_units(ctx, ctx.sessions["B"]))
    _expect(not shared, "unidades visíveis nos dois tenants")
    result["distinct_tenants"] = True
    return result


def check_password_recovery(ctx: SmokeContext) -> dict[str, Any]:
    probe = ctx.new_session()
    known = probe.request(
        "POST",
        f"{ctx.api}/v1/auth/password-reset/request",
        body={"email": ctx.accounts[0].email},
    )
    unknown = probe.request(
        "POST",
        f"{ctx.api}/v1/auth/password-reset/request",
        body={"email": f"nfcore-smoke-absent-{uuid.uuid4().hex[:12]}@invalid.example"},
    )
    _expect(known.status == 202, f"recuperação conta existente HTTP {known.status}")
    _expect(unknown.status == 202, f"recuperação conta inexistente HTTP {unknown.status}")
    _expect(known.body == unknown.body, "a resposta revela se a conta existe")
    # A recovery request must not open or replace the requester's session.
    _expect(
        probe.request("GET", f"{ctx.api}/v1/portal/bootstrap").status == 401,
        "a recuperação abriu sessão",
    )
    return {"known": known.status, "unknown": unknown.status, "indistinguishable": True}


def check_unit_onboarding(ctx: SmokeContext) -> dict[str, Any]:
    session_a = ctx.sessions.get("A")
    session_b = ctx.sessions.get("B")
    _expect(session_a is not None and session_b is not None, "login (verificação 4) não executado")
    assert session_a is not None and session_b is not None
    unit_id = f"smoke-{ctx.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    payload = {"unit_id": unit_id, "display_name": "Unidade sintética do smoke P05-T03"}
    route = f"{ctx.api}/v1/portal/operations/onboardUnit"
    key = f"p05-t03-{unit_id}"
    no_csrf = session_a.request("POST", route, body=payload, headers={"Idempotency-Key": key})
    _expect(no_csrf.status == 403, f"onboarding sem CSRF HTTP {no_csrf.status} (esperado 403)")
    _expect(unit_id not in _units(ctx, session_a), "onboarding sem CSRF criou a unidade")
    csrf = session_a.cookie(CSRF_COOKIE) or ""
    headers = {CSRF_HEADER: csrf, "Idempotency-Key": key}
    created = session_a.request("POST", route, body=payload, headers=headers)
    _expect(created.status == 200, f"onboarding HTTP {created.status}")
    replay = session_a.request("POST", route, body=payload, headers=headers)
    _expect(replay.status == 200, f"reenvio do onboarding HTTP {replay.status}")
    units_a = _units(ctx, session_a)
    _expect(units_a.count(unit_id) == 1, "unidade ausente ou duplicada no tenant A")
    _expect(unit_id not in _units(ctx, session_b), "unidade do tenant A visível no tenant B")
    ctx.smoke_unit = unit_id
    return {"unit_id": unit_id, "without_csrf": no_csrf.status, "created": created.status,
            "replay": replay.status, "visible_in_b": False}


def _database(ctx: SmokeContext) -> Any:
    _expect(ctx.database_url is not None, "NFCORE_SMOKE_DATABASE_URL não informado")
    from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase

    return PostgresFiscalDatabase(ctx.database_url)


def check_worker_cycle(ctx: SmokeContext) -> dict[str, Any]:
    _expect(ctx.smoke_unit is not None, "onboarding (verificação 6) não executado")
    assert ctx.smoke_unit is not None
    from datetime import timedelta

    from kordena_fiscal.contingency import (
        FiscalDispatchResult,
        FiscalDispatchStatus,
        FiscalOutboxService,
        FiscalOutboxStatus,
    )
    from kordena_fiscal.contingency.outbox import OutboxClaimSelection
    from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
    from kordena_fiscal.runtime.worker_composition import build_production_worker_runtime
    from kordena_fiscal.tenant_access import system_access, tenant_access

    result: dict[str, Any] = {}
    if ctx.worker_health_command:
        probe = subprocess.run(  # noqa: S603 - operator-supplied, executed without a shell
            shlex.split(ctx.worker_health_command),
            capture_output=True,
            timeout=60,
            check=False,
        )
        _expect(probe.returncode == 0, f"saúde do Worker implantado: código {probe.returncode}")
        result["worker_health_command"] = "exit 0"

    class _SmokeHandler:
        calls = 0

        def dispatch(self, entry: object) -> FiscalDispatchResult:
            del entry
            _SmokeHandler.calls += 1
            return FiscalDispatchResult(
                status=FiscalDispatchStatus.SUCCEEDED, reference="nfcore-release-smoke"
            )

    scope = ExecutionScope(
        host_namespace="nfcore",
        tenant_id=ctx.tenants["A"],
        unit_id=ctx.smoke_unit,
        environment=FiscalEnvironment.HOMOLOGATION,
        correlation_id=f"p05-t03-{ctx.smoke_unit}",
    )
    database = _database(ctx)
    try:
        with tenant_access(ctx.tenants["A"]), database.unit_of_work() as uow:
            entry = FiscalOutboxService(uow.outbox).enqueue(
                scope=scope,
                operation=SMOKE_OPERATION,
                deduplication_key=f"p05-t03-{ctx.smoke_unit}",
                payload=b'{"nfcore_release_smoke":true}',
                created_at=ctx.now(),
            ).entry
            uow.commit()
        with system_access("worker"):
            worker = build_production_worker_runtime(
                uow_factory=database,
                handlers={SMOKE_OPERATION: _SmokeHandler()},
                environment=ctx.expected_environment,
                lease_duration=timedelta(seconds=30),
                claim_selection=OutboxClaimSelection(
                    scope=scope, operations=frozenset({SMOKE_OPERATION})
                ),
            )
            cycle = worker.runtime.run_cycle()
            again = worker.runtime.run_cycle()
            with database.unit_of_work() as uow:
                durable = uow.outbox.get(entry.entry_id)
        _expect(durable is not None, "item do smoke sumiu do outbox")
        assert durable is not None
        if durable.status is FiscalOutboxStatus.SUCCEEDED:
            _expect(cycle.claimed == cycle.succeeded == 1, "ciclo do Worker não concluiu o item")
            _expect(_SmokeHandler.calls == 1, "item despachado mais de uma vez")
            result["processed_by"] = "canonical_worker_runtime"
        else:
            # An unscoped deployed worker may claim the item first: it must then
            # fail closed on the unknown operation instead of calling anything.
            _expect(
                durable.status is FiscalOutboxStatus.DEAD_LETTER
                and "unsupported background operation" in (durable.last_error or "")
                and _SmokeHandler.calls == 0,
                f"estado inesperado do item do smoke: {durable.status}",
            )
            result["processed_by"] = "deployed_worker_fail_closed"
        _expect(again.claimed == 0, "o item do smoke foi reivindicado de novo")
        result.update(entry_id=entry.entry_id, status=durable.status.value,
                      attempts=durable.attempt_count)
        return result
    finally:
        database.close()


def check_database(ctx: SmokeContext) -> dict[str, Any]:
    from kordena_fiscal.persistence.tenant_rls_schema import TENANT_SETTING
    from kordena_fiscal.tenant_access import TenantAccessError, system_access

    database = _database(ctx)
    try:
        applied = database.applied_migrations()
        missing = [version for version in REQUIRED_MIGRATIONS if version not in applied]
        _expect(not missing, f"migrations ausentes: {missing}")
        _expect(database.tenant_rls_enforced, "runtime do smoke sem NFCORE_TENANT_RLS_ENABLED")
        with system_access("readiness"):
            database.require_current_schema()
        # The canonical pool refuses a checkout that acts for nobody.
        try:
            with database.connection() as connection:
                connection.execute("SELECT 1").fetchone()
        except TenantAccessError:
            unbound_pool = "refused"
        else:
            raise SmokeFailure("conexão sem tenant aceita pelo pool")
        tenant_role = os.environ["NFCORE_TENANT_RLS_RUNTIME_ROLE"]
        import psycopg
        from psycopg import sql

        assert ctx.database_url is not None
        with psycopg.connect(ctx.database_url) as raw:
            total = raw.execute("SELECT count(*) FROM fm_control_plane_units").fetchone()
            raw.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(tenant_role)))
            raw.execute("SELECT set_config(%s, '', true)", (TENANT_SETTING,))
            visible = raw.execute("SELECT count(*) FROM fm_control_plane_units").fetchone()
            raw.rollback()
        _expect(total is not None and visible is not None, "contagem de unidades indisponível")
        assert total is not None and visible is not None
        _expect(int(visible[0]) == 0, "papel do tenant sem app.tenant_id enxerga linhas")
        _expect(int(total[0]) > 0, "nenhuma unidade para provar o RLS")
        return {
            "applied_max": max(applied),
            "required": list(REQUIRED_MIGRATIONS),
            "force_rls_catalog": "ok",
            "unbound_pool": unbound_pool,
            "tenant_role_without_tenant_rows": int(visible[0]),
        }
    finally:
        database.close()


CHECKS: tuple[tuple[str, Callable[[SmokeContext], dict[str, Any]]], ...] = (
    (CHECK_IDS[0], check_api_health),
    (CHECK_IDS[1], check_runtime_profile),
    (CHECK_IDS[2], check_portal),
    (CHECK_IDS[3], check_login_two_tenants),
    (CHECK_IDS[4], check_password_recovery),
    (CHECK_IDS[5], check_unit_onboarding),
    (CHECK_IDS[6], check_worker_cycle),
    (CHECK_IDS[7], check_database),
)


def run_smoke(ctx: SmokeContext) -> dict[str, Any]:
    started = time.monotonic()
    results: list[dict[str, Any]] = []
    for check_id, check in CHECKS:
        begin = time.monotonic()
        try:
            detail = check(ctx)
        except SmokeFailure as exc:
            results.append({"id": check_id, "status": "FAIL", "reason": str(exc)})
        except Exception as exc:  # noqa: BLE001 - recorded as a failed check, never hidden
            results.append({"id": check_id, "status": "FAIL",
                            "reason": f"{type(exc).__name__}: {exc}"[:500]})
        else:
            results.append({"id": check_id, "status": "PASS", "detail": detail,
                            "seconds": round(time.monotonic() - begin, 3)})
    passed = all(item["status"] == "PASS" for item in results)
    return {
        "task": "NFV1-P05-T03",
        "api": ctx.api,
        "portal": ctx.portal,
        "environment": ctx.expected_environment,
        "executed_at": ctx.now().isoformat(),
        "seconds": round(time.monotonic() - started, 3),
        "result": "PASS" if passed else "FAIL",
        "checks": results,
    }


def _account(label: str) -> Account:
    email = os.environ.get(f"NFCORE_SMOKE_{label}_EMAIL", "").strip()
    password = os.environ.get(f"NFCORE_SMOKE_{label}_PASSWORD", "")
    if not email or not password:
        raise SystemExit(f"release smoke: defina NFCORE_SMOKE_{label}_EMAIL e _PASSWORD")
    totp = os.environ.get(f"NFCORE_SMOKE_{label}_TOTP_SECRET", "").strip() or None
    return Account(label, email, password, totp)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", required=True)
    parser.add_argument("--portal", required=True)
    parser.add_argument("--environment", default="staging")
    parser.add_argument("--ca-file", default=None, help="CA extra (ensaio com TLS próprio)")
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--worker-health-command", default=None)
    parser.add_argument("--evidence", type=Path, default=None)
    args = parser.parse_args(argv)
    for url in (args.api, args.portal):
        if not url.startswith("https://"):
            print("release smoke: FAIL HTTPS URL required")
            return 1
    if args.environment == "production":
        print("release smoke: FAIL o smoke P05-T03 não roda contra produção")
        return 1
    ctx = SmokeContext(
        api=args.api.rstrip("/"),
        portal=args.portal.rstrip("/"),
        expected_environment=args.environment,
        accounts=(_account("A"), _account("B")),
        new_session=lambda: UrllibSession(ca_file=args.ca_file, timeout=args.timeout),
        database_url=os.environ.get("NFCORE_SMOKE_DATABASE_URL") or None,
        worker_health_command=args.worker_health_command,
    )
    report = run_smoke(ctx)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.evidence is not None:
        args.evidence.write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"release smoke: {report['result']}")
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
