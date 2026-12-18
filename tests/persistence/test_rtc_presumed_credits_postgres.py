"""A9: mecânica do ledger PostgreSQL com dados sintéticos, sem prova de elegibilidade fiscal."""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from kordena_fiscal.application.rtc_presumed_credit_service import (
    get_presumed_credit_balance,
    record_presumed_credit_appropriation,
    record_presumed_credit_reversal,
)
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.tax.rtc_presumed_credits import (
    PresumedCreditAppropriationInput,
    PresumedCreditReversalInput,
)

ISSUER = Cnpj("12345678000195")
ACCESS_KEY = "35261212345678000195550010000009991000000999"


def _scope(tenant: str) -> ExecutionScope:
    return ExecutionScope(tenant, "unit-a", FiscalEnvironment.HOMOLOGATION, "test", "fm-nfcore")


def test_real_postgres_presumed_credit_rls_and_immutability(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for R1-RTC A9 presumed credits")
    suffix = uuid4().hex
    schema_name, role_name = "a9_test_" + suffix, "a9_role_" + suffix
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        admin.execute(
            sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(
                sql.Identifier(role_name)
            )
        )
        try:
            uri = urlsplit(dsn)
            query = dict(parse_qsl(uri.query, keep_blank_values=True))
            query["options"] = f"-c search_path={schema_name}"
            database = PostgresFiscalDatabase(
                urlunsplit(uri._replace(query=urlencode(query, quote_via=quote)))
            )
            database.initialize(enable_economy=True, economy_runtime_role=role_name)
            monkeypatch.setenv("NFCORE_ECONOMY_ENABLED", "true")
            monkeypatch.setenv("NFCORE_ECONOMY_RUNTIME_ROLE", role_name)
            entry = PresumedCreditAppropriationInput(
                document_access_key=ACCESS_KEY,
                item_number=1,
                tax_code="CBS",
                c_cred_pres="02",
                table_version="fixture-ledger-v1",
                normative_reference="fixture sintética: sem enquadramento fiscal",
                base_amount=Decimal("500.00"),
                credit_rate_pct=Decimal("4.0000"),
                reviewed_by="auditor@fmtec",
                approval_reference="APR-PG-001",
            )
            with database.economy(_scope("tenant-a")) as store:
                created = record_presumed_credit_appropriation(
                    store, ISSUER, date(2026, 12, 1), entry
                )
                assert created["balance_cents"] == 2000
                rev = record_presumed_credit_reversal(
                    store,
                    ISSUER,
                    date(2026, 12, 1),
                    created["record_id"],
                    PresumedCreditReversalInput(
                        reversal_reference="REV-PG-001",
                        amount_cents=500,
                        reason="estorno parcial pg",
                        reviewed_by="auditor@fmtec",
                    ),
                )
                assert rev["balance_cents"] == 1500
            with database.economy(_scope("tenant-b")) as other:
                with pytest.raises(FiscalValidationError):
                    get_presumed_credit_balance(other, ISSUER, created["record_id"])
            with database.economy(_scope("tenant-a")) as store:
                bal = get_presumed_credit_balance(store, ISSUER, created["record_id"])
                assert bal["version"] == 2
                assert bal["balance_cents"] == 1500
                persisted = store.record("fm_economy_snapshots", created["record_id"])
                assert persisted is not None
                assert persisted["content"]["transmission_authorized"] is False
        finally:
            admin.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema_name))
            )
            admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role_name)))
