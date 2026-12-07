"""Independent historical receipt seal and fail-closed metadata integrity."""

import pytest
from test_uir_1c2b1_service_preparation_admission import HOST, PREPARE, _readiness
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b3_atomic_service_preparation import _counts, _prepare
from test_uir_1c2b3_atomic_service_preparation import atomic_world as atomic_world

from kordena_fiscal.compliance import FiscalActionCapability
from kordena_fiscal.persistence.ports import PersistenceStateError
from kordena_fiscal.runtime.atomic_service_preparation import _provenance_seal_key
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
        document_kind=first.request.document.document_kind,
        environment=scope.environment, instant=world["operation"].occurred_at,
    )
    assert current.capability_version != first.provenance.capability_version
    before = _counts(world)
    replay = _prepare(world, readiness=changed_readiness, environ={})
    assert replay.replay
    assert replay.request == first.request and replay.provenance == first.provenance
    assert _counts(world) == before
