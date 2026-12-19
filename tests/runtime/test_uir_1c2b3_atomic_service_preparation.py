"""1C-2b-3: real persistence, replay, rollback and intermodel source fences."""

from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi import HTTPException
from psycopg import sql
from test_uir_1c2b1_service_preparation_admission import (
    EXTENSION,
    HOST,
    NOW,
    _authenticator,
    _pack,
    _readiness,
)
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import (
    KEY,
    _approve,
    _make_world,
    _new_policy_and_review,
    _plan,
)

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.compliance import FiscalActionCapability, JurisdictionCapabilityError
from kordena_fiscal.contract_packs import (
    FM_PRODUCT_CONTRACT_PACKS,
    DeclarativeProductFiscalContractPack,
    ProductContractPackRegistry,
    ProductUseCaseDescriptor,
)
from kordena_fiscal.domain import FiscalDocumentKind, FiscalValidationError, Money, SourceReference
from kordena_fiscal.operations import FiscalOperationKind, FiscalOperationTotals
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.runtime.atomic_service_preparation import prepare_governed_service_nfse
from kordena_fiscal.runtime.bridge_preparation_identity import (
    LEGACY_SNAPSHOT_SOURCE,
    legacy_bridge_command_key,
    legacy_bridge_source_key,
    legacy_sales_source_id,
)
from kordena_fiscal.runtime.governed_service_nfse import parse_service_review
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.nfse_preparation_core import (
    NfsePreparationMaterial,
    NfseReviewedFacts,
    NfseReviewedPolicyPin,
    plan_nfse_preparation,
)
from kordena_fiscal.runtime.sales_governance import GovernedRegistry
from kordena_fiscal.runtime.sales_preparation import build_sales_preparation_handler
from kordena_fiscal.security.s2s import (
    FiscalCapability,
    WorkloadAuthenticationError,
    WorkloadAuthenticator,
)


@pytest.fixture(params=("sqlite", "postgres"))
def atomic_world(request, database, tmp_path):
    if request.param == "sqlite":
        yield _make_world(database, tmp_path)
        return
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Dedicated real PostgreSQL test DSN required")
    schema = "uir_2b3_test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        assert admin.info.dbname.endswith("_test"), "Refuse non-test database"
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        db = None
        try:
            uri = urlsplit(dsn)
            query = dict(parse_qsl(uri.query, keep_blank_values=True))
            query["options"] = f"-c search_path={schema}"
            db = PostgresFiscalDatabase(
                urlunsplit(uri._replace(query=urlencode(query, quote_via=quote))),
                min_pool_size=1, max_pool_size=8,
            )
            db.initialize()
            with database[0]() as original, db() as target:
                binding = original.bindings.resolve(HOST)
                scope = binding.to_execution_scope(
                    environment=next(iter(original.control_plane.get_unit(
                        "account", "unit",
                    ).enabled_environments)), correlation_id="setup",
                )
                target.control_plane.add_organization(
                    original.control_plane.get_organization("account"),
                )
                target.control_plane.add_unit(original.control_plane.get_unit("account", "unit"))
                target.bindings.add(binding)
                target.control_plane.add_profile(original.control_plane.resolve_profile(
                    host_namespace=HOST.namespace.value, tenant_id=scope.tenant_id,
                    unit_id=scope.unit_id, environment=scope.environment, instant=NOW,
                ))
                target.commit()
            yield _make_world((db, None), tmp_path)
        finally:
            if db is not None:
                db.close()
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def _prepare(world, **overrides):
    return prepare_governed_service_nfse(**({
        "factory": world["db"], "authorized": world["authority"], "packs": world["packs"],
        "authenticator": _authenticator(frozenset({EXTENSION})),
        "readiness": world["readiness"], "operation": world["operation"],
        "intent": world["intent"], "idempotency_key": "service-command",
        "registry_key": KEY, "now": NOW, "environ": {POLICY_ENV: str(world["root"])},
    } | overrides))


def _counts(world):
    with world["db"].connection() as conn:
        return tuple(conn.execute("SELECT count(*) FROM " + table).fetchone()[0]
                     for table in (
                         "fm_configuration_commands", "fm_nfse_dps_counters",
                         "fm_nfse_dps_reservations", "fm_fiscal_lifecycle",
                         "fm_idempotency_attempts", "fm_fiscal_archive",
                     ))


def test_atomic_success_replay_and_policy_rotation(atomic_world):
    world = atomic_world
    before = _counts(world)
    first = _prepare(world)
    assert not first.replay
    assert first.request.document.dps_number == 1
    assert first.request.document.totals.iss_amount == Money(Decimal("4.41"))
    assert first.lifecycle.state.value == "ready_to_transmit"
    persisted = _counts(world)
    assert tuple(b - a for a, b in zip(before[1:], persisted[1:], strict=True)) == (1, 1, 1, 1, 2)
    again = _prepare(world)
    assert again.replay and again.request == first.request
    assert _counts(world) == persisted
    # Historic replay never consults a current policy or service approval.
    third = _prepare(world, idempotency_key="response-lost-retry", environ={})
    assert third.replay and third.request == first.request
    assert _counts(world)[1:] == persisted[1:]
    with pytest.raises(PersistenceConflictError, match="policy pin changed or unavailable"):
        _prepare(world, operation=replace(
            world["operation"], operation_reference=SourceReference("billing-charge", "new"),
        ), idempotency_key="new", environ={})
    assert _counts(world)[1:] == persisted[1:]


def test_fact_conflict_and_command_reuse_rollback(atomic_world):
    world = atomic_world
    _prepare(world)
    before = _counts(world)
    amount = Money(Decimal("148.00"))
    with pytest.raises(PersistenceConflictError):
        _prepare(world, operation=replace(
            world["operation"], totals=FiscalOperationTotals.from_net_amount(amount),
        ), intent=replace(world["intent"], gross_amount=amount), idempotency_key="new-key")
    assert _counts(world) == before
    with pytest.raises(PersistenceConflictError):
        _prepare(world, operation=replace(
            world["operation"], operation_reference=SourceReference("billing-charge", "other"),
        ))
    assert _counts(world) == before


def test_equivalent_money_and_transport_correlation_replay(atomic_world):
    world = atomic_world
    first = _prepare(world)
    scope = replace(world["authority"].scope, correlation_id="new-http-correlation")
    authority = replace(world["authority"], scope=scope, correlation_id=scope.correlation_id)
    amount = Money(Decimal("147.000"))
    result = _prepare(
        world, authorized=authority, operation=replace(
            world["operation"], scope=scope, totals=FiscalOperationTotals.from_net_amount(amount),
        ), intent=replace(world["intent"], gross_amount=amount), idempotency_key="equivalent",
    )
    assert result.replay
    assert result.request.document.document_id == first.request.document.document_id
    assert result.request.document.dps_number == first.request.document.dps_number


def test_rollback_after_number_archive_and_lifecycle(atomic_world, monkeypatch):
    world = atomic_world
    original = FiscalApplicationService._prepare_nfse_authorization_in_uow
    before = _counts(world)

    def interrupted(app, *args, **kwargs):
        staged = original(app, *args, **kwargs)
        assert staged.request.document.dps_number == 1
        raise RuntimeError("synthetic failure after canonical persistence")

    with monkeypatch.context() as patch:
        patch.setattr(FiscalApplicationService, "_prepare_nfse_authorization_in_uow", interrupted)
        with pytest.raises(RuntimeError, match="after canonical persistence"):
            _prepare(world)
    assert _counts(world) == before
    assert _prepare(world).request.document.dps_number == 1


def test_concurrent_different_keys_same_source(atomic_world):
    world = atomic_world
    barrier = Barrier(2)

    def run(index):
        barrier.wait(timeout=10)
        return _prepare(world, idempotency_key=f"concurrent-{index}")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = tuple(pool.map(run, range(2)))
    assert {r.replay for r in results} == {False, True}
    assert len({r.request.document.document_id for r in results}) == 1
    assert {r.request.document.dps_number for r in results} == {1}
    assert _counts(world)[1:5] == (1, 1, 1, 1)


def test_current_credential_and_readiness_required_even_for_replay(atomic_world):
    world = atomic_world
    _prepare(world)
    before = _counts(world)
    with pytest.raises(WorkloadAuthenticationError):
        _prepare(world, authenticator=WorkloadAuthenticator(()))
    with pytest.raises(WorkloadAuthenticationError):
        _prepare(world, now=NOW + timedelta(hours=2))
    with pytest.raises(JurisdictionCapabilityError):
        _prepare(world, readiness=_readiness(empty=True))
    assert _counts(world) == before


def test_legacy_keys_unchanged_and_both_directions_fenced(atomic_world):
    world = atomic_world
    scope = world["authority"].scope
    snapshot = "a" * 64
    legacy_id = hashlib.sha256(json.dumps(
        ["nfcore.sales-preparation/v1", HOST.tenant_id, HOST.unit_id, snapshot],
        sort_keys=True, separators=(",", ":"),
    ).encode()).hexdigest()
    assert legacy_sales_source_id(HOST, snapshot) == legacy_id
    source_key = "bridge-sale-source:" + hashlib.sha256(
        json.dumps([*scope.identity_material, legacy_id]).encode(),
    ).hexdigest()
    assert legacy_bridge_source_key(scope, legacy_id) == source_key
    assert legacy_bridge_command_key("old-command") == "bridge-sale-command:" + hashlib.sha256(
        b"old-command",
    ).hexdigest()
    # Historical sale receipt remains byte-for-byte unchanged.
    with world["db"]() as uow:
        uow.commercial.reserve_configuration_command(scope, source_key, "legacy-fingerprint")
        uow.commercial.complete_configuration_command(
            scope, source_key, {"document_id": "old-sale"},
        )
        uow.commit()
    before = _counts(world)
    operation = replace(world["operation"], operation_reference=SourceReference(
        LEGACY_SNAPSHOT_SOURCE, snapshot,
    ))
    with pytest.raises(PersistenceConflictError):
        _prepare(world, operation=operation)
    assert _counts(world) == before
    other_snapshot = "b" * 64
    result = _prepare(world, operation=replace(
        operation, operation_reference=SourceReference(LEGACY_SNAPSHOT_SOURCE, other_snapshot),
    ))
    service_alias = legacy_bridge_source_key(
        scope, legacy_sales_source_id(HOST, other_snapshot),
    )
    persisted = _counts(world)
    with world["db"]() as uow:
        receipt = uow.commercial.configuration_receipt(scope, service_alias)
        assert receipt is not None
        assert receipt["document_id"] == result.request.document.document_id
        assert receipt["request_fingerprint"] == result.request.request_fingerprint
        treatment = result.request.document.national_tax_treatment
        assert receipt["policy_sha256"] == treatment.policy_sha256
        assert receipt["service"]["pin"] == world["intent"].service.pin
        assert receipt["review"]["pin"] == world["intent"].review.pin
        assert uow.commercial.configuration_receipt(scope, source_key) == {
            "document_id": "old-sale",
        }
        with pytest.raises(PersistenceConflictError):
            uow.commercial.reserve_configuration_command(scope, service_alias, "legacy-sale")
    assert _counts(world) == persisted
    with pytest.raises(FiscalValidationError, match="explicit snapshot identity"):
        _prepare(world, operation=replace(
            operation, operation_reference=SourceReference("nfcore-bridge-sale", legacy_id),
        ), idempotency_key="unmapped")
    assert _counts(world) == persisted


def test_read_only_planning_does_not_reserve_before_atomic_executor(atomic_world):
    world = atomic_world
    before = _counts(world)
    plan = _plan(world)
    assert plan.document.dps_number is None
    assert _counts(world) == before
    assert _prepare(world).request.document.dps_number == 1


def _sale_and_service_pack():
    """Declare synthetic preparation cases without changing the service-only base pack."""
    pack = _pack()
    return DeclarativeProductFiscalContractPack(replace(
        pack.descriptor,
        bridge_extensions=pack.descriptor.bridge_extensions | {FiscalCapability.SALE_PREPARE.value},
        use_cases=pack.descriptor.use_cases + tuple(
            ProductUseCaseDescriptor(
                use_case_id=kind.value + "-sale",
                operation_kinds=frozenset({FiscalOperationKind.SALE}),
                document_kinds=frozenset({kind}),
                fiscal_actions=frozenset({FiscalActionCapability.PREPARE}),
            )
            for kind in (FiscalDocumentKind.NFE, FiscalDocumentKind.NFCE)
        ),
    ))


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
@pytest.mark.parametrize("case_count", [0, 2])
def test_raw_origin_requires_unambiguous_sale_use_case(atomic_world, kind, case_count):
    from kordena_fiscal.runtime.raw_sale_origin import build_raw_sale_origin

    world = atomic_world
    scope = world["authority"].scope
    document_kind = FiscalDocumentKind(kind)
    pack = _sale_and_service_pack().descriptor
    matching = tuple(
        case for case in pack.use_cases
        if FiscalOperationKind.SALE in case.operation_kinds
        and document_kind in case.document_kinds
    )
    assert len(matching) == 1
    cases = (
        tuple(case for case in pack.use_cases if case not in matching)
        if case_count == 0 else
        pack.use_cases + (replace(matching[0], use_case_id="ambiguous-" + kind),)
    )
    pack = replace(pack, use_cases=cases)
    source = {
        "tenant_id": HOST.tenant_id, "unit_id": HOST.unit_id, "snapshot_id": "c" * 64,
        "fingerprint": "d" * 64, "amount_minor": 14700, "currency": "BRL",
    }
    before = _counts(world)
    with world["db"]() as uow:
        with pytest.raises(FiscalValidationError, match="Explicit raw sale use case required"):
            build_raw_sale_origin(
                uow, scope, document_kind, source, "e" * 64,
                legacy_sales_source_id(HOST, source["snapshot_id"]), "f" * 64, pack,
            )
    assert _counts(world) == before


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_real_legacy_handler_cannot_prepare_after_service(atomic_world, kind):
    world = atomic_world
    snapshot = "c" * 64
    operation = replace(world["operation"], operation_reference=SourceReference(
        LEGACY_SNAPSHOT_SOURCE, snapshot,
    ))
    _prepare(world, operation=operation)
    before = _counts(world)
    pack = _sale_and_service_pack()
    handler = build_sales_preparation_handler(
        world["db"], pack_registry=ProductContractPackRegistry((*FM_PRODUCT_CONTRACT_PACKS, pack)),
    )
    payload = {
        "contract_version": "nfcore.sales-preparation/v1",
        "source": {
            "tenant_id": HOST.tenant_id, "unit_id": HOST.unit_id, "snapshot_id": snapshot,
            "fingerprint": "d" * 64, "amount_minor": 14700, "currency": "BRL",
        },
        "document_kind": kind, "issued_at": NOW.isoformat(),
        "jurisdiction": {"state_code": "SP", "municipality_ibge_code": "3550308"},
        "policy_sha256": "e" * 64, "recipient": {}, "items": [],
        "payments": [{"method": "pix", "amount": "147.00"}], "change_amount": "0.00",
    }
    with pytest.raises(HTTPException) as error:
        handler(world["authority"].scope, payload, "legacy-new-command")
    assert error.value.status_code == 409
    assert error.value.detail == {"code": "NATIVE_SALE_CONTENT_CONFLICT"}
    assert _counts(world) == before


def test_legacy_source_race_has_only_one_committed_winner(atomic_world):
    world = atomic_world
    scope = world["authority"].scope
    snapshot = "f" * 64
    source_key = legacy_bridge_source_key(scope, legacy_sales_source_id(HOST, snapshot))
    operation = replace(world["operation"], operation_reference=SourceReference(
        LEGACY_SNAPSHOT_SOURCE, snapshot,
    ))
    barrier = Barrier(2)

    def service():
        barrier.wait(timeout=10)
        try:
            return _prepare(world, operation=operation).request.document.document_id
        except PersistenceConflictError:
            return None

    def legacy():
        barrier.wait(timeout=10)
        try:
            with world["db"]() as uow:
                uow.commercial.reserve_configuration_command(scope, source_key, "legacy-sale")
                uow.commercial.complete_configuration_command(
                    scope, source_key, {"document_id": "legacy-winner"},
                )
                uow.commit()
            return "legacy-winner"
        except PersistenceConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = (pool.submit(service), pool.submit(legacy))
        results = tuple(f.result(timeout=20) for f in futures)
    winners = [result for result in results if result is not None]
    assert len(winners) == 1
    with world["db"]() as uow:
        receipt = uow.commercial.configuration_receipt(scope, source_key)
        assert receipt is not None and receipt["document_id"] == winners[0]
    fiscal_count = int(winners[0] != "legacy-winner")
    assert _counts(world)[1:5] == (fiscal_count,) * 4


@pytest.mark.parametrize("change,match", [
    ("rate-missing", "outside reviewed ordinary"),
    ("special", "outside reviewed ordinary"),
    ("expired", "policy unavailable or invalid"),
    ("ambiguous", "policy unavailable or invalid"),
    ("benefit", "outside reviewed ordinary"),
    ("deduction", "outside reviewed ordinary"),
    ("immune", "outside reviewed ordinary"),
    ("export", "outside reviewed ordinary"),
    ("non-incidence", "outside reviewed ordinary"),
])
def test_atomic_policy_rejection_exact_reason_and_no_mutation(database, tmp_path, change, match):
    world = _make_world(database, tmp_path)
    intent = _new_policy_and_review(world, change)
    before = _counts(world)
    with pytest.raises(FiscalValidationError, match=match):
        _prepare(world, intent=intent)
    assert _counts(world) == before


@pytest.mark.parametrize("amount", [Decimal("sNaN"), Decimal("NaN"), Decimal("Infinity")])
def test_nonfinite_reviewed_deduction_rejected_before_decimal_comparison(
    database, tmp_path, amount,
):
    world = _make_world(database, tmp_path)
    plan = _plan(world)
    doc = plan.document
    line = doc.services[0]
    policy = plan.policy
    assert policy is not None
    material = NfsePreparationMaterial(
        scope=doc.scope, issuer=doc.issuer, document_id=doc.document_id, source=doc.source,
        issued_at=doc.issued_at, competence_date=doc.competence_date,
        taker=doc.service_taker, taker_reference=doc.service_taker_reference,
        facts=NfseReviewedFacts(
            service_jurisdiction=doc.service_jurisdiction,
            national_taxation_code=line.national_taxation_code,
            municipal_service_code=line.municipal_service_code, description=line.description,
            gross_amount=line.gross_amount.amount, deduction_amount=amount,
            iss_amount=None, iss_withheld=line.iss_withheld,
            source_normative=line.source_normative, rule_version=line.rule_version,
        ),
    )
    before = _counts(world)
    with pytest.raises(FiscalValidationError, match="outside reviewed ordinary"):
        plan_nfse_preparation(
            FiscalApplicationService(world["db"]), material, now=NOW,
            required_policy=NfseReviewedPolicyPin(policy.policy_id, policy.version, policy.digest),
            environ={POLICY_ENV: str(world["root"])},
        )
    assert _counts(world) == before


def test_current_v2_review_cannot_authorize_historical_v1_competence(database, tmp_path):
    world = _make_world(database, tmp_path)
    old = world["profile"]
    new = replace(old, version=old.version + 1, effective_from=NOW - timedelta(hours=1))
    with world["db"]() as uow:
        uow.control_plane.supersede_profile(old, new)
        registry = GovernedRegistry(
            uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY,
        )
        review = _approve(
            registry, "review", "v2-review", world["review_data"] | {
                "issuer_profile_version": new.version,
            }, parse_service_review,
        )
        uow.commit()
    before = _counts(world)
    with pytest.raises(
        PersistenceConflictError, match="Competence requires a distinct fiscal review",
    ):
        _prepare(
            world, operation=replace(world["operation"], occurred_at=NOW - timedelta(hours=2)),
            intent=replace(world["intent"], review=review),
        )
    assert _counts(world) == before
