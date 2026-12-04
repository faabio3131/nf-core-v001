"""Host-neutral fiscal registry on canonical SQLite/PostgreSQL fixtures."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from test_bling_canonical import mapping as _mapping
from test_bling_canonical import preparation_database as _preparation_database
from test_bling_canonical import signing_material as _signing_material
from test_sales_source_preparation import sales_setup as _sales_setup

from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalUnitId,
    FiscalValidationError,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.persistence.ports import PersistenceConflictError
from kordena_fiscal.runtime.sales_governance import GovernedRegistry

sales_setup = _sales_setup
mapping = _mapping
preparation_database = _preparation_database
signing_material = _signing_material

KEY = b"g" * 32
SERVICE = {
    "state_code": "MG", "municipality_ibge_code": "3106200",
    "municipal_service_code": "0101", "description": "Synthetic service",
    "source_normative": "urn:synthetic:service", "rule_version": 1,
    "iss_withheld": False,
}


def test_registry_host_isolation_history_and_cas(sales_setup):
    db, scope, _body, _policies, _calls, _root = sales_setup
    from dataclasses import replace

    now = datetime.now(UTC)
    expiry = now + timedelta(days=1)
    second = replace(scope, host_namespace="synthetic.other")
    native = replace(scope, host_namespace="fm-nfcore")
    with db() as uow:
        uow.bindings.add(FiscalAccountBinding(
            binding_id="second-host-binding",
            host_scope=HostScope(HostNamespace("synthetic.other"), "commercial-tenant",
                                 "commercial-unit"),
            fiscal_account_id=FiscalAccountId(scope.tenant_id),
            fiscal_unit_id=FiscalUnitId(scope.unit_id),
        ))
        uow.commit()

    def registry(uow):
        return GovernedRegistry(uow, scope, "commercial-tenant", "commercial-unit", KEY)

    args = dict(
        kind="service", external_id="external-service", expected=0, action="propose",
        data=SERVICE, actor="workload:synthetic", evidence=None, expires_at=expiry,
        now=now, command="proposal",
    )
    with db() as uow:
        draft = registry(uow).change(**args)
        uow.commit()
    assert draft["state"] == "draft"
    with db() as uow:
        reg = registry(uow)
        assert reg.change(**args) == draft
        with pytest.raises(PersistenceConflictError):
            reg.change(**(args | {"command": "another-command"}))
        uow.rollback()
    with db() as uow:
        for other in (
            GovernedRegistry(uow, second, "commercial-tenant", "commercial-unit", KEY),
            GovernedRegistry(uow, native, scope.tenant_id, scope.unit_id, KEY, native=True),
        ):
            with pytest.raises(FiscalValidationError):
                other.current("service", "external-service")
    decision = args | dict(
        action="approve", expected=1, data=None, actor="human:reviewer",
        evidence="synthetic-evidence", command="approval",
    )
    with db() as uow:
        with pytest.raises(FiscalValidationError):
            registry(uow).change(**decision)
    with db() as uow:
        approved = registry(uow).change(**decision, human=True)
        uow.commit()
    with db() as uow:
        reg = registry(uow)
        assert reg.approved("service", "external-service", 2, approved["pin"], now=now) == SERVICE
        assert approved["previous_pin"] == draft["pin"]
        with pytest.raises(PersistenceConflictError):
            reg.approved("service", "external-service", 1, draft["pin"], now=now)
        revoked = reg.change(**(decision | {
            "action": "revoke", "expected": 2, "command": "revoke",
        }), human=True)
        uow.commit()
    assert revoked["state"] == "revoked"
    with db() as uow, pytest.raises(PersistenceConflictError):
        registry(uow).approved("service", "external-service", 2, approved["pin"], now=now)
