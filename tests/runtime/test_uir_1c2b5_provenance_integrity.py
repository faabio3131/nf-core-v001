"""Independent historical receipt seal and fail-closed metadata integrity."""

import pytest
from test_uir_1c2b1_service_preparation_admission import HOST, NFSE, PREPARE, _readiness
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b3_atomic_service_preparation import _counts, _prepare
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world

from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.persistence.ports import PersistenceStateError
from kordena_fiscal.persistence.sqlite_commercial import SqliteCommercialConfigurationStore
from kordena_fiscal.runtime.atomic_service_preparation import (
    _provenance_seal,
    _provenance_seal_key,
)
from kordena_fiscal.runtime.bridge_preparation_identity import service_preparation_keys


def _keys(world):
    scope = world["authority"].scope
    with world["db"]() as uow:
        binding = uow.bindings.resolve(HOST)
        assert binding is not None
    source_key, _ = service_preparation_keys(
        scope, HOST, binding.binding_id, world["operation"].operation_reference,
        "service-command",
    )
    return scope, source_key


@pytest.mark.parametrize(("field", "value"), [
    ("policy_id", "different-policy"),
    ("policy_version", 99),
    ("policy_sha256", "a" * 64),
    ("provider_id", "different-provider"),
    ("capability_version", "r9-" + "a" * 16),
    ("issuer_profile_id", "different-profile"),
    ("issuer_profile_version", 99),
])
@pytest.mark.parametrize("delete", [False, True])
def test_historical_metadata_corruption_is_rejected(atomic_world, field, value, delete):
    world = atomic_world
    _prepare(world)
    scope, key = _keys(world)
    with world["db"]() as uow:
        original = uow.commercial.configuration_receipt(scope, key)
        assert original is not None
        mutated = dict(original)
        if delete:
            del mutated[field]
        else:
            mutated[field] = value
        assert uow.commercial.replace_configuration_receipt(scope, key, original, mutated)
        uow.commit()
    before = _counts(world)
    with pytest.raises(PersistenceStateError, match="provenance seal mismatch"):
        _prepare(world, idempotency_key="tampered-retry")
    assert _counts(world) == before


def test_missing_seal_is_not_reconstructed_from_unverified_receipt(atomic_world):
    world = atomic_world
    _prepare(world)
    scope, source_key = _keys(world)
    key = _provenance_seal_key(source_key)
    with world["db"]() as uow:
        original = uow.commercial.configuration_receipt(scope, key)
        assert original is not None
        assert uow.commercial.replace_configuration_receipt(scope, key, original, {})
        uow.commit()
    before = _counts(world)
    with pytest.raises(PersistenceStateError, match="provenance seal mismatch"):
        _prepare(world, idempotency_key="missing-seal-retry")
    assert _counts(world) == before


def test_replay_preserves_original_capability_version_under_current_valid_admission(atomic_world):
    world = atomic_world
    first = _prepare(world)
    changed_readiness = _readiness(PREPARE, FiscalActionCapability.ISSUE)
    scope = world["authority"].scope
    current = changed_readiness.query(
        jurisdiction=world["profile"].address.jurisdiction,
        document_kind=NFSE,
        environment=scope.environment, instant=world["operation"].occurred_at,
    )
    assert current.capability_version != first.provenance.capability_version
    before = _counts(world)
    replay = _prepare(world, readiness=changed_readiness, environ={})
    assert replay.replay
    assert replay.request == first.request and replay.provenance == first.provenance
    assert _counts(world) == before


def _seal_row(world, scope, key):
    with world["db"]() as uow:
        return uow.commercial.configuration_command_record(scope, key)


def _ledger_snapshot(world):
    with world["db"].connection() as conn:
        return tuple(tuple(row) for row in conn.execute(
            """SELECT tenant_id, unit_id, environment, command_key, fingerprint, result_json
            FROM fm_configuration_commands
            ORDER BY tenant_id, unit_id, environment, command_key""",
        ).fetchall())


def test_tampered_seal_fingerprint_with_intact_receipt_is_denied(atomic_world):
    world = atomic_world
    _prepare(world)
    scope, source_key = _keys(world)
    key = _provenance_seal_key(source_key)
    original = _seal_row(world, scope, key)
    assert original is not None and original[1] is not None
    assert original[0] == original[1]["receipt_sha256"]
    changed = "0" * 64 if original[0] != "0" * 64 else "1" * 64
    with world["db"].connection() as conn:
        conn.execute(
            """UPDATE fm_configuration_commands SET fingerprint = ?
            WHERE tenant_id = ? AND unit_id = ? AND environment = ? AND command_key = ?""",
            (changed, scope.tenant_id, scope.unit_id, scope.environment.value, key),
        )
        conn.commit()
    assert _seal_row(world, scope, key) == (changed, original[1])
    before = _counts(world)
    ledger = _ledger_snapshot(world)
    with pytest.raises(PersistenceStateError, match="provenance reservation mismatch"):
        _prepare(world, idempotency_key="fingerprint-tampered")
    assert _counts(world) == before and _ledger_snapshot(world) == ledger


@pytest.mark.parametrize("remove_row", [True, False])
def test_absent_or_incomplete_seal_is_never_reserved_on_replay(atomic_world, remove_row):
    world = atomic_world
    _prepare(world)
    scope, source_key = _keys(world)
    key = _provenance_seal_key(source_key)
    original = _seal_row(world, scope, key)
    assert original is not None
    with world["db"].connection() as conn:
        statement = (
            "DELETE FROM fm_configuration_commands" if remove_row
            else "UPDATE fm_configuration_commands SET result_json = NULL"
        )
        conn.execute(
            statement + " WHERE tenant_id = ? AND unit_id = ?"
            " AND environment = ? AND command_key = ?",
            (scope.tenant_id, scope.unit_id, scope.environment.value, key),
        )
        conn.commit()
    assert _seal_row(world, scope, key) == (None if remove_row else (original[0], None))
    before = _counts(world)
    ledger = _ledger_snapshot(world)
    with pytest.raises(PersistenceStateError, match="provenance seal mismatch"):
        _prepare(world, idempotency_key="missing-proof-retry")
    assert _counts(world) == before and _ledger_snapshot(world) == ledger


def test_valid_capability_version_and_forged_seal_still_fail_original_fingerprint(atomic_world):
    world = atomic_world
    first = _prepare(world)
    scope, source_key = _keys(world)
    seal_key = _provenance_seal_key(source_key)
    current = _readiness(PREPARE, FiscalActionCapability.ISSUE).query(
        jurisdiction=world["profile"].address.jurisdiction,
        document_kind=NFSE,
        environment=scope.environment, instant=world["operation"].occurred_at,
    )
    assert current.capability_version != first.provenance.capability_version
    with world["db"]() as uow:
        source = uow.commercial.configuration_receipt(scope, source_key)
        seal = uow.commercial.configuration_receipt(scope, seal_key)
        assert source is not None and seal is not None
        changed = dict(source) | {"capability_version": current.capability_version}
        forged_seal = _provenance_seal(changed)
        assert forged_seal != seal
        assert uow.commercial.replace_configuration_receipt(scope, source_key, source, changed)
        assert uow.commercial.replace_configuration_receipt(scope, seal_key, seal, forged_seal)
        uow.commit()
    assert _seal_row(world, scope, seal_key) == (seal["receipt_sha256"], forged_seal)
    before = _counts(world)
    ledger = _ledger_snapshot(world)
    with pytest.raises(PersistenceStateError, match="provenance reservation mismatch"):
        _prepare(world, idempotency_key="forged-seal-retry")
    assert _counts(world) == before and _ledger_snapshot(world) == ledger


def test_legitimate_replay_never_calls_seal_reservation(atomic_world, monkeypatch):
    world = atomic_world
    first = _prepare(world)
    scope, source_key = _keys(world)
    key = _provenance_seal_key(source_key)
    reserve = SqliteCommercialConfigurationStore.reserve_configuration_command

    def guarded(store, scope, command_key, fingerprint):
        assert command_key != key, "replay must not reserve the provenance seal"
        return reserve(store, scope, command_key, fingerprint)

    monkeypatch.setattr(
        SqliteCommercialConfigurationStore, "reserve_configuration_command", guarded,
    )
    persisted = _seal_row(world, scope, key)
    before = _counts(world)
    again = _prepare(world)
    assert again.replay and again.provenance == first.provenance
    assert _counts(world) == before
    new_key = _prepare(world, idempotency_key="read-only-seal-retry")
    assert new_key.replay and new_key.provenance == first.provenance
    assert _counts(world)[1:] == before[1:]
    assert _seal_row(world, scope, key) == persisted
