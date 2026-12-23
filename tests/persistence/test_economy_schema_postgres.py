"""PostgreSQL T01 schema rehearsal: real SQL, RLS and immutable rows."""
import os
from datetime import date
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from support.tenant_rls import with_tenant_rls

from kordena_fiscal.cognitive import CognitiveAdviceService, default_baselines
from kordena_fiscal.cognitive.contracts import AdviceRequest
from kordena_fiscal.cognitive.economy_contract import AGENTS, project_economy
from kordena_fiscal.cognitive.economy_reader import read_economy_evidence
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.economy_schema import (
    ECONOMY_NAME,
    ECONOMY_SCHEMA,
    ECONOMY_VERSION,
    SCOPE_PREDICATE,
    TABLES,
    is_scope_predicate,
)
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.persistence.recovery_authority_schema import RECOVERY_AUTHORITY_VERSION


def _scope(tenant="tenant-a", unit="unit-a", host="fm-nfcore",
           environment=FiscalEnvironment.HOMOLOGATION):
    return ExecutionScope(tenant, unit, environment, "test", host)


def test_real_postgres_economy_schema_scope_and_immutability(monkeypatch, tmp_path):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for T01")
    suffix = uuid4().hex
    schema_name = "economy_test_" + suffix
    role_name = "economy_role_" + suffix
    # Existing CI database role is responsible for sandbox DDL only.
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(
            sql.Identifier(role_name)
        ))
        database = None
        try:
            uri = urlsplit(dsn)
            query = dict(parse_qsl(uri.query, keep_blank_values=True))
            query["options"] = f"-c search_path={schema_name}"
            database = PostgresFiscalDatabase(
                urlunsplit(uri._replace(query=urlencode(query, quote_via=quote)))
            )
            assert ECONOMY_VERSION not in database.initialize()
            # Rehearse a real upgrade from the previously certified v25.
            # Do not change that migration or rebuild existing fiscal tables.
            with database.schema_maintenance(), database.connection() as conn:
                for statement in ECONOMY_SCHEMA:
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO fm_schema_migrations (version,name,applied_at) VALUES (?,?,?)",
                    (ECONOMY_VERSION, ECONOMY_NAME, "synthetic-v25"),
                )
            assert database.initialize(
                enable_economy=True, economy_runtime_role=role_name,
            ) == (RECOVERY_AUTHORITY_VERSION,)
            assert database.initialize(enable_economy=True) == ()
            tail = with_tenant_rls((RECOVERY_AUTHORITY_VERSION, 28))
            assert database.applied_migrations()[-len(tail):] == tail
            monkeypatch.setenv("NFCORE_ECONOMY_ENABLED", "true")
            monkeypatch.setenv("NFCORE_ECONOMY_RUNTIME_ROLE", role_name)
            with database.economy(_scope(tenant="tenant-migration")) as scoped:
                scoped.append_snapshot(
                    record_id="migration-proof", version=1, competence=date(2026, 11, 1),
                    issuer=Cnpj("12345678000195"), content={"revenue_cents": 10},
                )
            with database.economy(_scope(tenant="tenant-b")) as scoped:
                assert scoped.snapshot("migration-proof", 1) is None
            with database.economy(_scope(tenant="tenant-migration")) as scoped:
                assert scoped.snapshot("migration-proof", 1) == {"revenue_cents": 10}
            with database.economy(_scope(tenant="tenant-c")) as scoped:
                scoped.append_snapshot(
                    record_id="migration-proof", version=1, competence=date(2026, 11, 1),
                    issuer=Cnpj("12345678000195"), content={"revenue_cents": 20},
                )
            _certify_t02_read_only(database)
            _certify_t05(database)
            _certify_t06(database)
            _certify_t07_transition(database)
            _certify_t08_federal(database)
            _certify_t09_state(database, monkeypatch)
            # T22 closes only the missing runtime boundary. Reuse all prior
            # reviewed inputs and assertions in this same isolated database.
            from fastapi.testclient import TestClient

            from kordena_fiscal.runtime.api import create_runtime_app
            from kordena_fiscal.runtime.config import RuntimeSettings

            with monkeypatch.context() as runtime_env:
                runtime_env.setenv("NFCORE_COGNITIVE_ENABLED", "true")
                runtime_env.setenv("NFCORE_HUMAN_MFA", "disabled")
                app = create_runtime_app(RuntimeSettings.from_mapping({
                    "NFCORE_ENVIRONMENT": "test",
                    "NFCORE_PERSISTENCE_BACKEND": "postgres",
                    "DATABASE_URL": database._dsn,
                }))
                assert app.state.nfcore_runtime_composition is not None
                with TestClient(app, base_url="https://testserver") as web:
                    _t22_simples_runtime(database, web)
                    _certify_t10_municipal(database, web)
                    _certify_t11(database)
                    _certify_t12(database, monkeypatch, tmp_path, web)
            admin.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema_name)))
            # Explicitly add DML permissions only in this sandbox to prove
            # that the RLS policies, not solely GRANTs, deny mutation.
            for table in TABLES:
                admin.execute(sql.SQL("GRANT UPDATE, DELETE ON {} TO {}").format(
                    sql.Identifier(table), sql.Identifier(role_name),
                ))
            # Keep the subsequent original tests in a distinct partition.
            with psycopg.connect(dsn, autocommit=True) as runtime:
                runtime.execute(sql.SQL("SET search_path TO {}").format(
                    sql.Identifier(schema_name)
                ))
                with pytest.raises(FiscalValidationError, match="bypass RLS"):
                    with EconomyStore.transaction(runtime, _scope()):
                        pass
                runtime.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(role_name)))
                with EconomyStore.transaction(runtime, _scope()) as store:
                    digest = store.append_snapshot(
                        record_id="s", version=1, competence=date(2026, 11, 1),
                        issuer=Cnpj("12345678000195"), content={"revenue_cents": 100},
                    )
                    assert len(digest) == 64
                    assert store.snapshot("s", 1) == {"revenue_cents": 100}
                    store.append_benefit(
                        record_id="b", version=1, tax_code="ICMS", jurisdiction="SP",
                        normative_reference="synthetic-only", valid_from=date(2026, 1, 1),
                        valid_until=date(2027, 1, 1), content={"eligible": False},
                    )
                    store.append_opportunity(
                        record_id="o", version=1, snapshot_id="s", snapshot_version=1,
                        benefit_id="b", benefit_version=1, estimated_cents=10,
                        content={"status": "potential"},
                    )
                    store.append_credit_entry(
                        record_id="credit", opportunity_id="o", opportunity_version=1,
                        tax_code="ICMS", competence=date(2026, 11, 1),
                        movement="identified", amount_cents=10,
                        evidence_reference="synthetic-only",
                    )
                    store.append_dossier(
                        record_id="d", version=1, opportunity_id="o", opportunity_version=1,
                        archive_reference="synthetic-only", digest=digest,
                    )
                    for table in TABLES:
                        assert len(store.records(table)) == 1
                    assert runtime.execute(
                        "UPDATE fm_economy_snapshots SET version=2"
                    ).rowcount == 0
                    assert runtime.execute("DELETE FROM fm_economy_snapshots").rowcount == 0
                with pytest.raises(FiscalValidationError, match="active scoped transaction"):
                    store.records("fm_economy_snapshots")
                with pytest.raises(FiscalValidationError, match="active scoped transaction"):
                    EconomyStore(runtime, _scope()).snapshot("s", 1)
                assert runtime.execute(
                    "SELECT count(*) FROM fm_economy_snapshots"
                ).fetchone() == (0,)
                with pytest.raises(RuntimeError, match="force rollback"):
                    with EconomyStore.transaction(runtime, _scope()) as rollback_store:
                        rollback_store.append_snapshot(
                            record_id="rolled-back", version=1, competence=date(2026, 11, 1),
                            issuer=Cnpj("12345678000195"), content={"revenue_cents": 100},
                        )
                        raise RuntimeError("force rollback")
                with EconomyStore.transaction(runtime, _scope()) as rollback_store:
                    assert rollback_store.snapshot("rolled-back", 1) is None
                for scope in (
                    _scope(tenant="tenant-b"), _scope(unit="unit-b"), _scope(host="other"),
                    _scope(environment=FiscalEnvironment.PRODUCTION),
                ):
                    with EconomyStore.transaction(runtime, scope) as store:
                        assert store.snapshot("s", 1) is None
                        for table in TABLES:
                            assert store.records(table) == ()
                        assert runtime.execute(
                            "SELECT count(*) FROM fm_economy_snapshots"
                        ).fetchone() == (0,)
                with EconomyStore.transaction(runtime, _scope()) as store:
                    assert store.snapshot("s", 1) == {"revenue_cents": 100}
                    with pytest.raises(FiscalValidationError, match="exact values"):
                        store.append_snapshot(
                            record_id="invalid", version=1, competence=date(2026, 11, 1),
                            issuer=Cnpj("12345678000195"), content={"value": 0.1},
                        )
                    with pytest.raises(psycopg.errors.UniqueViolation):
                        with runtime.transaction():
                            store.append_snapshot(
                                record_id="s", version=1, competence=date(2026, 11, 1),
                                issuer=Cnpj("12345678000195"), content={"revenue_cents": 999},
                            )
                with pytest.raises(psycopg.errors.ForeignKeyViolation):
                    with EconomyStore.transaction(runtime, _scope(tenant="tenant-b")) as store:
                        store.append_opportunity(
                            record_id="foreign", version=1, snapshot_id="s", snapshot_version=1,
                            benefit_id=None, benefit_version=None, estimated_cents=1, content={},
                        )
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with EconomyStore.transaction(runtime, _scope()):
                        runtime.execute(
                            """INSERT INTO fm_economy_snapshots
                            SELECT host_namespace, 'tenant-b', unit_id, environment, record_id,
                                version, competence, issuer_cnpj, content, digest, created_at
                            FROM fm_economy_snapshots"""
                        )
        finally:
            if database is not None:
                database.close()
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role_name)))


def test_rls_predicate_pin_rejects_tenant_bypass():
    assert is_scope_predicate(SCOPE_PREDICATE)
    assert is_scope_predicate("(" + SCOPE_PREDICATE.replace("',", "'::text,") + ")")
    assert not is_scope_predicate("true")
    assert not is_scope_predicate(SCOPE_PREDICATE.replace(" AND ", " OR ", 1))
    assert not is_scope_predicate(SCOPE_PREDICATE.replace("nfcore.economy_unit_id", "other"))
    assert not is_scope_predicate(SCOPE_PREDICATE.replace(
        "nfcore.economy_unit_id", "nfcore.economy_unit_id "
    ))
    assert not is_scope_predicate(42)


def _certify_t02_read_only(database):
    from functools import partial

    scope = _scope(tenant="economy-t02")
    issuer = Cnpj("12345678000195")
    with database.economy(scope) as store:
        snap_hash = store.append_snapshot(
            record_id="snap-t02", version=1, competence=date(2026, 11, 1),
            issuer=issuer, content={"restricted_detail": "DO_NOT_SEND_TO_MODEL"},
        )
        rule_hash = store.append_benefit(
            record_id="rule-t02", version=1, tax_code="ICMS", jurisdiction="SP",
            normative_reference="synthetic-only", valid_from=date(2026, 1, 1),
            valid_until=date(2027, 1, 1), content={
                "review_status": "reviewed", "review_reference": "fixture-review",
                "legal_citations": [{
                    "act": "Synthetic test act", "provision": "Test article",
                    "source_url": "https://www.gov.br/receitafederal/pt-br",
                    "source_sha256": "c" * 64, "published_on": "2025-01-01",
                    "valid_from": "2026-01-01", "valid_until": "2027-01-01",
                    "review_reference": "fixture-review",
                }],
            },
        )
        for kind in AGENTS.values():
            store.append_opportunity(
                record_id=kind, version=1, snapshot_id="snap-t02", snapshot_version=1,
                benefit_id="rule-t02", benefit_version=1, estimated_cents=12000,
                content={
                    "kind": kind, "rule_digest": rule_hash, "snapshot_digest": snap_hash,
                    "rule_review_reference": "fixture-review",
                    "calculation_status": "deterministic",
                    "engine_version": "test-v1", "calculation_reference": "fixture-calc",
                },
            )
    reader = partial(database.economy, read_only=True)
    for cap, kind in AGENTS.items():
        evidence = read_economy_evidence(reader, scope, cap, kind)
        assert len(evidence) == 2
        assert "DO_NOT_SEND_TO_MODEL" not in repr(evidence)
        request = AdviceRequest(
            scope=scope, request_id=kind, actor_id="synthetic-role",
            granted_capabilities=frozenset({cap}), capability=cap,
            evidence=evidence, subject_id=kind,
        )
        result = CognitiveAdviceService(baselines=default_baselines()).advise(request)
        candidate = project_economy(request, result).candidates[0]
        assert candidate.estimated_cents == 12000
        assert candidate.rule.digest == rule_hash
        assert candidate.snapshot.digest == snap_hash
        for foreign in (
            _scope(tenant="foreign"), _scope(tenant="economy-t02", unit="foreign"),
            _scope(tenant="economy-t02", host="foreign"),
            _scope(tenant="economy-t02", environment=FiscalEnvironment.PRODUCTION),
        ):
            assert read_economy_evidence(reader, foreign, cap, kind) == ()
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        with database.economy(scope, read_only=True) as store:
            store.append_snapshot(
                record_id="no-write", version=1, competence=date(2026, 11, 1),
                issuer=issuer, content={},
            )
    with database.economy(scope) as store:
        assert store.snapshot("no-write", 1) is None
        assert len(store.records("fm_economy_opportunities")) == 3


def _certify_t05(database):
    from functools import partial

    from kordena_fiscal.application.simples_diagnostic_service import import_reviewed_inputs
    from kordena_fiscal.tax.simples_nacional import LEGAL_REFERENCES, RULE_DIGEST

    scope = _scope(tenant="economy-t05")
    competence = date(2026, 1, 1)
    content = {
        "schema_version": "nfcore.simples-facts/2026-v1",
        "review_status": "reviewed", "review_reference": "synthetic-fixture-review",
        "opened_month": "2024-01-01", "uf": "SP", "activity": "service_factor_r",
        "company_history_reference": "fixture", "activity_reference": "fixture",
        "optant_reference": "fixture", "ordinary_domestic_base_cents": 100_000,
        "months": [
            {"competence": f"2025-{m:02d}-01", "domestic_cents": 1_500_000,
             "export_cents": 0, "payroll_cents": 0, "evidence_reference": "fixture"}
            for m in range(1, 13)
        ] + [{"competence": "2026-01-01", "domestic_cents": 100_000,
              "export_cents": 0, "payroll_cents": 0, "evidence_reference": "fixture"}],
        "scenario": {
            "next_month": {"competence": "2026-02-01", "domestic_cents": 100_000,
                           "export_cents": 0, "payroll_cents": 0,
                           "evidence_reference": "forecast-fixture"},
            "ordinary_domestic_base_cents": 100_000,
            "additional_pro_labore_cents": 4_648_000,
            "additional_tax_cost_cents": 1000, "cost_reference": "fixture",
        },
    }
    policy = {
        "engine_rule_digest": RULE_DIGEST, "review_status": "reviewed",
        "review_reference": "synthetic-fixture-review",
        "legal_citations": [
            {"act": "Synthetic fixture", "provision": "test", "source_url": url,
             "source_sha256": "c" * 64, "published_on": "2025-01-01",
             "valid_from": "2026-01-01", "valid_until": "2027-01-01",
             "review_reference": "synthetic-fixture-review"} for url in LEGAL_REFERENCES
        ],
    }

    def verify(issuer, facts):
        assert issuer == "12345678000195"
        assert facts.uf == "SP"

    kwargs = dict(
        snapshot_id="t05-snapshot", snapshot_version=1, competence=competence,
        issuer=Cnpj("12345678000195"), content=content, rule_id="t05-rule",
        rule_version=1, rule_content=policy, verify_issuer=verify,
    )
    with database.economy(scope) as store:
        result = import_reviewed_inputs(store, **kwargs)
        assert result == import_reviewed_inputs(store, **kwargs)
        assert len(store.records("fm_economy_opportunities")) == 2
        assert not store.records("fm_economy_credit_entries")
    reader = partial(database.economy, read_only=True)
    for capability, kind in AGENTS.items():
        if kind == "credit":
            continue
        record_id = result["evaluation_ids"][kind]
        evidence = read_economy_evidence(reader, scope, capability, record_id)
        assert len(evidence) == 4
        request = AdviceRequest(
            scope=scope, request_id=kind, actor_id="synthetic-reviewer",
            granted_capabilities=frozenset({capability}), capability=capability,
            evidence=evidence, subject_id=record_id,
        )
        advice = CognitiveAdviceService(baselines=default_baselines()).advise(request)
        candidate = project_economy(request, advice).candidates[0]
        assert candidate.competence == "2026-02-01"
        assert candidate.estimated_cents == result["scenario"]["net_estimated_tax_saving_cents"]
        for foreign in (
            _scope(tenant="foreign"), _scope(tenant="economy-t05", unit="foreign"),
            _scope(tenant="economy-t05", host="foreign"),
            _scope(tenant="economy-t05", environment=FiscalEnvironment.PRODUCTION),
        ):
            assert read_economy_evidence(reader, foreign, capability, record_id) == ()


def _certify_t06(database):
    from copy import deepcopy

    from kordena_fiscal.application.simples_segregation_service import (
        SCHEMA,
        evaluate_segregation,
        import_reviewed_segregation,
    )
    from kordena_fiscal.tax.simples_segregation import SOURCE, VERSION

    scope = _scope(tenant="economy-t06")
    competence = date(2026, 1, 1)
    content = {
        "schema_version": SCHEMA, "review_status": "reviewed",
        "review_reference": "synthetic-fixture-review", "opened_month": "2026-01-01",
        "uf": "SP", "activity": "commerce", "basis": "accrual",
        "company_history_reference": "fixture", "activity_reference": "fixture",
        "optant_reference": "fixture", "domestic_cents": 300, "export_cents": 100,
        "months": [{"competence": "2026-01-01", "domestic_cents": 300,
                    "export_cents": 100, "payroll_cents": 0, "evidence_reference": "fixture"}],
        "lines": [
            {"line_id": key, "cents": 100, "activity": activity, "market": market,
             "federal": federal, "local": local,
             "evidence_reference": "fixture-doc-" + key, "treatment_reference": "fixture-review"}
            for key, activity, market, federal, local in (
                ("a", "commerce", "domestic", "monophase_downstream", "icms_substituted"),
                ("b", "commerce", "domestic", "ordinary", "icms_substitute"),
                ("c", "service_iii", "domestic", "ordinary", "iss_withheld"),
                ("d", "commerce", "export", "ordinary", "ordinary"),
            )
        ],
    }
    policy = {
        "engine_version": VERSION, "review_status": "reviewed",
        "review_reference": "synthetic-fixture-review",
        "legal_citations": [{
            "act": "Synthetic fixture", "provision": "art.25 test", "source_url": SOURCE,
            "source_sha256": "c" * 64, "published_on": "2025-01-01",
            "valid_from": "2026-01-01", "valid_until": "2027-01-01",
            "review_reference": "synthetic-fixture-review",
        }],
    }

    def verify(issuer, facts):
        assert issuer == "12345678000195"
        assert facts.uf == "SP"
        assert facts.competence == competence

    refs = dict(snapshot_id="t06-snapshot", snapshot_version=1, rule_id="t06-rule",
                rule_version=1, verify_issuer=verify)
    kwargs = dict(**refs, competence=competence, issuer=Cnpj("12345678000195"),
                  content=content, rule_content=policy)
    with database.economy(scope) as store:
        result = import_reviewed_segregation(store, **kwargs)
        assert result == import_reviewed_segregation(store, **kwargs)
        assert result["status"] == "classified"
        assert len(result["buckets"]) == 4
        assert sum(b["cents"] for b in result["buckets"]) == 400
        assert len(store.records("fm_economy_snapshots")) == 1
        assert len(store.records("fm_economy_benefits")) == 1
        assert not store.records("fm_economy_opportunities")
        assert not store.records("fm_economy_credit_entries")
        changed = deepcopy(content)
        changed["lines"][0]["treatment_reference"] = "new-reference"
        with pytest.raises(FiscalValidationError, match="immutable"):
            import_reviewed_segregation(store, **{**kwargs, "content": changed})
        invalid = deepcopy(content)
        invalid["domestic_cents"] = 299
        with pytest.raises(FiscalValidationError, match="reconcile"):
            import_reviewed_segregation(
                store, **{**kwargs, "snapshot_id": "invalid", "content": invalid},
            )
        assert store.snapshot("invalid", 1) is None
        assert store.record("fm_economy_benefits", "t06-rule", 1) is not None
    with database.economy(scope) as store:
        coded = deepcopy(content)
        line = coded["lines"][0]
        for field in ("federal", "local", "treatment_reference"):
            line.pop(field)
        codes = dict(ncm="33041000", cest="2000900", cfop="5405", operation_context="fixture")
        line.update(codes)
        coded["lines"] = [line]
        coded.update(domestic_cents=100, export_cents=0)
        item_rule = dict(**codes, activity="commerce", market="domestic", uf="SP",
                         valid_from="2026-01-01", valid_until="2027-01-01",
                         federal="monophase_downstream", local="icms_substituted",
                         source_url=SOURCE, rule_reference="fixture-coded-rule")
        coded_refs = {**refs, "snapshot_id": "coded", "rule_id": "coded-policy"}
        imported = import_reviewed_segregation(store, **{
            **kwargs, **coded_refs, "content": coded, "rule_content": policy | {
                "item_rules": [item_rule],
            },
        })
        assert imported["buckets"] == [{"activity": "commerce", "market": "domestic",
                                       "federal": "monophase_downstream",
                                       "local": "icms_substituted", "cents": 100}]
    with database.economy(scope, read_only=True) as store:
        assert imported == evaluate_segregation(store, **coded_refs)
        assessed = evaluate_segregation(store, **coded_refs, assessment=True)
        assert {"pis", "cofins", "icms"} <= set(assessed["buckets"][0]["excluded"])
        assert evaluate_segregation(store, **refs) == result
        assessment = evaluate_segregation(store, **refs, assessment=True)
        assert assessment["status"] == "estimated"
        assert assessment["estimated_das_cents"] == 12
        assert assessment["advisory_only"] is True
        assert assessment == evaluate_segregation(store, **refs, assessment=True)
    # Exercise the release pin through the production importer, SQL and reload.
    import hashlib
    import json
    from importlib.resources import files

    raw = files("kordena_fiscal.tax").joinpath("official/sp_2026s1_v1.json").read_bytes()
    pack = json.loads(raw)
    release_policy = deepcopy(policy)
    release_policy["item_catalog_sha256"] = hashlib.sha256(raw).hexdigest()
    jan_rules = [r for r in pack["item_rules"] if r["valid_from"] <= competence.isoformat()
                 < r["valid_until"]]
    for key in sorted({key for r in jan_rules for key in r["sources"]}):
        source = pack["sources"][key]
        release_policy["legal_citations"].append({
            **policy["legal_citations"][0], "source_url": source["url"],
            "source_sha256": source["sha256"], "provision": source["provision"],
        })
    release_input = deepcopy(coded)
    release_input["lines"][0]["operation_context"] = jan_rules[0]["operation_context"]
    release_refs = {**refs, "snapshot_id": "release-coded", "rule_id": "release-policy"}
    with database.economy(scope) as store:
        actual = import_reviewed_segregation(store, **{
            **kwargs, **release_refs, "content": release_input, "rule_content": release_policy,
        })
        assert actual["buckets"] == imported["buckets"]
        saved = store.record("fm_economy_benefits", "release-policy", 1)
        assert saved["valid_until"] == "2026-04-01"
        assert saved["content"]["item_rules"] == jan_rules
    with database.economy(scope, read_only=True) as store:
        assert actual == evaluate_segregation(store, **release_refs)
    # Reference fixtures are synthetic, never evidence of official parity.
    reviewed = deepcopy(content)
    reviewed["pgdas_reference"] = {
        "competence": competence.isoformat(), "review_status": "reviewed",
        "review_reference": "fixture-review", "evidence_reference": "synthetic-pgdas",
        "segregation_digest": assessment["segregation_digest"],
        "assessment_digest": assessment["digest"],
        "tax_cents": assessment["tax_cents"],
        "total_cents": assessment["estimated_das_cents"],
    }
    with database.economy(scope) as store:
        invalid_ref = deepcopy(reviewed)
        invalid_ref["pgdas_reference"]["assessment_digest"] = "stale"
        with pytest.raises(FiscalValidationError, match="scoped"):
            import_reviewed_segregation(store, **{
                **kwargs, "snapshot_id": "invalid-pgdas", "content": invalid_ref,
            })
        assert store.snapshot("invalid-pgdas", 1) is None
        changed_history = deepcopy(reviewed)
        changed_history["company_history_reference"] = "other-reviewed-history"
        with pytest.raises(FiscalValidationError, match="scoped"):
            import_reviewed_segregation(store, **{
                **kwargs, "snapshot_id": "changed-history", "content": changed_history,
            })
        assert store.snapshot("changed-history", 1) is None
        verify_calls = []

        def count_verify(issuer, facts):
            verify_calls.append(issuer)
            return kwargs["verify_issuer"](issuer, facts)

        imported = import_reviewed_segregation(store, **{
            **kwargs, "snapshot_id": "reviewed-pgdas", "content": reviewed,
            "verify_issuer": count_verify,
        })
        assert verify_calls == ["12345678000195"]
        assert imported["status"] == "classified"
        assert "pgdas_comparison" not in imported
        assert imported["buckets"] == result["buckets"]
        # A malformed historical cash record must fail with the domain error,
        # not leak an unhandled KeyError or be treated as an estimate.
        malformed = deepcopy(content)
        malformed["basis"] = "cash"
        store.append_snapshot(
            record_id="invalid-cash-history", version=1, competence=competence,
            issuer=Cnpj("12345678000195"), content=malformed,
        )
    with database.economy(scope, read_only=True) as store:
        comparison = evaluate_segregation(store, **{
            **refs, "snapshot_id": "reviewed-pgdas", "assessment": True,
        })["pgdas_comparison"]
        assert comparison["status"] == "match"
        assert comparison["official_certification"] is False
        with pytest.raises(FiscalValidationError, match="invalid reviewed cash history"):
            evaluate_segregation(store, **{
                **refs, "snapshot_id": "invalid-cash-history", "assessment": True,
            })
    for foreign in (
        _scope(tenant="foreign"), _scope(tenant="economy-t06", unit="foreign"),
        _scope(tenant="economy-t06", host="foreign"),
        _scope(tenant="economy-t06", environment=FiscalEnvironment.PRODUCTION),
    ):
        with database.economy(foreign, read_only=True) as store:
            with pytest.raises(FiscalValidationError, match="unavailable"):
                evaluate_segregation(store, **refs)
    # An identical bundle in another authorized tenant needs its own reference.
    with database.economy(_scope(tenant="economy-t06-other")) as store:
        with pytest.raises(FiscalValidationError, match="scoped"):
            import_reviewed_segregation(store, **{
                **kwargs, "snapshot_id": "cross-scope-pgdas", "content": reviewed,
            })
        assert store.snapshot("cross-scope-pgdas", 1) is None
    blocked = deepcopy(content)
    blocked["lines"][0]["federal"] = "unknown"
    with database.economy(scope) as store:
        outcome = import_reviewed_segregation(
            store, **{**kwargs, "snapshot_version": 2, "content": blocked},
        )
        assert outcome["status"] == "blocked"
        assert outcome["buckets"] == []
    with database.economy(scope, read_only=True) as store:
        assert evaluate_segregation(store, **refs) == result
        assert evaluate_segregation(store, **{**refs, "snapshot_version": 2}) == outcome
        blocked_assessment = evaluate_segregation(
            store, **{**refs, "snapshot_version": 2}, assessment=True,
        )
        assert blocked_assessment["estimated_das_cents"] is None



def _certify_t07_transition(database):
    from copy import deepcopy
    from datetime import UTC, datetime

    from kordena_fiscal.application.simples_segregation_service import (
        TRANSITION_SCHEMA,
        evaluate_segregation,
        import_reviewed_segregation,
    )
    from kordena_fiscal.domain import (
        BrazilianJurisdiction,
        CnaeCode,
        FiscalAddress,
        FiscalProfile,
        StateRegistration,
        TaxRegimeCode,
    )
    from kordena_fiscal.tax.simples_nacional import TRANSITION_PARTITION_DIGEST
    from kordena_fiscal.tax.simples_segregation import SOURCE, TRANSITION_VERSION

    scope = _scope(tenant="economy-t07")
    competence = date(2027, 1, 1)
    profile = FiscalProfile(
        profile_id="t07-test-issuer", scope=scope, cnpj=Cnpj("12345678000195"),
        legal_name="Synthetic T07", tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
        state_registration=StateRegistration("SP", "123456789"),
        primary_cnae=CnaeCode("5611-2/01"),
        address=FiscalAddress(
            street="Rua Exemplo", number="100", district="Centro",
            municipality_name="Sao Paulo", jurisdiction=BrazilianJurisdiction("SP", "3550308"),
            postal_code="01001000",
        ),
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
    )
    evidence = {
        "scope_identity": list(scope.identity_material),
        "issuer_cnpj": profile.cnpj.value, "profile_id": profile.profile_id,
        "profile_version": profile.version, "crt": int(profile.tax_regime),
        "mode": "simples_unified", "effective_from": "2027-01-01T03:00:00+00:00",
        "source_reference": "synthetic-election", "version": 1,
        "refund_restriction_clear": True,
    }
    content = {
        "schema_version": TRANSITION_SCHEMA, "review_status": "reviewed",
        "review_reference": "synthetic-review", "opened_month": "2027-01-01",
        "uf": "SP", "activity": "commerce", "basis": "accrual",
        "company_history_reference": "fixture", "activity_reference": "fixture",
        "optant_reference": "fixture", "domestic_cents": 100000, "export_cents": 0,
        "months": [{"competence": "2027-01-01", "domestic_cents": 100000,
                    "export_cents": 0, "payroll_cents": 0, "evidence_reference": "fixture"}],
        "lines": [{
            "line_id": "a", "cents": 100000, "activity": "commerce", "market": "domestic",
            "federal": "ordinary", "local": "ordinary", "evidence_reference": "fixture-doc",
            "treatment_reference": "fixture-review",
            "transition_treatments": {
                "cbs": "ordinary", "ibs": "ordinary", "ipi": "non_incident",
                "icms": "ordinary", "iss": "non_incident",
            },
        }],
        "ibs_cbs_election": evidence,
    }
    policy = {
        "engine_version": TRANSITION_VERSION, "review_status": "reviewed",
        "engine_partition_digest": TRANSITION_PARTITION_DIGEST,
        "review_reference": "synthetic-review",
        "legal_citations": [{
            "act": "Synthetic fixture", "provision": "art.22 test", "source_url": SOURCE,
            "source_sha256": "c" * 64, "published_on": "2026-08-04",
            "valid_from": "2027-01-01", "valid_until": "2028-01-01",
            "review_reference": "synthetic-review",
        }],
    }

    def verify(issuer, facts):
        assert issuer == profile.cnpj.value
        assert facts.competence == competence
        return profile

    refs = dict(snapshot_id="t07-snapshot", snapshot_version=1, rule_id="t07-rule",
                rule_version=1, verify_issuer=verify)
    kwargs = dict(**refs, competence=competence, issuer=profile.cnpj,
                  content=content, rule_content=policy)
    with database.economy(scope) as store:
        result = import_reviewed_segregation(store, **kwargs)
        assert result["status"] == "classified"
        assert result == import_reviewed_segregation(store, **kwargs)
        latest = store.unique_monthly_snapshot(profile.cnpj.value, competence, TRANSITION_SCHEMA)
        assert latest is not None and latest["digest"] == result["snapshot_digest"]
        assert store.unique_monthly_snapshot(
            "09107283000140", competence, TRANSITION_SCHEMA,
        ) is None
        forged = deepcopy(content)
        forged["ibs_cbs_election"]["scope_identity"][0] = "foreign"
        with pytest.raises(FiscalValidationError, match="scope/profile mismatch"):
            import_reviewed_segregation(store, **{
                **kwargs, "snapshot_id": "forged", "content": forged,
            })
        assert store.snapshot("forged", 1) is None
    with database.economy(scope, read_only=True) as store:
        assessment = evaluate_segregation(store, **refs, assessment=True)
        assert assessment["status"] == "estimated"
        assert assessment["estimated_das_cents"] == 4000
        assert assessment["rtc_projection"]["issuance_authorized"] is False
        assert assessment["tax_cents"]["cbs"] == 613
        assert assessment["tax_cents"]["ibs"] == 7
    with database.economy(_scope(tenant="economy-t07-other"), read_only=True) as store:
        with pytest.raises(FiscalValidationError, match="unavailable"):
            evaluate_segregation(store, **refs, assessment=True)



def _certify_t08_federal(database):
    """One real PostgreSQL 16 transaction covers T08 immutable/RLS scope and replay."""
    from kordena_fiscal.application.federal_benefits_service import (
        evaluate_federal_benefit,
        import_reviewed_federal_benefit,
        search_federal_benefits,
    )
    from kordena_fiscal.tax.federal_benefits import (
        FACTS_SCHEMA,
        PROGRAMS,
        RULE_SCHEMA,
        ReviewedFederalIssuer,
    )
    from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime

    scope = _scope(tenant="economy-t08", unit="unit-a")
    program = PROGRAMS["REIDI"]
    facts = {
        "schema_version": FACTS_SCHEMA, "review_status": "reviewed",
        "review_reference": "t08-review-facts",
        "activity_cnae": "6201501", "operation_ncm": None,
        "operation": program.operation,
        "evidence": {key: "evidence-" + key for key in program.minimum_evidence},
    }
    policy = {
        "schema_version": RULE_SCHEMA, "review_status": "reviewed",
        "review_reference": "t08-review-policy",
        "program_code": program.code, "operation": program.operation,
        "allowed_regimes": ["lucro_real"],
        "cnae_scope": "reviewed_any", "allowed_cnaes": [],
        "ncm_scope": "reviewed_any", "allowed_ncms": [],
        "required_evidence": [], "valid_from": "2026-01-01",
        "valid_until": "2027-01-01",
        "legal_citations": [{
            "act": program.legal_act, "provision": "reviewed-synthetic",
            "source_url": program.official_url, "source_sha256": "b" * 64,
            "published_on": "2025-01-01",
            "valid_from": "2026-01-01", "valid_until": "2027-01-01",
            "review_reference": "t08-review-policy",
        }],
        # R1-RTC: since 2026 a federal program needs its reviewed LC 224/2025 framing.
        "lc224": {
            "applies": True, "modality": "reducao_base",
            "effective_from": "2026-01-01", "review_reference": "t08-review-policy",
        },
    }

    def verify(cnpj, competence):
        assert cnpj == "12345678000195"
        assert competence == date(2026, 11, 1)
        return ReviewedFederalIssuer(
            cnpj, "6201501", FederalIncomeTaxRegime.LUCRO_REAL,
            scope.identity_material,
        )

    kwargs = dict(
        snapshot_id="t08-snapshot", snapshot_version=1,
        competence=date(2026, 11, 1), issuer=Cnpj("12345678000195"),
        content=facts, benefit_id="t08-benefit",
        benefit_version=1, benefit_content=policy, verify_issuer=verify,
    )
    with database.economy(scope) as store:
        first = import_reviewed_federal_benefit(store, **kwargs)
        assert first["status"] == "potential"
        assert first["advisory_only"] is True
        assert first["issuance_authorized"] is False
        assert first["estimated_cents"] is None
        assert first == import_reviewed_federal_benefit(store, **kwargs)
        assert len(store.records("fm_economy_snapshots")) == 1
        assert len(store.records("fm_economy_benefits")) == 1
        assert not store.records("fm_economy_opportunities")
        incompatible = {**facts, "activity_cnae": "1111111"}
        with pytest.raises(FiscalValidationError, match="canonical"):
            import_reviewed_federal_benefit(store, **{
                **kwargs, "snapshot_id": "t08-forged", "content": incompatible,
            })
        assert store.record("fm_economy_snapshots", "t08-forged", 1) is None
        conflict = {**facts, "evidence": {
            **facts["evidence"], "reidi_habilitation": "replaced",
        }}
        with pytest.raises(FiscalValidationError, match="immutable"):
            import_reviewed_federal_benefit(store, **{**kwargs, "content": conflict})
    # The shared table may contain hundreds of unrelated T05–T07 rules.
    # SQL must filter federal schema BEFORE applying the 500-row limit.
    with database.economy(scope) as store:
        for index in range(501):
            store.append_benefit(
                record_id=f"t08-other-rule-{index:04d}", version=1,
                tax_code="SIMPLES", jurisdiction="BR",
                normative_reference="CGSN-140-reviewed-synthetic",
                valid_from=date(2026, 1, 1), valid_until=date(2027, 1, 1),
                content={"schema_version": "nfcore.simples-other/v1"},
            )
    with database.economy(scope, read_only=True) as store:
        assert len(store.records("fm_economy_benefits", limit=500)) == 500
        filtered = store.records(
            "fm_economy_benefits", limit=500, schema_version=RULE_SCHEMA,
        )
        assert len(filtered) == 1 and filtered[0]["record_id"] == "t08-benefit"
        with pytest.raises(FiscalValidationError, match="schema filter"):
            store.records("fm_economy_snapshots", schema_version=RULE_SCHEMA)
        assert evaluate_federal_benefit(
            store, snapshot_id="t08-snapshot", snapshot_version=1,
            benefit_id="t08-benefit", benefit_version=1, verify_issuer=verify,
        ) == first
        search = search_federal_benefits(
            store, snapshot_id="t08-snapshot", snapshot_version=1,
            verify_issuer=verify,
        )
        assert search["counts"]["potential"] == 1
        assert search["results"][0] == first
        assert search["coverage_truncated"] is False
        assert search["complete_national_coverage"] is False
    # Regression NF592-01: a future amendment cannot conceal revocation.
    with database.economy(scope) as store:
        for version, start, review_status in (
            (2, date(2026, 6, 1), "revoked"),
            (3, date(2027, 1, 1), "reviewed"),
        ):
            store.append_benefit(
                record_id="t08-benefit", version=version, tax_code=program.tax_code,
                jurisdiction="BR", normative_reference=program.legal_act,
                valid_from=start, valid_until=date(2028, 1, 1),
                content=policy | {"review_status": review_status,
                                  "valid_from": start.isoformat(),
                                  "valid_until": "2028-01-01"},
            )
        with pytest.raises(FiscalValidationError, match="null byte"):
            store.append_snapshot(
                record_id="t08-nul", version=1, competence=date(2026, 11, 1),
                issuer=Cnpj("12345678000195"), content={"invalid": "a\x00b"},
            )
        assert store.record("fm_economy_snapshots", "t08-nul", 1) is None
    with database.economy(scope, read_only=True) as store:
        assert store.benefit_version_at("t08-benefit", date(2026, 11, 1)) == 2
        with pytest.raises(FiscalValidationError, match="superseded"):
            evaluate_federal_benefit(
                store, snapshot_id="t08-snapshot", snapshot_version=1,
                benefit_id="t08-benefit", benefit_version=1, verify_issuer=verify,
            )
        result = search_federal_benefits(
            store, snapshot_id="t08-snapshot", snapshot_version=1, verify_issuer=verify,
        )
        assert result["counts"]["potential"] == 0
        assert result["results"][0]["benefit_version"] == 2
        assert result["results"][0]["reason_codes"] == ["rule_not_reviewed"]
    with database.economy(_scope(tenant="economy-t08-foreign"), read_only=True) as store:
        assert store.record("fm_economy_snapshots", "t08-snapshot", 1) is None
        assert store.record("fm_economy_benefits", "t08-benefit", 1) is None



def _certify_t09_state(database, monkeypatch):
    """T09 uses the exact same PostgreSQL v25 T01 store and FORCE RLS."""
    from kordena_fiscal.application.state_benefits_service import (
        evaluate_state_benefit,
        import_reviewed_state_benefit,
        search_state_benefits,
    )
    from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime
    from kordena_fiscal.tax.state_benefits import (
        FACTS_SCHEMA,
        RULE_SCHEMA,
        ReviewedStateIssuer,
    )

    scope = _scope(tenant="economy-t09", unit="unit-a")
    competence = date(2026, 11, 1)
    issuer = Cnpj("12345678000195")
    norm = "Decreto Estadual Sintetico 123/2026"
    url = "https://www.gov.br/testes/sintetico/ato-estadual"
    policy = {
        "schema_version": RULE_SCHEMA, "review_status": "reviewed",
        "review_reference": "reviewed-synthetic-T09",
        "uf": "SP", "benefit_kind": "base_reduction",
        "legal_path": "state_statute", "state_normative_reference": norm,
        "state_official_source_url": url,
        "valid_from": "2026-01-01", "valid_until": "2027-01-01",
        "legal_valid_until_inclusive": "2026-12-31",
        "allowed_regimes": ["lucro_real"],
        "cnae_scope": "allowlist", "allowed_cnaes": ["6201501"],
        "ncm_scope": "allowlist", "allowed_ncms": ["84713012"],
        "allowed_cfops": ["5102"], "allowed_operations": ["domestic_sale"],
        "required_evidence": [],
        "individual_concession_required": True,
        "legal_citations": [{
            "act": norm, "provision": "TESTE SINTETICO, NAO LEI",
            "source_url": url, "source_sha256": "a" * 64,
            "published_on": "2025-01-01", "valid_from": "2026-01-01",
            "valid_until": "2027-01-01",
            "review_reference": "reviewed-synthetic-T09",
        }],
    }
    facts = {
        "schema_version": FACTS_SCHEMA, "review_status": "reviewed",
        "review_reference": "reviewed-synthetic-T09",
        "uf": "SP", "activity_cnae": "6201501",
        "operation_ncm": "84713012", "operation_cfop": "5102",
        "operation": "domestic_sale",
        "evidence": {
            key: "proof-" + key for key in (
                "state_normative_review", "operation_classification_review",
                "taxpayer_status_review", "competence_review", "state_act_review",
                "state_registration_regular_review", "icms_st_applicability_review",
                "difal_applicability_review", "individual_concession_review",
            )
        },
        "individual_concession": {
            "status": "active", "competence": competence.isoformat(),
            "review_reference": "reviewed-synthetic-T09",
            "document_reference": "synthetic-pg-individual-grant",
            "issuer_cnpj": issuer.value, "uf": "SP",
            "valid_from": "2026-01-01", "valid_until": "2027-01-01",
        },
    }



    # Synthetic local review receipt; no live legislation or accountant approval.
    import hashlib
    import hmac
    import json

    from kordena_fiscal.application.state_review_gate import (
        REVIEW_KEY_ENV,
        review_claims,
    )

    key = "postgres-t09-synthetic-approval-key-xxxxxxxxxxxxxxxxxxxxxxxx"
    monkeypatch.setenv(REVIEW_KEY_ENV, key)
    claims = review_claims(
        policy=policy, facts=facts, scope_identity=scope.identity_material,
        issuer_cnpj=issuer.value, competence=competence,
        benefit_id="t09-sp-synthetic", benefit_version=1,
    )
    receipt = {
        "claims": claims,
        "reviewer_id": "synthetic-pg-reviewer",
        "approved_at": "2026-11-20T09:00:00+00:00",
        "decision": "internal_curatorial_accepted",
    }
    canonical = json.dumps(receipt, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":"))
    receipt["signature_hmac_sha256"] = hmac.new(
        key.encode(), canonical.encode(), hashlib.sha256,
    ).hexdigest()
    policy["internal_review_approval"] = receipt

    def verified_source_bytes_for_test(p):
        return len({x["source_url"] for x in p["legal_citations"]})

    def verify(cnpj, month):
        assert cnpj == issuer.value and month == competence
        return ReviewedStateIssuer(
            cnpj, "SP", "6201501", FederalIncomeTaxRegime.LUCRO_REAL,
            True, scope.identity_material,
        )

    payload = dict(
        snapshot_id="t09-state-facts", snapshot_version=1,
        competence=competence, issuer=issuer, content=facts,
        benefit_id="t09-sp-synthetic", benefit_version=1,
        benefit_content=policy, verify_issuer=verify,
        verified_source_bytes=verified_source_bytes_for_test,
    )
    with database.economy(scope) as store:
        first = import_reviewed_state_benefit(store, **payload)
        assert first["status"] == "potential"
        assert first["advisory_only"] is True
        assert first["approved_cents"] is None
        assert first["issuance_authorized"] is False
        assert import_reviewed_state_benefit(store, **payload) == first
        tampered = {**policy, "allowed_cfops": ["6102"]}
        claims_tampered = review_claims(
            policy=tampered, facts=facts, scope_identity=scope.identity_material,
            issuer_cnpj=issuer.value, competence=competence,
            benefit_id="t09-sp-synthetic", benefit_version=1,
        )
        signed_tampered = {**receipt, "claims": claims_tampered}
        canonical = json.dumps({k: v for k, v in signed_tampered.items()
                                if k != "signature_hmac_sha256"},
                               ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        signed_tampered["signature_hmac_sha256"] = hmac.new(
            key.encode(), canonical.encode(), hashlib.sha256,
        ).hexdigest()
        tampered["internal_review_approval"] = signed_tampered
        with pytest.raises(FiscalValidationError, match="immutable"):
            import_reviewed_state_benefit(
                store, **{**payload, "benefit_content": tampered},
            )
    # Concurrent replays from separate connections must be serialized, never
    # fail with a duplicate primary key after read-then-append.
    from concurrent.futures import ThreadPoolExecutor

    def replay_exact_same_scoped_case():
        with database.economy(scope) as store:
            return import_reviewed_state_benefit(store, **payload)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(replay_exact_same_scoped_case) for _ in range(2)]
        assert [f.result() for f in futures] == [first, first]

    # Same schema, other UF rules: SQL jurisdiction filtering precedes LIMIT.
    with database.economy(scope) as store:
        for index in range(501):
            store.append_benefit(
                record_id=f"t09-rj-synthetic-{index:04d}", version=1,
                tax_code="ICMS", jurisdiction="RJ",
                normative_reference="Decreto Teste Sintetico 1/2026",
                valid_from=date(2026, 1, 1), valid_until=date(2027, 1, 1),
                content={
                    **policy, "uf": "RJ",
                    "state_normative_reference": "Decreto Teste Sintetico 1/2026",
                },
            )
    with database.economy(scope, read_only=True) as store:
        assert len(store.records(
            "fm_economy_benefits", schema_version=RULE_SCHEMA, jurisdiction="SP",
        )) == 1
        with pytest.raises(FiscalValidationError, match="jurisdiction filter"):
            store.records("fm_economy_snapshots", jurisdiction="RJ")
        with pytest.raises(FiscalValidationError, match="jurisdiction filter"):
            store.records("fm_economy_benefits", jurisdiction="R' OR 1=1")
        assert evaluate_state_benefit(
            store, snapshot_id="t09-state-facts", snapshot_version=1,
            benefit_id="t09-sp-synthetic", benefit_version=1,
            verify_issuer=verify,
        ) == first
        result = search_state_benefits(
            store, snapshot_id="t09-state-facts", snapshot_version=1,
            verify_issuer=verify,
        )
        assert result["counts"]["potential"] == 1
        assert len(result["results"]) == 1
        assert result["results"][0] == first
        assert result["coverage_truncated"] is False

    # Same-UF future amendments do not displace the selected monthly rule.
    with database.economy(scope) as store:
        for version in range(2, 503):
            store.append_benefit(
                record_id="t09-sp-synthetic", version=version,
                tax_code="ICMS", jurisdiction="SP",
                normative_reference="Future synthetic ICMS amendment",
                valid_from=date(2027, 1, 1), valid_until=date(2028, 1, 1),
                content={"schema_version": "nfcore.revoked/v1", "review_status": "revoked"},
            )
    with database.economy(scope, read_only=True) as store:
        rows, truncated = store.state_benefit_candidates(
            jurisdiction="SP", competence=competence, schema_version=RULE_SCHEMA,
        )
        assert not truncated
        assert len(rows) == 1
        assert rows[0]["version"] == 1
        assert store.benefit_version_at("t09-sp-synthetic", competence) == 1
        assert evaluate_state_benefit(
            store, snapshot_id="t09-state-facts", snapshot_version=1,
            benefit_id="t09-sp-synthetic", benefit_version=1,
            verify_issuer=verify,
        )["status"] == "potential"
    with database.economy(_scope(tenant="economy-t09-foreign"), read_only=True) as store:
        assert store.record("fm_economy_snapshots", "t09-state-facts", 1) is None
        assert store.record("fm_economy_benefits", "t09-sp-synthetic", 1) is None


def _t22_login(database, web, scope):
    """Use the canonical durable identity, not a stubbed SurfaceReader."""
    from kordena_fiscal.security.human_identity import (
        HumanAccount,
        PortalRole,
        ScryptPasswordHasher,
    )
    from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER

    account_id = f"t22-{scope.tenant_id}-{scope.unit_id}"
    password = "Synthetic-only-T22-test-password"
    account = HumanAccount(
        account_id, f"{account_id}@example.test", ScryptPasswordHasher().hash(password),
        scope.tenant_id, PortalRole.OWNER, frozenset({scope.unit_id}),
    )
    database.human_accounts().save(account)
    web.cookies.clear()
    response = web.post("/v1/auth/login", json={"email": account.email, "password": password})
    assert response.status_code == 200, response.text
    bootstrap = web.get("/v1/portal/bootstrap")
    assert bootstrap.status_code == 200, bootstrap.text
    assert bootstrap.json()["projection"]["economy_center_available"] is True
    assert bootstrap.json()["tenant_id"] == scope.tenant_id
    units = bootstrap.json()["projection"]["authorized_units"]
    assert {row["unit_id"] for row in units} == {scope.unit_id}
    assert scope.environment.value in units[0]["environments"]
    return {CSRF_HEADER: web.cookies[CSRF_COOKIE]}


def _t22_post(web, route, body, headers):
    response = web.post("/v1/portal/cognitive/economy/" + route, json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _t22_simples_runtime(database, web):
    diagnostic = _scope(tenant="economy-t05")
    segregated = _scope(tenant="economy-t06")
    for scope in (diagnostic, segregated):
        _t12_register_issuer(database, scope)

    headers = _t22_login(database, web, diagnostic)
    body = {"unit_id": diagnostic.unit_id, "environment": diagnostic.environment.value,
            "snapshot_id": "t05-snapshot", "snapshot_version": 1,
            "rule_id": "t05-rule", "rule_version": 1}
    report = _t22_post(web, "simples-diagnostic", body, headers)
    assert report["advisory_only"] is True
    assert report["current"]["factor_gap_cents"] == 5_040_000
    assert report["scenario"]["transition_v_to_iii"] is True
    assert report == _t22_post(web, "simples-diagnostic", body, headers)

    headers = _t22_login(database, web, segregated)
    # Both tenants have the same unit ID and synthetic CNPJ; those are not authority.
    forbidden = web.post(
        "/v1/portal/cognitive/economy/simples-diagnostic", json=body, headers=headers,
    )
    assert forbidden.status_code == 422
    body = body | {"snapshot_id": "t06-snapshot", "rule_id": "t06-rule"}
    classified = _t22_post(web, "simples-segregation", body, headers)
    assert classified["status"] == "classified"
    assert sum(row["cents"] for row in classified["buckets"]) == 400
    assessed = _t22_post(web, "simples-assessment", body, headers)
    assert assessed["status"] == "estimated" and assessed["estimated_das_cents"] == 12
    assert assessed["advisory_only"] is True
    with database.economy(segregated, read_only=True) as store:
        assert not store.records("fm_economy_credit_entries")
    assert web.post(
        "/v1/portal/cognitive/economy/simples-assessment",
        json=body | {"tenant_id": diagnostic.tenant_id}, headers=headers,
    ).status_code == 400


def _certify_t10_municipal(database, runtime_web):
    from kordena_fiscal.application.opportunity_radar import ISS_FACTS, ISS_RULE, scan_benefits

    city = "3509205"
    issuer = Cnpj("12345678000195")
    month = date(2026, 11, 1)
    citation = {
        "act": "Ato de teste", "provision": "Art. 1", "review_reference": "fixture-review",
        "published_on": "2020-01-01", "valid_from": "2020-01-01", "valid_until": None,
        "source_url": "https://example.gov.br/fixture", "source_sha256": "a" * 64,
    }
    policy = {"schema_version": ISS_RULE, "modality": "exemption", "review_status": "reviewed",
              "review_reference": "fixture-review", "citation": citation}

    def no_verifier(*args):
        pytest.fail("Only the municipal snapshot exists in this test scope")

    scope = _scope(tenant="tenant-t10")
    args = dict(record_id="iss", tax_code="ISS", jurisdiction=city,
                normative_reference="Ato de teste", valid_until=None)
    with database.economy(scope) as store:
        digest = store.append_benefit(**args, version=1, valid_from=date(2020, 1, 1),
                                      content=policy)
        store.append_snapshot(record_id="facts", version=1, competence=month, issuer=issuer,
                              content={"schema_version": ISS_FACTS, "review_status": "reviewed",
                                       "municipality_ibge_code": city,
                                       "assessments": {"iss": {
                                           "criteria_verified": True, "rule_digest": digest,
                                           "iss_incidence_ibge_code": city, "modality": "exemption",
                                           "review_reference": "fixture-issuer-review",
                                           "ordinary_iss_cents": 1000, "incentivized_iss_cents": 0,
                                       }}})

    def run(scope, city):
        with database.economy(scope, read_only=True) as store:
            return scan_benefits(store, issuer.value, city, month, no_verifier,
                                 no_verifier)["opportunities"]

    assert [r["estimated_cents"] for r in run(scope, city)] == [1000]
    assert not run(_scope(tenant="tenant-t10-other"), city)
    assert not run(_scope(tenant="tenant-t10", unit="unit-b"), city)
    assert not run(scope, "3550308")
    _t12_register_issuer(database, scope, municipality=(city, "Cajamar"))
    headers = _t22_login(database, runtime_web, scope)
    body = {"unit_id": scope.unit_id, "environment": scope.environment.value,
            "competence": month.isoformat()}
    radar = _t22_post(runtime_web, "opportunity-radar", body, headers)
    assert [item["estimated_cents"] for item in radar["opportunities"]] == [1000]
    assert radar["opportunities"][0]["source"] == "municipal"
    assert radar["advisory_only"] is True and radar["issuance_authorized"] is False
    with database.economy(scope) as store:
        store.append_benefit(**args, version=2, valid_from=date(2026, 11, 15),
                             content={"schema_version": ISS_RULE, "review_status": "revoked"})
    assert not run(scope, city)
    assert not _t22_post(runtime_web, "opportunity-radar", body, headers)["opportunities"]


def _certify_t11(database):
    import json
    from pathlib import Path

    from kordena_fiscal.application.quarterly_simulation import import_quarter
    from kordena_fiscal.tax.quarterly_simulation import SCHEMA, Quarter, simulate

    bundle = json.loads((Path(__file__).parents[1] / "tax/fixtures/t11_reviewed_example.json"
                         ).read_text())
    scope = _scope(tenant=bundle["tenant"], unit=bundle["unit"])
    month = date(2026, 1, 1)
    issuer = Cnpj(bundle["issuer_cnpj"])
    facts = Quarter.model_validate(bundle["facts"])
    with database.economy(scope) as store:
        digest = import_quarter(store, issuer, 1, facts)
        assert import_quarter(store, issuer, 1, facts) == digest
        with pytest.raises(FiscalValidationError):
            import_quarter(store, issuer, 3, facts)
    with database.economy(scope, read_only=True) as store:
        row = store.unique_monthly_snapshot(issuer.value, month, SCHEMA)
        assert row["digest"] == digest
        result = simulate(month, Quarter.model_validate(row["content"]))
        assert result["lucro_real"]["irpj"] == 1057500
    for other in (_scope(tenant="other"), _scope(tenant=bundle["tenant"], unit="other")):
        with database.economy(other, read_only=True) as store:
            assert store.unique_monthly_snapshot(issuer.value, month, SCHEMA) is None


def _certify_t12(database, monkeypatch, tmp_path, runtime_web):
    import json
    from pathlib import Path

    from kordena_fiscal.application.annual_regime_comparison import PERIOD, import_annual
    from kordena_fiscal.application.quarterly_simulation import import_quarter
    from kordena_fiscal.tax.annual_regime_comparison import SCHEMA, AnnualComparison, compare

    fixture = Path(__file__).parents[1] / "tax/fixtures/t12_reviewed_annual_example.json"
    bundle = json.loads(fixture.read_text(encoding="utf-8"))
    scope = _scope(tenant=bundle["tenant"], unit=bundle["unit"])
    issuer = Cnpj(bundle["issuer_cnpj"])
    facts = AnnualComparison.model_validate(bundle["facts"])
    _t12_register_issuer(database, scope)
    web = _t12_real_web(database, scope)
    assert _t12_http(web, scope, competence="2026-02-01").json()["detail"]["code"] == (
        "UNSUPPORTED_COMPARISON_YEAR"
    )
    assert _t12_http(web, scope).json()["status"] == "insufficient_basis"
    assert _t12_http(_t12_real_web(database, scope, configured=False), scope).status_code == 503
    assert _t12_http(_t12_real_web(database, scope, role="operator"), scope).status_code == 403
    with database.economy(scope) as store:
        with pytest.raises(FiscalValidationError, match="scoped T11"):
            import_annual(store, issuer, 1, facts)
        for link, quarter in zip(
            facts.baseline_quarter_links, facts.baseline.quarters, strict=True,
        ):
            assert import_quarter(store, issuer, 1, quarter) == link.digest
        wrong = facts.model_dump()
        wrong["baseline_quarter_links"][0]["digest"] = "0" * 64
        with pytest.raises(FiscalValidationError, match="scoped T11"):
            import_annual(store, issuer, 1, AnnualComparison.model_validate(wrong))
        digest = import_annual(store, issuer, 1, facts)
        assert import_annual(store, issuer, 1, facts) == digest
        with pytest.raises(FiscalValidationError):
            import_annual(store, issuer, 3, facts)
    with monkeypatch.context() as patch:
        _t12_cli_replay(database, scope, fixture, patch, tmp_path)
    result = _t12_http(web, scope)
    assert result.status_code == 200
    assert result.json()["snapshot"]["digest"] == digest
    assert len(result.json()["registered_regime_by_month"]) == 12
    assert set(result.json()["registered_regime_by_month"].values()) == {"simples_nacional"}
    assert result.json()["source_mode"] == "linked_t11_snapshots"

    headers = _t22_login(database, runtime_web, scope)
    scope_body = {"unit_id": scope.unit_id, "environment": scope.environment.value,
                  "competence": PERIOD.isoformat()}
    quarter = _t22_post(runtime_web, "quarterly-simulation", scope_body, headers)
    assert quarter["snapshot"]["digest"] == facts.baseline_quarter_links[0].digest
    assert quarter["status"] == "simulated" and quarter["payment_authorized"] is False
    annual = _t22_post(runtime_web, "annual-regime-comparison", scope_body, headers)
    assert annual == result.json()
    review = _t22_post(
        runtime_web, "accounting-review",
        scope_body | {"target": {"kind": "annual_comparison"}}, headers,
    )
    assert review["status"] == "pending" and review["can_decide"] is False

    accountant, body, command = _t13_review_journey(database, scope)
    updated = facts.model_dump()
    updated["margin"]["quarters"][0]["real_accounting_result"] += 100000
    revised = AnnualComparison.model_validate(updated)
    with database.economy(scope) as store:
        with pytest.raises(FiscalValidationError):
            import_annual(store, issuer, 1, revised)
        latest_digest = import_annual(store, issuer, 2, revised)
        assert latest_digest != digest
    with database.economy(scope, read_only=True) as store:
        row = store.unique_monthly_snapshot(issuer.value, PERIOD, SCHEMA)
        assert row["version"] == 2
        assert row["digest"] == latest_digest
        original = store.record("fm_economy_snapshots", row["record_id"], 1)
        assert original["digest"] == digest
        result = compare(AnnualComparison.model_validate(row["content"]))
        assert result["scenarios"]["baseline"]["annual_tax_cents"]["simples_nacional"] == 1860012
        assert result["sensitivity_tax_delta_cents"]["margin"]["lucro_real"] == 96000
    stale = _t13_http(accountant, body).json()
    assert stale["status"] == "stale" and stale["latest"]["decision"] == "approved"
    assert stale["subject_digest"] != command["subject_digest"]
    assert _t13_http(accountant, body | {"command": command}).status_code == 409
    for other in (
        _scope(tenant="other", unit=bundle["unit"]),
        _scope(tenant=bundle["tenant"], unit="other"),
        _scope(tenant=bundle["tenant"], unit=bundle["unit"], host="other-host"),
        _scope(tenant=bundle["tenant"], unit=bundle["unit"],
               environment=FiscalEnvironment.PRODUCTION),
    ):
        with database.economy(other, read_only=True) as store:
            assert store.unique_monthly_snapshot(issuer.value, PERIOD, SCHEMA) is None
        with database.economy(other) as store:
            with pytest.raises(FiscalValidationError, match="scoped T11"):
                import_annual(store, issuer, 1, facts)

    # Use a second canonical issuer profile with a midyear UF change.
    changed = _scope(tenant=scope.tenant_id, unit="unit-t12-changed")
    _t12_register_issuer(database, changed, changed_uf=True)
    with database.economy(changed) as store:
        for quarter in facts.baseline.quarters:
            import_quarter(store, issuer, 1, quarter)
        import_annual(store, issuer, 1, facts)
    response = _t12_http(_t12_real_web(database, changed), changed)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "ANNUAL_COMPARISON_EVIDENCE_INVALID"
    # A newer T11 review invalidates a stale T12 comparison at read time.
    with database.economy(scope) as store:
        quarter = facts.baseline.quarters[0].model_copy(update={"review_reference": "superseded"})
        import_quarter(store, issuer, 2, quarter)
    response = _t12_http(web, scope)
    assert response.status_code == 422
    invalidated = _t13_http(accountant, body).json()
    assert invalidated["status"] == "stale" and invalidated["subject"] is None
    assert invalidated["can_decide"] is False
    assert invalidated["latest"]["decision"] == "approved"


def _t12_register_issuer(
    database, scope, *, changed_uf=False, municipality=("3550308", "Sao Paulo"),
):
    from datetime import UTC, datetime

    from kordena_fiscal.application.federal_regime_store import declare_federal_regime
    from kordena_fiscal.control_plane import (
        ControlPlaneAuditAction,
        ControlPlaneAuditEvent,
        FiscalOrganization,
        FiscalUnitRegistration,
    )
    from kordena_fiscal.domain import (
        BrazilianJurisdiction,
        CnaeCode,
        FiscalAddress,
        FiscalProfile,
        StateRegistration,
        TaxRegimeCode,
    )
    from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime

    effective = datetime(2025, 1, 1, tzinfo=UTC)
    transition = datetime(2026, 7, 1, 3, tzinfo=UTC)
    with database() as uow:
        if uow.control_plane.get_organization(scope.tenant_id) is None:
            uow.control_plane.add_organization(FiscalOrganization(
                tenant_id=scope.tenant_id, legal_name="T12 synthetic organization",
            ))
        uow.control_plane.add_unit(FiscalUnitRegistration(
            tenant_id=scope.tenant_id, unit_id=scope.unit_id,
            display_name="T12 synthetic unit",
            enabled_environments=frozenset({scope.environment}),
        ))
        # The durable Portal discovers registered units through the canonical
        # onboarding audit event, not through the account's allowed IDs alone.
        # Rehearse the same onboarding evidence as the T15 PostgreSQL fixture.
        uow.control_plane.append_audit(ControlPlaneAuditEvent(
            event_id=f"t22-onboard-{scope.tenant_id}-{scope.unit_id}",
            occurred_at=datetime.now(UTC),
            actor_id="t22-synthetic-onboarding",
            action=ControlPlaneAuditAction.UNIT_ONBOARDED,
            target_type="unit",
            target_id=scope.unit_id,
            correlation_id="t22-synthetic-onboarding",
            tenant_id=scope.tenant_id,
            unit_id=scope.unit_id,
        ))
        for uf, ibge, start, end in (
            [("SP", municipality[0], effective, transition),
             ("RJ", "3304557", transition, None)] if changed_uf
            else [("SP", municipality[0], effective, None)]
        ):
            uow.control_plane.add_profile(FiscalProfile(
                profile_id=f"t12-{scope.tenant_id}-{scope.unit_id}-{uf}", scope=scope,
                cnpj=Cnpj("12345678000195"), legal_name="T12 synthetic issuer",
                tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
                primary_cnae=CnaeCode("6201501"),
                state_registration=StateRegistration(uf, "123456789"),
                address=FiscalAddress(
                    street="Rua Sintetica", number="1", district="Centro",
                    municipality_name=municipality[1] if uf == "SP" else "Rio de Janeiro",
                    jurisdiction=BrazilianJurisdiction(uf, ibge), postal_code="01001000",
                ),
                effective_from=start, effective_to=end,
            ))
        uow.commit()
    declare_federal_regime(
        database, scope=scope, crt=TaxRegimeCode.SIMPLES_NACIONAL,
        issuer_cnpj=Cnpj("12345678000195"),
        federal_income_tax_regime=FederalIncomeTaxRegime.SIMPLES_NACIONAL,
        effective_from=effective, source_reference="synthetic-test-regime",
        actor="t12-test", idempotency_key="t12-test-regime", occurred_at=effective,
    )


def _t12_real_web(database, scope, *, role="owner", configured=True, step_up=None):
    from datetime import timedelta

    from fastapi.testclient import TestClient

    from kordena_fiscal.cognitive.accounting_review_api import build_accounting_review_runner
    from kordena_fiscal.cognitive.annual_regime_comparison_api import (
        build_annual_comparison_runner,
    )
    from kordena_fiscal.cognitive.composition import build_cognitive_router
    from kordena_fiscal.security.human_identity import (
        HumanAccount,
        HumanIdentityService,
        InMemoryHumanAccountRepository,
        InMemoryWebSessionRepository,
        PortalRole,
        ScryptPasswordHasher,
    )
    from kordena_fiscal.web import create_app

    class Reader:
        def snapshot(self, *, authority):
            return {}

        def execute(self, **kwargs):
            raise AssertionError("T12 must never execute an operation")

        def surface(self, *, surface_id, authority, unit_id=None, environment=None, **kwargs):
            if surface_id != "units":
                return ()
            with database() as uow:
                unit = uow.control_plane.get_unit(authority.tenant_id, unit_id)
            if unit is None:
                return ()
            return ({"unit_id": unit.unit_id, "tenant_id": unit.tenant_id,
                     "enabled_environments": [e.value for e in unit.enabled_environments]},)

    reader = Reader()
    password = "synthetic-t12-test-password"
    hasher = ScryptPasswordHasher()
    account = HumanAccount(
        account_id=f"t12-{role}", email=f"{role}@example.com",
        password_hash=hasher.hash(password), tenant_id=scope.tenant_id,
        role=PortalRole(role), unit_ids=frozenset({scope.unit_id}),
    )
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((account,)),
        sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
        session_ttl=timedelta(hours=8),
    )
    runner = build_annual_comparison_runner(
        reader, lambda current: database.economy(current, read_only=True), database,
    )
    router = build_cognitive_router(
        identity, reader, {"NFCORE_COGNITIVE_ENABLED": "true"},
        annual_comparison_runner=runner if configured else None,
        accounting_review_runner=build_accounting_review_runner(
            reader, database.economy, database, step_up,
        ) if configured else None,
    )
    web = TestClient(
        create_app(human_identity=identity, portal_executor=reader, cognitive_router=router),
        base_url="https://nfcore.test",
    )
    assert web.post("/v1/auth/login", json={"email": account.email, "password": password}
                    ).status_code == 200
    web.app.state.erp15_identity = identity
    return web


def _t12_http(web, scope, **changes):
    from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER

    body = {"unit_id": scope.unit_id, "environment": scope.environment.value,
            "competence": "2026-01-01"}
    return web.post("/v1/portal/cognitive/economy/annual-regime-comparison",
                    json=body | changes, headers={CSRF_HEADER: web.cookies.get(CSRF_COOKIE)})


def _t12_cli_replay(database, scope, fixture, monkeypatch, tmp_path):
    import importlib.util
    import sys
    from pathlib import Path

    path = Path(__file__).parents[2] / "scripts/nfcore_annual_regime_comparison_import.py"
    spec = importlib.util.spec_from_file_location("t12_cli", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("NFCORE_ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", database._dsn)
    monkeypatch.setattr(sys, "argv", [str(path), str(fixture), "--tenant", scope.tenant_id,
                                     "--unit", scope.unit_id])
    module.main()  # separate real PostgreSQL pool; exact version-1 replay
    monkeypatch.setenv("NFCORE_ENVIRONMENT", "production")
    with pytest.raises(SystemExit) as caught:
        module.main()
    assert caught.value.code == 2
    monkeypatch.setenv("NFCORE_ENVIRONMENT", "test")
    monkeypatch.setattr(sys, "argv", [str(path), str(fixture), "--tenant", "foreign",
                                     "--unit", scope.unit_id])
    with pytest.raises(SystemExit) as caught:
        module.main()
    assert caught.value.code == 2
    oversized = tmp_path / "oversized.json"
    oversized.write_bytes(b" " * 1048577)
    monkeypatch.setattr(sys, "argv", [str(path), str(oversized), "--tenant", scope.tenant_id,
                                     "--unit", scope.unit_id])
    with pytest.raises(SystemExit) as caught:
        module.main()
    assert caught.value.code == 2

def _t13_http(web, body, *, csrf=True):
    from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER

    return web.post(
        "/v1/portal/cognitive/economy/accounting-review", json=body,
        headers={CSRF_HEADER: web.cookies.get(CSRF_COOKIE)} if csrf else {},
    )


def _t13_review_journey(database, scope):
    from fastapi.testclient import TestClient

    from kordena_fiscal.application.accounting_review import TABLE

    body = {"unit_id": scope.unit_id, "environment": scope.environment.value,
            "competence": "2026-01-01", "target": {"kind": "annual_comparison"}}
    owner = _t12_real_web(database, scope)
    # Inject the canonical step-up verifier at its boundary. MFA issuance,
    # expiry and replay are separately exercised by test_human_mfa.py.
    fresh = False

    def step_up(session_id, instant):
        return fresh and bool(session_id) and instant.tzinfo is not None

    accountant = _t12_real_web(database, scope, role="accountant", step_up=step_up)
    anonymous = TestClient(accountant.app, base_url="https://nfcore.test")
    assert _t13_http(anonymous, body, csrf=False).status_code == 401
    assert _t13_http(accountant, body, csrf=False).status_code == 403
    assert _t13_http(accountant, body | {"unit_id": "foreign"}).status_code == 403
    assert _t13_http(accountant, body | {"tenant_id": "fake"}).status_code == 400
    assert _t13_http(_t12_real_web(database, scope, role="operator"), body).status_code == 403
    assert _t13_http(_t12_real_web(database, scope, configured=False), body).status_code == 503
    pending = _t13_http(accountant, body)
    assert pending.status_code == 200, pending.text
    preview = pending.json()
    assert preview["status"] == "pending" and preview["can_decide"]
    assert preview["subject"]["annual_tax_cents"]["simples_nacional"] == 1860012
    command = {"decision": "approved", "subject_digest": preview["subject_digest"],
               "expected_version": 0, "request_id": "review-t13-1",
               "opinion_reference": "synthetic-opinion-1", "professional_reference": "CRC-TEST",
               "rationale": "Synthetic accounting assessment; no fiscal execution."}
    assert not _t13_http(owner, body).json()["can_decide"]
    assert _t13_http(owner, body | {"command": command}).status_code == 403
    no_mfa = _t12_real_web(database, scope, role="accountant")
    assert _t13_http(no_mfa, body | {"command": command}).status_code == 503
    refused = _t13_http(accountant, body | {"command": command})
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "STEP_UP_REQUIRED"
    fresh = True
    assert _t13_http(accountant, body | {"command": command | {
        "actor_id": "forged",
    }}).status_code == 400
    assert _t13_http(accountant, body | {"command": command | {
        "subject_digest": "0" * 64,
    }}).status_code == 409
    approved = _t13_http(accountant, body | {"command": command})
    assert approved.status_code == 200, approved.text
    event = approved.json()
    assert event["status"] == "approved" and event["current_version"] == 1
    assert event["latest"]["actor_id"] == "t12-accountant"
    assert event["latest"]["previous_digest"] is None
    assert not event["issuance_authorized"] and event["realized_cents"] is None
    assert not event["professional_registration_verified"]
    assert _t13_http(accountant, body | {"command": command}).json() == event
    verify_revoked = _erp15_export(database, scope, accountant, event, step_up)
    erp06 = _erp06_t13_mirror_journey(database, scope, event)
    assert _t13_http(accountant, body | {"command": command | {
        "request_id": "conflicting-review",
    }}).status_code == 409
    revoke = command | {"decision": "revoked", "request_id": "review-t13-2", "expected_version": 1}
    revoked = _t13_http(accountant, body | {"command": revoke}).json()
    assert revoked["status"] == "revoked" and revoked["current_version"] == 2
    assert revoked["latest"]["previous_digest"] == event["latest"]["event_digest"]
    verify_revoked()
    erp06()  # Previously queued mirror must not leave after real T13 revocation.
    reject = command | {"decision": "rejected", "request_id": "review-t13-3", "expected_version": 2}
    rejected = _t13_http(accountant, body | {"command": reject}).json()
    assert rejected["status"] == "rejected" and rejected["current_version"] == 3
    again = command | {"request_id": "review-t13-4", "expected_version": 3}
    final = _t13_http(accountant, body | {"command": again}).json()
    assert final["status"] == "approved" and final["current_version"] == 4
    assert [e["event_version"] for e in final["history"]] == [4, 3, 2, 1]
    for other in (
        _scope(tenant="foreign", unit=scope.unit_id),
        _scope(tenant=scope.tenant_id, unit="foreign"),
        _scope(tenant=scope.tenant_id, unit=scope.unit_id, host="foreign-host"),
        _scope(tenant=scope.tenant_id, unit=scope.unit_id,
               environment=FiscalEnvironment.PRODUCTION),
    ):
        with database.economy(other, read_only=True) as store:
            assert store.record(TABLE, final["record_id"]) is None
    # A previously used idempotency key cannot represent a different later event.
    duplicate = command | {"decision": "revoked", "expected_version": 4}
    assert _t13_http(accountant, body | {"command": duplicate}).status_code == 409
    _t13_municipal_journey(database, scope, accountant)
    return accountant, body, again

def _t13_municipal_journey(database, scope, accountant):
    from kordena_fiscal.application.opportunity_radar import ISS_FACTS, ISS_RULE

    city = "3550308"
    issuer = Cnpj("12345678000195")
    month = date(2026, 11, 1)
    policy = {"schema_version": ISS_RULE, "modality": "exemption", "review_status": "reviewed",
              "review_reference": "synthetic-t13", "citation": {
                  "act": "Ato sintetico T13", "provision": "Art. 1",
                  "review_reference": "synthetic-t13", "published_on": "2020-01-01",
                  "valid_from": "2020-01-01", "valid_until": None,
                  "source_url": "https://example.gov.br/fixture", "source_sha256": "a" * 64,
              }}
    args = dict(record_id="t13-iss", tax_code="ISS", jurisdiction=city,
                normative_reference="Ato sintetico T13", valid_until=None)
    with database.economy(scope) as store:
        digest = store.append_benefit(**args, version=1, valid_from=date(2020, 1, 1),
                                      content=policy)
        store.append_snapshot(
            record_id="t13-iss-facts", version=1, competence=month, issuer=issuer,
            content={"schema_version": ISS_FACTS, "review_status": "reviewed",
                     "municipality_ibge_code": city, "assessments": {"t13-iss": {
                         "criteria_verified": True, "rule_digest": digest,
                         "iss_incidence_ibge_code": city, "modality": "exemption",
                         "review_reference": "synthetic-issuer-review",
                         "ordinary_iss_cents": 1000, "incentivized_iss_cents": 0,
                     }}},
        )
    body = {"unit_id": scope.unit_id, "environment": scope.environment.value,
            "competence": month.isoformat(),
            "target": {"kind": "benefit", "source": "municipal", "benefit_id": "t13-iss"}}
    preview = _t13_http(accountant, body)
    assert preview.status_code == 200, preview.text
    assert preview.json()["subject"]["estimated_cents"] == 1000
    command = {"decision": "approved", "subject_digest": preview.json()["subject_digest"],
               "expected_version": 0, "request_id": "municipal-review-1",
               "opinion_reference": "synthetic-opinion", "professional_reference": "CRC-TEST",
               "rationale": "Synthetic test only, no tax benefit granted."}
    result = _t13_http(accountant, body | {"command": command})
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "approved"
    assert result.json()["issuance_authorized"] is False
    with database.economy(scope) as store:
        store.append_benefit(**args, version=2, valid_from=date(2026, 11, 15),
                             content={"schema_version": ISS_RULE, "review_status": "revoked"})
    stale = _t13_http(accountant, body).json()
    assert stale["status"] == "stale" and stale["subject"] is None
    assert stale["can_decide"] is False
    assert _t13_http(accountant, body | {"command": command}).status_code == 422


def _erp06_t13_mirror_journey(database, scope, event):
    """Use the actual approved T13 subject, archive pin and durable mirror worker."""
    import copy
    import hashlib
    import json
    from datetime import UTC, datetime, timedelta
    from pathlib import Path

    from kordena_fiscal.application.accounting_review import ReviewTarget
    from kordena_fiscal.archive import (
        FiscalArchiveEntry,
        FiscalArchiveKind,
        RetentionPolicyMetadata,
    )
    from kordena_fiscal.contingency.outbox import FiscalOutboxStatus
    from kordena_fiscal.integrations.erp_contract import (
        ErpInstallationBinding,
        canonical_erp_json,
        erp_facts_digest,
    )
    from kordena_fiscal.integrations.erp_mirror import (
        PROJECTION_MEDIA_TYPE,
        ErpMirrorError,
        ErpMirrorGrant,
        ErpMirrorService,
        build_erp_mirror_worker,
    )
    from kordena_fiscal.integrations.erp_registry import (
        ErpConnectorRegistry,
        ErpConnectorRuntime,
        ErpInstallationSelection,
    )
    from kordena_fiscal.runtime.erp_canonical_evidence import (
        CanonicalT13MirrorAuthority,
        T13MirrorReviewLink,
        current_t13_review_proof,
    )

    now = datetime(2026, 12, 1, 12, 5, tzinfo=UTC)
    root = Path(__file__).resolve().parents[2] / "contracts" / "erp" / "v1"
    manifest = json.loads((root / "examples/connector-manifests.json").read_text())[
        "manifests"
    ][0]
    manifest["operations"].append({
        "operation_id": "mirror", "capability": "fiscal_result.mirror",
        "protocol": "in_process", "delivery_mode": "event",
        "schema_ref": "nfcore.erp-facts/v1#outbound", "record_kinds": ["fiscal_result"],
    })
    manifest_raw = canonical_erp_json(manifest)
    digest = hashlib.sha256(manifest_raw).hexdigest()
    registry = ErpConnectorRegistry(
        [(manifest_raw, digest)],
        approved_source_contracts={"erp-facts-v1": hashlib.sha256(
            (root / "schemas/erp-facts.schema.json").read_bytes(),
        ).hexdigest()},
    )
    binding = ErpInstallationBinding(
        scope, manifest["provider"], manifest["product"], manifest["product_version"],
        "erp06-t13-install", "account", "company", "branch",
    )
    selected = ErpInstallationSelection(
        binding=binding, manifest_sha256=digest,
        configuration_profile=manifest["configuration_profile"],
        configuration_reference="cfg.t13", configuration_revision=1,
        enabled_operations=frozenset({"mirror"}), active=True,
    )

    class Authority:
        grants = {}
        links = {}

        def resolve_active(self, requested_scope):
            return selected if requested_scope == scope else None

        def current(self, resolved, document_id):
            return self.grants.get(document_id)

    authority = Authority()
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)

    def reader(requested_scope):
        return database.economy(requested_scope, read_only=True)

    canonical = CanonicalT13MirrorAuthority(
        authority, lambda resolved, grant: authority.links.get(grant.document_id),
        database, reader,
    )
    service = ErpMirrorService(runtime, database, canonical)
    fixture = next(
        x for x in json.loads((root / "examples/wire-fixtures.json").read_text())["envelopes"]
        if x["record"]["kind"] == "fiscal_result"
    )

    def archive(doc, kind, raw, media_type):
        return FiscalArchiveEntry.build(
            scope=scope, document_reference=doc, kind=kind,
            content=raw, media_type=media_type, archived_at=now,
            retention=RetentionPolicyMetadata("synthetic-erp06", 1),
        )

    def evidence(entry):
        return {
            "reference": entry.entry_id, "sha256": entry.content_sha256,
            "media_type": entry.media_type, "size_bytes": len(entry.content),
        }

    def prepare(doc, received):
        wire = copy.deepcopy(fixture)
        wire["scope"] = binding.scope_claims()
        wire["source"].update(binding.source_claims())
        wire["correlation_id"] = scope.correlation_id
        wire["source"]["external_id"] = doc
        wire["delivery"]["event_id"] = doc
        facts = wire["record"]["facts"]
        facts["document_id"] = doc
        facts["result_reference"] = "result-" + doc
        link = T13MirrorReviewLink(
            doc, facts["result_reference"], date(2026, 1, 1),
            ReviewTarget(kind="annual_comparison"),
            event["latest"]["event_digest"],
        )
        proof = current_t13_review_proof(database, reader, scope, link)
        assert proof is not None
        assert json.loads(proof)["issuance_authorized"] is False
        assert json.loads(proof)["event_digest"] == event["latest"]["event_digest"]
        assert b"actor_id" not in proof and b"professional_reference" not in proof
        xml = archive(doc, FiscalArchiveKind.AUTHORIZED_XML, b"<synthetic/>", "application/xml")
        review = archive(doc, FiscalArchiveKind.OTHER, proof, "application/json")
        facts["archive_reference"] = evidence(xml)
        facts["review_reference"] = evidence(review)
        for line in facts["tax_lines"]:
            line["evidence"] = evidence(xml)
        wire["facts_sha256"] = erp_facts_digest(wire["record"])
        projection = archive(
            doc, FiscalArchiveKind.OTHER, canonical_erp_json(wire), PROJECTION_MEDIA_TYPE,
        )
        with database() as uow:
            for entry in (xml, review, projection):
                uow.archive.append(entry)
            uow.commit()
        authority.grants[doc] = ErpMirrorGrant(
            selected, "mirror", doc, facts["result_reference"],
            projection.entry_id, xml.entry_id,
            frozenset({
                "cBenef", "vICMSDeson_minor", "ibs_minor", "cbs_minor", "ibs_cbs_base_minor",
                "cst_ibs_cbs", "cClassTrib",
            }), True,
        )
        authority.links[doc] = link
        return service.enqueue(scope, binding.installation_id, "mirror", doc, now=received)

    class Transport:
        values = {}
        publish_count = 0

        def transport(self, resolved, grant):
            return self

        def read_digest(self, key):
            return self.values.get(key)

        def publish_once(self, key, payload, digest):
            assert hashlib.sha256(payload).hexdigest() == digest
            wire = json.loads(payload)
            line = wire["record"]["facts"]["tax_lines"][0]
            assert line["cBenef"] == "SP000000" and line["ibs_minor"] == 20
            self.values[key] = digest
            self.publish_count += 1

    transport = Transport()
    first = prepare("erp06-t13-approved", now)
    worker = build_erp_mirror_worker(service, database, transport, scope, lambda: now)
    outcomes = worker.run_once(now=now)
    assert len(outcomes) == 1 and outcomes[0].entry_id == first.entry.entry_id
    assert outcomes[0].status is FiscalOutboxStatus.SUCCEEDED
    assert transport.publish_count == 1
    later = now + timedelta(seconds=1)
    second = prepare("erp06-t13-before-revoke", later)

    def after_revocation():
        link = authority.links["erp06-t13-before-revoke"]
        assert current_t13_review_proof(database, reader, scope, link) is None
        with pytest.raises(ErpMirrorError):
            service.enqueue(
                scope, binding.installation_id, "mirror", link.document_id, now=later,
            )
        outcomes = build_erp_mirror_worker(
            service, database, transport, scope, lambda: later,
        ).run_once(now=later)
        assert len(outcomes) == 1 and outcomes[0].entry_id == second.entry.entry_id
        assert outcomes[0].status is FiscalOutboxStatus.DEAD_LETTER
        assert transport.publish_count == 1

    return after_revocation

def _erp15_export(database, scope, web, event, step_up):
    """Use the very same T12/T13 approval and session as the mirror journey."""
    import json

    from kordena_fiscal.application.accounting_dossier import AccountingDossierService
    from kordena_fiscal.application.accounting_export import (
        AccountingExport,
        Batch,
        MappingAuthority,
        Model,
    )
    from kordena_fiscal.integrations.accounting_export import Entry, ExportError, Layout, digest
    from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding
    from kordena_fiscal.web.human_auth import CSRF_COOKIE, SESSION_COOKIE

    period = date(2026, 1, 1)
    entries = (
        Entry("01", "2026-01-02", "001", "D", 103, "Exemplo"),
        Entry("01", "2026-01-02", "002", "C", 103, "Exemplo"),
    )
    expected = (b"01;02/01/2026;001;D;1,03;Exemplo\r\n"
                b"01;02/01/2026;002;C;1,03;Exemplo\r\n")
    layout = Layout("fortes", "test-v1", "csv", "0001", digest(expected))
    model = Model(layout, layout.fingerprint(), period, entries, expected)
    binding = ErpInstallationBinding(
        scope, "accounting", "fortes", "test-v1", "instance", "0001", "12345678000195", "1",
    )
    authority = MappingAuthority(lambda s, i: binding, ((binding, model),))
    dossiers = AccountingDossierService(database, web.app.state.erp15_identity, step_up)
    export = AccountingExport(dossiers, authority)
    batch = Batch("instance", period, entries)
    args = web.cookies.get(SESSION_COOKIE), web.cookies.get(CSRF_COOKIE), scope.unit_id, batch
    preview = export.review(*args)
    assert preview.content is None
    manifest = json.loads(preview.manifest)
    assert manifest["evidence"]["t13"] == event["latest"]["event_digest"]
    assert manifest["evidence"]["t12"] == event["subject"]["snapshot"]
    assert manifest["evidence"]["result"] == event["subject"]["result_digest"]
    assert manifest["posted"] is False and manifest["transmitted"] is False
    assert manifest["debit_cents"] == manifest["credit_cents"] == 103
    with pytest.raises(ExportError):
        export.review(*args, approve_digest="0" * 64)
    approved = export.review(*args, approve_digest=preview.approval_digest)
    assert approved.content == expected
    with pytest.raises(ExportError):
        export.review(*args, approve_digest=preview.approval_digest, returned_file=expected[:-1])
    assert export.review(
        *args, approve_digest=preview.approval_digest, returned_file=expected,
    ) == approved
    receipt = "erp16-" + preview.approval_digest
    with database.economy(scope, read_only=True) as store:
        assert store.snapshot(receipt, 1) is not None
        assert store.snapshot(receipt + "-verified", 1) is not None
        assert store.snapshot(receipt, 2) is None
    with database.economy(_scope(tenant="other", unit=scope.unit_id), read_only=True) as other:
        assert other.snapshot(receipt, 1) is None

    def verify_revoked():
        with pytest.raises(ExportError, match="T13"):
            export.review(*args, approve_digest=preview.approval_digest)
        with database.economy(scope, read_only=True) as store:
            assert store.snapshot(receipt, 1) is not None
            assert store.snapshot(receipt, 2) is None
    return verify_revoked
