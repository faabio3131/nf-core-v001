"""Cross-model and human-revocation serialization using real database fixtures."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Barrier, Event

import pytest
import test_uir_1c2b1_service_preparation_admission as admission
import test_uir_1c2b2_shared_nfse_core as shared
import test_uir_1c2b3_atomic_service_preparation as atomic
from fastapi import HTTPException
from test_bling_canonical import mapping as mapping
from test_bling_canonical import preparation_database as preparation_database
from test_bling_canonical import signing_material as signing_material
from test_native_sale import _make_sale_setup
from test_uir_1c2b1_service_preparation_admission import HOST
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY
from test_uir_1c2b3_atomic_service_preparation import _counts, _prepare
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world

from kordena_fiscal.contract_packs import (
    FM_PRODUCT_CONTRACT_PACKS,
    DeclarativeProductFiscalContractPack,
    ProductContractPackRegistry,
)
from kordena_fiscal.domain import FiscalAccountBinding, FiscalAccountId, FiscalUnitId
from kordena_fiscal.domain import Money, SourceReference
from kordena_fiscal.operations import FiscalOperationTotals
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.runtime.bridge_preparation_identity import (
    LEGACY_SNAPSHOT_SOURCE,
    legacy_bridge_source_key,
    legacy_sales_source_id,
)
from kordena_fiscal.runtime.sales_governance import GovernedRegistry
from kordena_fiscal.runtime.sales_preparation import build_sales_preparation_handler
from kordena_fiscal.security.s2s import FiscalCapability


def test_real_legacy_sale_and_service_contend_for_same_source(
    preparation_database, mapping, signing_material, tmp_path, monkeypatch,
):
    now = datetime.now(UTC)
    for module in (admission, shared, atomic):
        monkeypatch.setattr(module, "NOW", now)
    db, _, sale, policies, signing_calls, _ = _make_sale_setup(
        preparation_database, mapping, signing_material, tmp_path, monkeypatch,
        state="SP", host_namespace=HOST.namespace.value,
    )
    with db() as uow:
        uow.bindings.add(FiscalAccountBinding(
            binding_id="uir-synthetic-binding", host_scope=HOST,
            fiscal_account_id=FiscalAccountId("tenant"), fiscal_unit_id=FiscalUnitId("unit"),
        ))
        uow.commit()
    service_path = tmp_path / "service"
    service_path.mkdir()
    world = shared._make_world((db, None), service_path)
    scope = world["authority"].scope
    pack = admission._pack()
    pack = DeclarativeProductFiscalContractPack(replace(
        pack.descriptor,
        bridge_extensions=pack.descriptor.bridge_extensions | {
            FiscalCapability.SALE_PREPARE.value,
        },
    ))
    packs = ProductContractPackRegistry((*FM_PRODUCT_CONTRACT_PACKS, pack))
    handler = build_sales_preparation_handler(db, pack_registry=packs)
    snapshot = "a" * 64

    def payload(source):
        return {
            "contract_version": "nfcore.sales-preparation/v1",
            "source": {
                "tenant_id": HOST.tenant_id, "unit_id": HOST.unit_id,
                "snapshot_id": source, "fingerprint": "b" * 64,
                "amount_minor": 1000, "currency": "BRL",
            },
            "document_kind": "nfce", "issued_at": sale["issued_at"],
            "jurisdiction": {"state_code": "SP", "municipality_ibge_code": "3550308"},
            "policy_sha256": policies["nfce"], "recipient": None, "items": sale["items"],
            "payments": [{"method": "pix", "amount": "10.00"}], "change_amount": "0.00",
        }

    # Positive control: a valid legacy preparation, not merely a conflicting reservation.
    control = handler(scope, payload("c" * 64), "legacy-control")
    assert control["status"] == "ready_to_transmit" and not control["transmitted"]
    amount = Money(Decimal("10.00"))
    operation = replace(
        world["operation"],
        operation_reference=SourceReference(LEGACY_SNAPSHOT_SOURCE, snapshot),
        totals=FiscalOperationTotals.from_net_amount(amount),
    )
    intent = replace(world["intent"], gross_amount=amount)
    before = _counts(world)
    barrier = Barrier(2)

    def service():
        barrier.wait(timeout=15)
        try:
            return _prepare(
                world, operation=operation, intent=intent, idempotency_key="race-service",
            ).request.document.document_id
        except PersistenceConflictError:
            return None

    def legacy():
        barrier.wait(timeout=15)
        try:
            result = handler(scope, payload(snapshot), "race-legacy")
            assert result["transmitted"] is False
            return result["document_id"]
        except HTTPException as error:
            assert error.status_code == 409
            assert error.detail == {"code": "NATIVE_SALE_CONTENT_CONFLICT"}
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = pool.submit(service), pool.submit(legacy)
        service_id, sale_id = (f.result(timeout=45) for f in futures)
    assert (service_id is None) != (sale_id is None)
    winner = service_id or sale_id
    alias = legacy_bridge_source_key(scope, legacy_sales_source_id(HOST, snapshot))
    with db() as uow:
        receipt = uow.commercial.configuration_receipt(scope, alias)
        assert receipt is not None and receipt["document_id"] == winner
    after = _counts(world)
    assert after[3] - before[3] == after[4] - before[4] == 1
    assert after[2] - before[2] == int(service_id is not None)
    assert 1 <= len(signing_calls) <= 2


@pytest.mark.parametrize("first", ["prepare", "revoke"])
def test_review_revocation_and_preparation_are_serialized(atomic_world, monkeypatch, first):
    world = atomic_world
    scope = world["authority"].scope
    ref = world["intent"].review
    locked = Event()
    release = Event()
    started = Event()
    original = GovernedRegistry.approved

    def approved(reg, kind, external_id, expected, pin, *, now, lock=False):
        value = original(reg, kind, external_id, expected, pin, now=now, lock=lock)
        if first == "prepare" and kind == "review" and lock:
            locked.set()
            assert release.wait(20)
        return value

    monkeypatch.setattr(GovernedRegistry, "approved", approved)

    def prepare():
        if first == "revoke":
            started.set()
        try:
            return _prepare(world)
        except PersistenceConflictError:
            return None

    def revoke():
        if first == "prepare":
            started.set()
        with world["db"]() as uow:
            reg = GovernedRegistry(uow, scope, HOST.tenant_id, HOST.unit_id, KEY)
            result = reg.change(
                kind="review", external_id=ref.external_id, expected=ref.version,
                action="revoke", data=None, actor="synthetic-reviewer",
                evidence="synthetic-revocation", expires_at=atomic.NOW + timedelta(hours=1),
                now=atomic.NOW, command="concurrent-revocation", human=True,
            )
            if first == "revoke":
                locked.set()
                assert release.wait(20)
            uow.commit()
            return result

    before = _counts(world)
    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(prepare if first == "prepare" else revoke)
        try:
            assert locked.wait(20)
            two = pool.submit(revoke if first == "prepare" else prepare)
            assert started.wait(10)
        finally:
            release.set()
        result_one, result_two = one.result(timeout=45), two.result(timeout=45)
    prepared, revoked = (
        (result_one, result_two) if first == "prepare" else (result_two, result_one)
    )
    assert revoked["state"] == "revoked"
    assert (prepared is not None) == (first == "prepare")
    after = _counts(world)
    assert after[2] - before[2] == int(prepared is not None)
    assert after[3] - before[3] == int(prepared is not None)
    with pytest.raises(PersistenceConflictError):
        _prepare(world, operation=replace(
            world["operation"], operation_reference=SourceReference("billing-charge", "revoked"),
        ), idempotency_key="after-revocation")
    assert _counts(world) == after
