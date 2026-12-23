import os
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from test_bling_b03_http import login_client

PATH = "/v1/portal/payroll?unit_id=unit"
WORKER = dict(category="worker", code="W", name="Nome sintético")
LINK = dict(
    category="contract",
    code="C",
    name="Integral",
    worker="W",
    kind="clt",
    bases=["fixed"],
    start="2026-01-01",
)
ITEM = dict(category="rubric", code="R", name="Base", nature="1000", start="2026-01-01")


class Units:
    def payroll_employer(self, scope):
        assert scope.unit_id == "unit"
        return "12345678000195", "Empresa de teste", "1234567"

    def snapshot(self, *, authority):
        return {"authorized_units": [{"unit_id": "unit", "environments": ["homologation"]}]}


@pytest.fixture
def database(monkeypatch):
    dsn = os.getenv("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("T23 requires isolated PostgreSQL")
    from support.t23_database import isolated_payroll

    with isolated_payroll(dsn) as db:
        yield db


def client_for(path, db, **kw):
    return login_client(path, portal_executor=Units(), payroll_database=db, **kw)[0]


def send(client, record, revision=0, archive=False):
    body = (
        {"category": record["category"], "code": record["code"]} if archive else {"record": record}
    )
    return client.post(
        PATH,
        json={**body, "revision": revision},
        headers={"X-CSRF-Token": client.cookies.get("nfcore_csrf")},
    )


@pytest.mark.parametrize("role", ["billing", "operator", "auditor", "accountant", "admin"])
def test_department_denied(tmp_path, role):
    c = client_for(tmp_path, None, role=role)
    assert c.get(PATH).status_code == 403
    assert send(c, WORKER).status_code == 403


def test_closed(tmp_path):
    c = client_for(tmp_path, None)
    assert c.get(PATH).status_code == 503
    assert c.get(PATH + "2").status_code == 403
    assert c.post(PATH, json={}).status_code == 403
    c.cookies.clear()
    assert c.get(PATH).status_code == 401


def test_department(database, tmp_path, monkeypatch):
    c = client_for(tmp_path, database)
    first = c.get(PATH)
    assert first.status_code == 200, first.text
    assert first.headers["cache-control"] == "no-store"
    assert len(first.json()["natures"]) == 216
    assert send(c, LINK).status_code == 409
    assert send(c, dict(WORKER, tenant_id="foreign")).status_code == 422
    assert send(c, dict(ITEM, nature="9951")).status_code == 409
    assert send(c, dict(ITEM, nature="0000")).status_code == 409
    for obj in [WORKER, LINK, dict(LINK, code="B", kind="intern"), ITEM]:
        assert send(c, obj).json() == {"revision": 1}
        assert send(c, obj).status_code == 409
        assert send(c, dict(obj, name="Atualizado"), 1).json() == {"revision": 2}
    assert len(c.get(PATH).json()["records"]) == 4
    assert send(c, WORKER, 2, True).status_code == 409
    assert send(c, dict(LINK, bases=["hourly", "hourly"]), 2).status_code == 409
    other = tmp_path / "foreign"
    other.mkdir()
    foreign = client_for(other, database, tenant="other")
    assert foreign.get(PATH).json()["records"] == []
    assert send(foreign, WORKER).status_code == 200
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda n: send(c, dict(ITEM, name=str(n)), 2).status_code, range(2))
        )
    assert sorted(results) == [200, 409]
    for obj in [ITEM, LINK, dict(LINK, code="B"), WORKER]:
        assert send(c, obj, 3 if obj == ITEM else 2, True).status_code == 200
        assert send(c, obj).status_code == 409
    assert c.get(PATH).json()["records"] == []
    assert len(foreign.get(PATH).json()["records"]) == 1
    monkeypatch.delenv("NFCORE_PAYROLL_RUNTIME_ROLE")
    assert c.get(PATH).status_code == 503


def test_rls(database, tmp_path):
    from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment

    c = client_for(tmp_path, database)
    assert send(c, WORKER).status_code == 200
    for host, tenant, unit, count in [
        ("fm-nfcore", "tenant", "unit", 1),
        ("other", "tenant", "unit", 0),
        ("fm-nfcore", "tenant", "other", 0),
        ("fm-nfcore", "other", "unit", 0),
    ]:
        scope = ExecutionScope(tenant, unit, FiscalEnvironment.HOMOLOGATION, "trace", host)
        with database.payroll(scope, "operator") as store:
            assert (
                store.conn.execute("SELECT actor FROM fm_dp_history").fetchall()
                == [("operator",)] * count
            )
    for statement in [
        "DELETE FROM fm_dp_history",
        "UPDATE fm_dp_history SET revision=5",
        "INSERT INTO fm_dp_history VALUES "
        "('other','t','u','homologation','worker','W',1,NULL,'operator','trace')",
    ]:
        with (
            pytest.raises(psycopg.errors.InsufficientPrivilege),
            database.payroll(scope, "operator") as store,
        ):
            store.conn.execute(statement)


def test_catalogue_and_history(database, tmp_path):
    c = client_for(tmp_path, database)
    rows = c.get(PATH).json()["natures"]
    assert len({(item["code"], item["start"]) for item in rows}) == 216
    assert len([r for r in rows if r["code"] == "1016"]) == 2
    for invalid in [0, "20261215", "2026-01-01T00:00:00", "2026-02-30"]:
        assert send(c, dict(ITEM, start=invalid)).status_code == 422
    old = dict(ITEM, nature="9951", start="2019-01-01", end="2019-10-31")
    assert send(c, old).status_code == 200
    assert send(c, dict(old, end="2019-11-01"), 1).status_code == 409
    assert send(c, old, 1, True).status_code == 200
    with database._raw_pool.connection() as raw:
        assert raw.execute(
            "SELECT revision,actor,payload IS NULL FROM fm_dp_history ORDER BY revision"
        ).fetchall() == [(1, "operator", False), (2, "operator", True)]
        raw.execute("UPDATE fm_dp_version SET version=2")
    assert c.get(PATH).status_code == 503
    with pytest.raises(RuntimeError):
        database.initialize_payroll(os.environ["NFCORE_PAYROLL_RUNTIME_ROLE"])
