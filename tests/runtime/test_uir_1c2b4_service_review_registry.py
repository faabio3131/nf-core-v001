"""Reusable service reviews through the existing registry command authority."""

from datetime import timedelta

import pytest
from fastapi import HTTPException
from test_uir_1c2b1_service_preparation_admission import HOST, NOW
from test_uir_1c2b1_service_preparation_admission import database as database
from test_uir_1c2b2_shared_nfse_core import KEY
from test_uir_1c2b2_shared_nfse_core import world as world

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.runtime.fiscal_registry_service import record_change
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.sales_governance import CONTRACT, GovernedRegistry


def _command(world, **overrides):
    return {
        "contract_version": CONTRACT,
        "kind": "review",
        "external_id": "new-service-review",
        "expected_version": 0,
        "action": "propose",
        "data": world["review_data"],
        "evidence": None,
        "expires_at": (NOW + timedelta(hours=1)).isoformat(),
    } | overrides


def _change(world, body, actor, key, *, human=True):
    with world["db"]() as uow:
        reg = GovernedRegistry(uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY)
        result = record_change(
            reg, body, actor=actor, key=key, human=human, now=NOW,
            pack_registry=world["packs"],
        )
        uow.commit()
        return result


def test_service_review_uses_immutable_human_decision(world, monkeypatch):
    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    draft = _change(world, _command(world), "human:proposer", "proposal")
    assert draft["state"] == "draft"
    assert draft["version"] == 1
    decision = _command(
        world, expected_version=1, action="approve", data=None, evidence="human-evidence",
    )
    with pytest.raises(HTTPException) as error:
        _change(world, decision, "workload:actor", "s2s-approve", human=False)
    assert error.value.status_code == 403
    with pytest.raises(FiscalValidationError, match="segregated"):
        _change(world, decision, "human:proposer", "self-approve")
    approved = _change(world, decision, "human:accountant", "approve")
    assert approved["state"] == "approved"
    assert approved["version"] == 2
    assert approved["pin"] != draft["pin"]


@pytest.mark.parametrize(("field", "value", "error"), [
    ("use_case_id", "undeclared-service", FiscalValidationError),
    ("issuer_profile_version", 99, PersistenceConflictError),
    ("policy_sha256", "f" * 64, PersistenceConflictError),
])
def test_invalid_review_does_not_persist(world, monkeypatch, field, value, error):
    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    facts = world["review_data"] | {field: value}
    with pytest.raises(error):
        _change(world, _command(world, data=facts), "human:proposer", "invalid-proposal")
    with world["db"]() as uow:
        reg = GovernedRegistry(uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY)
        with pytest.raises(FiscalValidationError, match="not found"):
            reg.current("review", "new-service-review")


def test_policy_change_between_proposal_and_approval_blocks(world, monkeypatch):
    monkeypatch.setenv(POLICY_ENV, str(world["root"]))
    _change(world, _command(world), "human:proposer", "proposal")
    monkeypatch.delenv(POLICY_ENV)
    with pytest.raises(FiscalValidationError, match="policy unavailable"):
        _change(
            world,
            _command(world, expected_version=1, action="approve", data=None,
                     evidence="human-evidence"),
            "human:accountant", "approve",
        )
    with world["db"]() as uow:
        reg = GovernedRegistry(uow, world["authority"].scope, HOST.tenant_id, HOST.unit_id, KEY)
        record, _ = reg.current("review", "new-service-review")
        assert record["state"] == "draft"
