"""Versioned opt-in migration and insert-only department history."""

import hashlib
import json
from importlib.resources import files
from typing import Any

from psycopg import Connection, sql
from psycopg.types.json import Jsonb

from kordena_fiscal.application.payroll import (
    Command,
    Conflict,
    Contract,
    Kind,
    Rubric,
    check_links,
)
from kordena_fiscal.domain.primitives import ExecutionScope

PIN = "1098e18a6ff5fd3173654c1aef6c63f6eefd4a3419b1bfadd0aa31842fbde2e2"
PREDICATE = """host=current_setting('nfcore.dp_host',true)
AND tenant=current_setting('nfcore.dp_tenant',true)
AND unit=current_setting('nfcore.dp_unit',true)
AND environment=current_setting('nfcore.dp_environment',true)"""


def restricted(conn: Connection[Any], role: str) -> None:
    if not conn.execute(
        """SELECT 1 FROM pg_roles WHERE rolname=%s AND NOT (rolsuper OR rolbypassrls
            OR rolcanlogin OR rolcreaterole OR rolcreatedb OR rolreplication)
            AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member=pg_roles.oid)""",
        (role,),
    ).fetchone():
        raise RuntimeError("Restricted payroll role required")


def migrate(conn: Connection[Any], role: str) -> None:
    """Run explicitly with migration authority, never from a web request."""
    restricted(conn, role)
    raw = files("kordena_fiscal.runtime").joinpath("official/esocial03.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise RuntimeError("Invalid payroll catalogue")
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(230023)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS fm_dp_version(version int PRIMARY KEY,digest text NOT NULL)"
        )
        version = conn.execute("SELECT version,digest FROM fm_dp_version").fetchall()
        if version:
            if version != [(1, PIN)]:
                raise RuntimeError("Unsupported payroll schema")
            migrate_monthly(conn, role)
            return
        conn.execute(
            """CREATE TABLE fm_dp_nature(code text NOT NULL,name text NOT NULL,
            start_date date NOT NULL,end_date date,PRIMARY KEY(code,start_date),
            CHECK(end_date>=start_date))"""
        )
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO fm_dp_nature VALUES (%s,%s,%s,%s)",
                [(r["code"], r["name"], r["start"], r["end"]) for r in json.loads(raw)["rows"]],
            )
        conn.execute("""CREATE TABLE fm_dp_history(
            host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,environment text NOT NULL,
            category text NOT NULL CHECK(category IN ('worker','contract','rubric')),
            code text NOT NULL,
            revision integer NOT NULL CHECK(revision>0),payload jsonb,actor text NOT NULL,
            correlation text NOT NULL, recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY(host,tenant,unit,environment,category,code,revision))""")
        conn.execute("ALTER TABLE fm_dp_history ENABLE ROW LEVEL SECURITY")
        conn.execute("ALTER TABLE fm_dp_history FORCE ROW LEVEL SECURITY")
        conn.execute(
            sql.SQL("CREATE POLICY dp_read ON fm_dp_history FOR SELECT USING (" + PREDICATE + ")")
        )
        conn.execute(
            sql.SQL(
                "CREATE POLICY dp_insert ON fm_dp_history FOR INSERT WITH CHECK ("
                + PREDICATE
                + " AND actor=current_setting('nfcore.dp_actor',true))"
            )
        )
        schema = conn.execute("SELECT current_schema()").fetchone()
        if not schema:
            raise RuntimeError("Missing schema")
        who = sql.Identifier(role)
        conn.execute(
            sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(sql.Identifier(schema[0]), who)
        )
        conn.execute(
            sql.SQL("GRANT SELECT ON fm_dp_history,fm_dp_nature,fm_dp_version TO {}").format(who)
        )
        conn.execute(sql.SQL("GRANT INSERT ON fm_dp_history TO {}").format(who))
        conn.execute("INSERT INTO fm_dp_version VALUES (1,%s)", (PIN,))

        migrate_monthly(conn, role)


def migrate_monthly(conn: Connection[Any], role: str) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS fm_dp_monthly(
        host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,environment text NOT NULL,
        competence text NOT NULL, revision int NOT NULL CHECK(revision>0),
        payload jsonb NOT NULL, actor text NOT NULL, correlation text NOT NULL,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(host,tenant,unit,environment,competence,revision))""")
    conn.execute("ALTER TABLE fm_dp_monthly ENABLE ROW LEVEL SECURITY")
    conn.execute("ALTER TABLE fm_dp_monthly FORCE ROW LEVEL SECURITY")
    conn.execute("DROP POLICY IF EXISTS monthly_scope ON fm_dp_monthly")
    conn.execute(
        sql.SQL(
            "CREATE POLICY monthly_scope ON fm_dp_monthly USING ("
            + PREDICATE
            + ") WITH CHECK ("
            + PREDICATE
            + " AND actor=current_setting('nfcore.dp_actor',true))"
        )
    )
    conn.execute(sql.SQL("GRANT SELECT,INSERT ON fm_dp_monthly TO {}").format(sql.Identifier(role)))

    conn.execute("""CREATE TABLE IF NOT EXISTS fm_dp_events(
        host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,environment text NOT NULL,
        event_key text NOT NULL, contract text NOT NULL, payload jsonb NOT NULL,
        actor text NOT NULL,correlation text NOT NULL,
        sequence_no bigint GENERATED ALWAYS AS IDENTITY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(host,tenant,unit,environment,event_key))""")
    conn.execute("ALTER TABLE fm_dp_events ENABLE ROW LEVEL SECURITY")
    conn.execute("ALTER TABLE fm_dp_events FORCE ROW LEVEL SECURITY")
    conn.execute("DROP POLICY IF EXISTS event_scope ON fm_dp_events")
    conn.execute(
        sql.SQL(
            "CREATE POLICY event_scope ON fm_dp_events USING ("
            + PREDICATE
            + ") WITH CHECK ("
            + PREDICATE
            + " AND actor=current_setting('nfcore.dp_actor',true))"
        )
    )
    conn.execute(sql.SQL("GRANT SELECT,INSERT ON fm_dp_events TO {}").format(sql.Identifier(role)))
    conn.execute("""CREATE TABLE IF NOT EXISTS fm_dp_collective(
        host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,environment text NOT NULL,
        instrument text NOT NULL, payload jsonb NOT NULL,
        actor text NOT NULL,correlation text NOT NULL,
        sequence_no bigint GENERATED ALWAYS AS IDENTITY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(host,tenant,unit,environment,instrument))""")
    conn.execute("ALTER TABLE fm_dp_collective ENABLE ROW LEVEL SECURITY")
    conn.execute("ALTER TABLE fm_dp_collective FORCE ROW LEVEL SECURITY")
    conn.execute("DROP POLICY IF EXISTS collective_scope ON fm_dp_collective")
    conn.execute(
        sql.SQL(
            "CREATE POLICY collective_scope ON fm_dp_collective USING ("
            + PREDICATE
            + ") WITH CHECK ("
            + PREDICATE
            + " AND actor=current_setting('nfcore.dp_actor',true))"
        )
    )
    conn.execute(
        sql.SQL("GRANT SELECT,INSERT ON fm_dp_collective TO {}").format(sql.Identifier(role))
    )
    conn.execute("""CREATE TABLE IF NOT EXISTS fm_dp_provisions(
        host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,environment text NOT NULL,
        competence text NOT NULL, revision int NOT NULL CHECK(revision>0), payload jsonb NOT NULL,
        actor text NOT NULL,correlation text NOT NULL,
        sequence_no bigint GENERATED ALWAYS AS IDENTITY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(host,tenant,unit,environment,competence,revision))""")
    conn.execute("ALTER TABLE fm_dp_provisions ENABLE ROW LEVEL SECURITY")
    conn.execute("ALTER TABLE fm_dp_provisions FORCE ROW LEVEL SECURITY")
    conn.execute("DROP POLICY IF EXISTS provisions_scope ON fm_dp_provisions")
    conn.execute(
        sql.SQL(
            "CREATE POLICY provisions_scope ON fm_dp_provisions USING ("
            + PREDICATE
            + ") WITH CHECK ("
            + PREDICATE
            + " AND actor=current_setting('nfcore.dp_actor',true))"
        )
    )
    conn.execute(
        sql.SQL("GRANT SELECT,INSERT ON fm_dp_provisions TO {}").format(sql.Identifier(role))
    )

    conn.execute("""CREATE TABLE IF NOT EXISTS fm_dp_obligations(
        host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,
        environment text NOT NULL CHECK(environment='homologation'),
        competence text NOT NULL, revision int NOT NULL CHECK(revision>0), payload jsonb NOT NULL,
        actor text NOT NULL,correlation text NOT NULL,
        sequence_no bigint GENERATED ALWAYS AS IDENTITY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(host,tenant,unit,environment,competence,revision))""")
    conn.execute("ALTER TABLE fm_dp_obligations ENABLE ROW LEVEL SECURITY")
    conn.execute("ALTER TABLE fm_dp_obligations FORCE ROW LEVEL SECURITY")
    conn.execute("DROP POLICY IF EXISTS obligations_scope ON fm_dp_obligations")
    conn.execute(
        sql.SQL(
            "CREATE POLICY obligations_scope ON fm_dp_obligations USING ("
            + PREDICATE
            + ") WITH CHECK ("
            + PREDICATE
            + " AND actor=current_setting('nfcore.dp_actor',true))"
        )
    )
    conn.execute(
        sql.SQL("GRANT SELECT,INSERT ON fm_dp_obligations TO {}").format(sql.Identifier(role))
    )

    conn.execute("""CREATE TABLE IF NOT EXISTS fm_dp_esocial(
        host text NOT NULL,tenant text NOT NULL,unit text NOT NULL,
        environment text NOT NULL CHECK(environment='homologation'),
        logical_id text NOT NULL,source text NOT NULL,revision int NOT NULL CHECK(revision>0),
        code text NOT NULL,proof text NOT NULL,sealed bytea NOT NULL,parents text NOT NULL,
        actor text NOT NULL,correlation text NOT NULL,
        sequence_no bigint GENERATED ALWAYS AS IDENTITY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        status text NOT NULL, receipt text,
        CHECK((status='stored' AND receipt IS NULL) OR
              (status='simulated' AND receipt IS NOT NULL AND receipt LIKE 'simulated-esocial:%')),
        PRIMARY KEY(host,tenant,unit,environment,logical_id,revision,status),
        UNIQUE(host,tenant,unit,environment,source,status))""")
    conn.execute("ALTER TABLE fm_dp_esocial ENABLE ROW LEVEL SECURITY")
    conn.execute("ALTER TABLE fm_dp_esocial FORCE ROW LEVEL SECURITY")
    conn.execute("DROP POLICY IF EXISTS esocial_scope ON fm_dp_esocial")
    conn.execute(sql.SQL("CREATE POLICY esocial_scope ON fm_dp_esocial USING (" + PREDICATE
        + ") WITH CHECK (" + PREDICATE + " AND actor=current_setting('nfcore.dp_actor',true))"))
    conn.execute(sql.SQL("GRANT SELECT,INSERT ON fm_dp_esocial TO {}").format(sql.Identifier(role)))


class Payroll:
    def __init__(self, conn: Connection[Any], role: str, scope: ExecutionScope, actor: str):
        restricted(conn, role)
        if not scope.host_namespace or not actor:
            raise RuntimeError("Incomplete authority")
        self.conn, self.scope, self.actor = conn, scope, actor
        conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
        if (
            conn.execute("SELECT version,digest FROM fm_dp_version").fetchall() != [(1, PIN)]
            or not conn.execute("SELECT 1 WHERE row_security_active('fm_dp_history')").fetchone()
        ):
            raise RuntimeError("Payroll unavailable")
        for key, value in zip(
            ("host", "tenant", "unit", "environment", "actor"),
            (*scope.identity_material, actor),
            strict=True,
        ):
            conn.execute("SELECT set_config(%s,%s,true)", ("nfcore.dp_" + key, value))

    def latest(self) -> dict[tuple[str, str], tuple[int, Any]]:
        return {
            (k, c): (v, r)
            for k, c, v, r in self.conn.execute("""SELECT DISTINCT ON(category,code)
        category,code,revision,payload FROM fm_dp_history ORDER BY category,code,revision DESC""")
        }

    def read(self) -> dict[str, Any]:
        return {
            "records": [
                {"revision": v, "record": r} for v, r in self.latest().values() if r is not None
            ],
            "natures": [
                {"code": c, "name": n, "start": s, "end": e}
                for c, n, s, e in self.conn.execute(
                    "SELECT * FROM fm_dp_nature ORDER BY code,start_date"
                )
            ],
        }

    def ensure_monthly(self) -> None:
        if not self.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_monthly')").fetchone():
            raise RuntimeError("Missing payroll partition")

    def lock(self) -> None:
        self.conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,23))",
            (json.dumps(self.scope.identity_material),),
        )

    def write(self, category: Kind, code: str, revision: int, command: Command | None) -> int:
        self.lock()
        state = self.latest()
        current, old = state.get((category, code), (0, None))
        if current != revision or (old is None and (revision or command is None)):
            raise Conflict("STALE_REVISION")
        data = None
        if command:
            rec = command.record
            if (rec.category, rec.code, command.revision) != (category, code, revision):
                raise Conflict("IDENTITY")
            if (
                isinstance(rec, Rubric)
                and not self.conn.execute(
                    """SELECT 1 FROM fm_dp_nature WHERE code=%s AND start_date<=%s
                    AND (end_date IS NULL OR end_date>=%s)""",
                    (rec.nature, rec.start, rec.end),
                ).fetchone()
            ):
                raise Conflict("NATURE_OUTSIDE_VALIDITY")
            if isinstance(rec, Contract):
                if not state.get(("worker", rec.worker), (0, None))[1] or (
                    old and old["worker"] != rec.worker
                ):
                    raise Conflict("WORKER_REQUIRED")
                check_links(
                    self.scope,
                    rec,
                    [
                        Contract.model_validate(r)
                        for _, r in state.values()
                        if r and r.get("worker") == rec.worker
                    ],
                )
            data = Jsonb(rec.model_dump(mode="json"))
        elif category == "worker" and any(r and r.get("worker") == code for _, r in state.values()):
            raise Conflict("WORKER_IN_USE")
        self.conn.execute(
            """INSERT INTO fm_dp_history(host,tenant,unit,environment,category,code,
            revision,payload,actor,correlation)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                *self.scope.identity_material,
                category,
                code,
                revision + 1,
                data,
                self.actor,
                self.scope.correlation_id,
            ),
        )
        return revision + 1
