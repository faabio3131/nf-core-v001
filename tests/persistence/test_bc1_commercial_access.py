"""Bloco Comercial 1: the active plan governs new fiscal work.

Unit tests run the guard over a minimal in-memory schema (no row locks); the
PostgreSQL test proves the wiring inside the real unit of work.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime

import pytest

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.persistence.commercial_access import (
    CommercialAccessDenied,
    CommercialAccessGuard,
    monthly_window_start,
)

NOW = datetime(2027, 3, 15, 12, 0, tzinfo=UTC)


def _scope(environment: FiscalEnvironment = FiscalEnvironment.PRODUCTION) -> ExecutionScope:
    return ExecutionScope(host_namespace="fm-nfcore", tenant_id="tenant-pro", unit_id="matriz",
                          environment=environment, correlation_id="bc1-guard")


def _db(*, status: str = "active", quotas: list[dict[str, object]] | None = None,
        start: str = "2027-01-10T00:00:00+00:00", end: str = "2028-01-10T00:00:00+00:00",
        usage: dict[str, int] | None = None,
        grace_days: int | None = None) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute(
        "CREATE TABLE fm_commercial_subscriptions (subscription_id TEXT, tenant_id TEXT, "
        "plan_id TEXT, quotas_json TEXT, status TEXT, period_start TEXT, period_end TEXT, "
        "usage_json TEXT, last_event_at TEXT, purchase_id TEXT)"
    )
    connection.execute("CREATE TABLE fm_control_plane_fiscal_profiles (tenant_id TEXT, cnpj TEXT)")
    connection.execute(
        "CREATE TABLE fm_commercial_contracts (purchase_id TEXT, contract_json TEXT)"
    )
    connection.execute(
        "INSERT INTO fm_commercial_subscriptions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("sub-1", "tenant-pro", "pro", json.dumps(quotas if quotas is not None else [
            {"metric_id": "fiscal.documents", "limit": 2},
            {"metric_id": "fiscal.cnpjs", "limit": 1},
        ]), status, start, end, json.dumps(usage or {}), "2027-01-10T00:00:00+00:00",
         "purchase-1"),
    )
    if grace_days is not None:
        connection.execute(
            "INSERT INTO fm_commercial_contracts VALUES (?, ?)",
            ("purchase-1", json.dumps({"grace_days": grace_days})),
        )
    return connection


def _guard(connection: sqlite3.Connection) -> CommercialAccessGuard:
    return CommercialAccessGuard(connection, clock=lambda: NOW, row_locks=False)


def test_production_documents_stop_at_the_monthly_limit() -> None:
    connection = _db()
    guard = _guard(connection)
    guard.assert_new_document(_scope())
    guard.assert_new_document(_scope())
    with pytest.raises(CommercialAccessDenied) as denied:
        guard.assert_new_document(_scope())
    assert denied.value.code == "COMMERCIAL_DOCUMENT_LIMIT_REACHED"
    usage = json.loads(connection.execute(
        "SELECT usage_json FROM fm_commercial_subscriptions").fetchone()[0])
    assert usage == {"fiscal.documents@2027-03-10": 2}
    # Homologation never consumes the allowance.
    for _ in range(5):
        guard.assert_new_document(_scope(FiscalEnvironment.HOMOLOGATION))
    standing = guard.standing("tenant-pro")
    assert standing.managed and standing.allowed and standing.documents_used == 2
    assert standing.documents_limit == 2 and standing.window_start == "2027-03-10T00:00:00+00:00"


def test_annual_contract_renews_the_document_allowance_monthly() -> None:
    connection = _db(usage={"fiscal.documents@2027-02-10": 2})
    guard = _guard(connection)
    guard.assert_new_document(_scope())  # February is full, March starts fresh
    assert monthly_window_start(
        datetime(2027, 1, 31, tzinfo=UTC), datetime(2027, 3, 1, tzinfo=UTC),
    ) == datetime(2027, 2, 28, tzinfo=UTC)


@pytest.mark.parametrize("status", ["canceled", "suspended"])
def test_revoked_plan_blocks_every_new_document_and_cnpj(status: str) -> None:
    guard = _guard(_db(status=status))
    for environment in FiscalEnvironment:
        with pytest.raises(CommercialAccessDenied) as denied:
            guard.assert_new_document(_scope(environment))
        assert denied.value.code == "COMMERCIAL_ACCESS_REVOKED"
    with pytest.raises(CommercialAccessDenied):
        guard.assert_cnpj("tenant-pro", "11222333000181")
    standing = guard.standing("tenant-pro")
    assert standing.managed and not standing.allowed
    assert standing.code == "COMMERCIAL_ACCESS_REVOKED"


def test_expired_period_blocks_but_grace_keeps_working() -> None:
    expired = _guard(_db(end="2027-03-01T00:00:00+00:00"))
    with pytest.raises(CommercialAccessDenied) as denied:
        expired.assert_new_document(_scope(FiscalEnvironment.HOMOLOGATION))
    assert denied.value.code == "COMMERCIAL_PERIOD_EXPIRED"
    # NOW is 14 days after period_end: a 20-day grace still works.
    grace = _guard(_db(status="grace", end="2027-03-01T00:00:00+00:00", grace_days=20))
    grace.assert_new_document(_scope(FiscalEnvironment.HOMOLOGATION))
    assert grace.standing("tenant-pro").allowed


@pytest.mark.parametrize("grace_days", [None, 0, 7, 14])
def test_grace_never_outlives_the_contracted_grace_days(grace_days: int | None) -> None:
    """Codex P2 on #759: same bound as CommercialSubscription._usage_period_at."""
    guard = _guard(_db(status="grace", end="2027-03-01T00:00:00+00:00", grace_days=grace_days))
    for attempt in (
        lambda: guard.assert_new_document(_scope(FiscalEnvironment.HOMOLOGATION)),
        lambda: guard.assert_cnpj("tenant-pro", "11222333000181"),
    ):
        with pytest.raises(CommercialAccessDenied) as denied:
            attempt()
        assert denied.value.code == "COMMERCIAL_PERIOD_EXPIRED"
    standing = guard.standing("tenant-pro")
    assert not standing.allowed and standing.code == "COMMERCIAL_PERIOD_EXPIRED"


def test_cnpj_limit_counts_only_new_cnpjs() -> None:
    connection = _db()
    guard = _guard(connection)
    guard.assert_cnpj("tenant-pro", "11222333000181")
    connection.execute("INSERT INTO fm_control_plane_fiscal_profiles VALUES (?, ?)",
                       ("tenant-pro", "11222333000181"))
    guard.assert_cnpj("tenant-pro", "11222333000181")  # a new version of the same CNPJ
    with pytest.raises(CommercialAccessDenied) as denied:
        guard.assert_cnpj("tenant-pro", "11444777000161")
    assert denied.value.code == "COMMERCIAL_CNPJ_LIMIT_REACHED"
    assert guard.standing("tenant-pro").cnpjs_used == 1


def test_tenant_without_commercial_subscription_is_not_governed() -> None:
    guard = _guard(_db())
    other = ExecutionScope(host_namespace="fm-nfcore", tenant_id="tenant-interno",
                           unit_id="matriz", environment=FiscalEnvironment.PRODUCTION,
                           correlation_id="bc1-guard")
    for _ in range(10):
        guard.assert_new_document(other)
    guard.assert_cnpj("tenant-interno", "11444777000161")
    assert guard.standing("tenant-interno").managed is False


def test_plan_without_quotas_has_no_limits() -> None:
    guard = _guard(_db(quotas=[]))
    for _ in range(10):
        guard.assert_new_document(_scope())
    guard.assert_cnpj("tenant-pro", "11444777000161")


def test_limit_messages_tell_the_customer_to_upgrade_and_never_promise_overage() -> None:
    from kordena_fiscal.persistence.commercial_access import customer_message

    for code in ("COMMERCIAL_DOCUMENT_LIMIT_REACHED", "COMMERCIAL_CNPJ_LIMIT_REACHED"):
        text = customer_message(code)
        assert "upgrade" in text and "plano maior" in text
        assert "excedente" not in text.lower()
