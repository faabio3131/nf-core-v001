"""R1-RTC bloco B em PostgreSQL real: triagem e marcos do Fundo do ICMS ficam
na Central de Economia Fiscal, isolados por tenant e imutáveis."""
import os
from datetime import date
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from kordena_fiscal.application.icms_compensation_fund_service import (
    list_fund_records,
    record_fund_milestone,
    record_fund_triage,
    view_fund_record,
)
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase

ISSUER = Cnpj("12345678000195")
FACTS = {
    "tax": "ICMS", "uf": "SP", "benefit_reference": "Decreto sintético 1/2020",
    "granted_on": "2020-03-01", "fixed_term": True, "conditioned": True,
    "lc160_registration_deposit": True, "lc160_art3_s2a": False,
    "conditions_met_timely": True, "zfm_alc": False,
    "regularity": {"rfb": True, "cadin": True, "fgts": True},
    "economic_repercussion_evidence": True, "review_reference": "synthetic-fund-review",
}


def _scope(tenant: str) -> ExecutionScope:
    return ExecutionScope(tenant, "unit-a", FiscalEnvironment.HOMOLOGATION, "test", "fm-nfcore")


def test_real_postgres_fund_triage_and_milestones(monkeypatch):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for R1-RTC fund")
    suffix = uuid4().hex
    schema_name, role_name = "fund_test_" + suffix, "fund_role_" + suffix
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
            with database.economy(_scope("tenant-a")) as store:
                first = record_fund_triage(
                    store, ISSUER, date(2026, 12, 1), FACTS, date(2026, 12, 17))
                again = record_fund_triage(
                    store, ISSUER, date(2026, 12, 1), FACTS, date(2026, 12, 17))
                assert first["created"] and not again["created"]
                record_fund_milestone(
                    store, ISSUER, first["record_id"], stage="habilitation_requested",
                    on=date(2027, 2, 1), evidence_reference="protocolo-sintetico",
                )
            with database.economy(_scope("tenant-b")) as other:
                assert other.record("fm_economy_snapshots", first["record_id"]) is None
                assert list_fund_records(other, ISSUER)["records"] == []
            with database.economy(_scope("tenant-a")) as store:
                row = store.record("fm_economy_snapshots", first["record_id"])
                assert row is not None and row["version"] == 2
                assert row["content"]["result"]["transmission_authorized"] is False
                assert row["content"]["milestones"][0]["stage"] == "habilitation_requested"
                listing = list_fund_records(store, ISSUER)
                assert [r["record_id"] for r in listing["records"]] == [first["record_id"]]
                assert listing["records"][0]["next_stage"] == "habilitation_decided"
                view = view_fund_record(store, ISSUER, first["record_id"])
                assert [h["version"] for h in view["history"]] == [2, 1]
                assert list_fund_records(store, Cnpj("11222333000181"))["records"] == []
                with pytest.raises(psycopg.Error):
                    store._conn.execute(
                        "UPDATE fm_economy_snapshots SET digest=digest WHERE record_id=%s",
                        (first["record_id"],),
                    )
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))
            admin.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role_name)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role_name)))
