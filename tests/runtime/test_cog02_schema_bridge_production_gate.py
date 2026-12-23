"""COG-02 legacy bridge versus NFCore DPS v22 code-only release gate."""
from __future__ import annotations

import importlib.util
from contextlib import contextmanager
from pathlib import Path

import pytest

from kordena_fiscal.persistence.ports import PersistenceStateError

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "nfcore_legacy_bridge_guard", ROOT / "scripts" / "ci" / "migration_guard.py"
)
assert SPEC is not None and SPEC.loader is not None
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


class Cursor:
    def __init__(self, rows: tuple[tuple[object, ...], ...]) -> None:
        self.rows = rows

    def fetchone(self) -> tuple[object, ...] | None:
        return self.rows[0] if self.rows else None

    def fetchall(self) -> tuple[tuple[object, ...], ...]:
        return self.rows


class Database:
    def __init__(
        self, versions: tuple[int, ...], cakto: tuple[int, ...] | None,
    ) -> None:
        self.versions = versions
        self.cakto = cakto
        self.queries: list[str] = []
        self.schema_checks: list[bool] = []
        self.closed = False

    def applied_migrations(self) -> tuple[int, ...]:
        return self.versions

    def require_current_schema(self, *, require_bling: bool = False) -> tuple[int, ...]:
        self.schema_checks.append(require_bling)
        return self.versions

    @contextmanager
    def connection(self):
        yield self

    def execute(self, sql: str) -> Cursor:
        self.queries.append(sql)
        if sql.startswith("SELECT to_regclass"):
            name = None if self.cakto is None else "fm_cakto_schema_migrations"
            return Cursor(((name,),))
        if sql.startswith("SELECT version FROM fm_cakto_schema_migrations"):
            return Cursor(tuple((version,) for version in self.cakto or ()))
        raise AssertionError("production gate must not issue DDL or DML")

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def setup(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(guard, "validate_policy", lambda: (*range(1, 24), 28))
    monkeypatch.setenv("NFCORE_ENVIRONMENT", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://synthetic.invalid/release")
    monkeypatch.delenv("RAILWAY_SERVICE_ID", raising=False)
    monkeypatch.delenv("NFCORE_BLING_INSTALLATIONS_ENABLED", raising=False)

    def set_database(versions: tuple[int, ...], cakto: tuple[int, ...] | None):
        database = Database(versions, cakto)
        monkeypatch.setattr(guard, "PostgresFiscalDatabase", lambda _: database)
        return database

    return set_database


@pytest.mark.parametrize(
    ("fiscal", "allowed"),
    [
        (tuple(range(1, 19)), False),
        (tuple(range(1, 20)), False),
        ((*tuple(range(1, 20)), 22), False),
        (tuple(range(1, 23)), False),
        # v23 without the additive v28 rename of its table is pending, not current.
        ((*tuple(range(1, 20)), 22, 23), False),
        (tuple(range(1, 24)), False),
        ((*tuple(range(1, 20)), 22, 23, 28), True),
        ((*range(1, 24), 28), True),
    ],
)
def test_release_gate_requires_dps_22_and_a1_23_without_write(
    setup, capsys: pytest.CaptureFixture[str],
    fiscal: tuple[int, ...], allowed: bool,
) -> None:
    database = setup(fiscal, (1, 2, 3))
    if allowed:
        guard.assert_current_production()
        assert database.schema_checks == [21 in fiscal]
    else:
        with pytest.raises(RuntimeError, match="DPS v22 required"):
            guard.assert_current_production()
        assert database.schema_checks == []
    output = capsys.readouterr().out
    assert ("PASS READ_ONLY" in output) is allowed
    assert database.closed
    assert all(sql.startswith("SELECT") for sql in database.queries)


@pytest.mark.parametrize(
    ("fiscal", "cakto"),
    [
        (tuple(range(1, 18)), (1, 2, 3)),
        (tuple(range(1, 21)), (1, 2, 3)),
        ((*tuple(range(1, 20)), 22, 23, 28), None),
        ((*tuple(range(1, 20)), 22, 23, 28), (1,)),
        ((*tuple(range(1, 20)), 22, 23, 28), (1, 2, 3, 4)),
    ],
)
def test_release_deploy_gate_rejects_schema_drift(
    setup, fiscal: tuple[int, ...], cakto: tuple[int, ...] | None,
) -> None:
    database = setup(fiscal, cakto)
    with pytest.raises((RuntimeError, PersistenceStateError)):
        guard.assert_current_production()
    assert database.closed
    assert all(sql.startswith("SELECT") for sql in database.queries)


@pytest.mark.parametrize("environment", ["", "staging", "development"])
def test_release_gate_requires_production_before_db_access(
    setup, monkeypatch: pytest.MonkeyPatch, environment: str,
) -> None:
    monkeypatch.setenv("NFCORE_ENVIRONMENT", environment)
    monkeypatch.setattr(guard, "PostgresFiscalDatabase", lambda _: pytest.fail("DB opened"))
    with pytest.raises(RuntimeError, match="production environment"):
        guard.assert_current_production()


def test_release_gate_rejects_service_startup(
    setup, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RAILWAY_SERVICE_ID", "legacy")
    monkeypatch.setattr(guard, "PostgresFiscalDatabase", lambda _: pytest.fail("DB opened"))
    with pytest.raises(RuntimeError, match="service startup"):
        guard.assert_current_production()
