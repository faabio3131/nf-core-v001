"""Bloco Comercial 1 on PostgreSQL: the plan guard runs inside the fiscal transaction."""
from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from test_cl11_commercial_activation import (  # noqa: F401 - pytest fixture
    NOW,
    _publish_growth_pricing,
    _ready_purchase,
    database,
)

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.lifecycle import FiscalStateSnapshot
from kordena_fiscal.persistence.commercial_access import CommercialAccessDenied
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.runtime.composition import build_postgres_runtime_composition


def _scope(tenant_id: str, environment: FiscalEnvironment) -> ExecutionScope:
    return ExecutionScope(host_namespace="fm-nfcore", tenant_id=tenant_id, unit_id="matriz",
                          environment=environment, correlation_id="bc1-postgres")


def _set_plan(db: PostgresFiscalDatabase, tenant_id: str, *, status: str,
              quotas: list[dict[str, object]]) -> None:
    with db.unit_of_work() as uow:
        uow.commercial_access._connection.execute(  # type: ignore[attr-defined]
            "UPDATE fm_commercial_subscriptions SET status = ?, quotas_json = ?, "
            "period_start = ?, period_end = ? WHERE tenant_id = ?",
            (status, json.dumps(quotas), "2026-09-01T00:00:00+00:00",
             "2026-12-01T00:00:00+00:00", tenant_id),
        )
        uow.commit()


def test_plan_limit_and_revocation_inside_the_fiscal_transaction(
    database: PostgresFiscalDatabase,  # noqa: F811 - fixture imported above
) -> None:
    _publish_growth_pricing(database)
    purchase = _ready_purchase(database)
    composition = build_postgres_runtime_composition(database)
    composition.commercial_activation.provision(purchase_id=purchase.purchase_id, now=NOW)
    tenant = purchase.tenant_id or ""
    _set_plan(database, tenant, status="active",
              quotas=[{"metric_id": "fiscal.documents", "limit": 1}])
    created = datetime(2026, 9, 28, 6, 0, tzinfo=UTC)

    with database.unit_of_work() as uow:
        uow.lifecycle.add(FiscalStateSnapshot.initial("bc1-doc-1", created),
                          scope=_scope(tenant, FiscalEnvironment.PRODUCTION))
        uow.commit()
    with database.unit_of_work() as uow, pytest.raises(CommercialAccessDenied) as denied:
        uow.lifecycle.add(FiscalStateSnapshot.initial("bc1-doc-2", created),
                          scope=_scope(tenant, FiscalEnvironment.PRODUCTION))
    assert denied.value.code == "COMMERCIAL_DOCUMENT_LIMIT_REACHED"
    with database.unit_of_work() as uow:
        uow.lifecycle.add(FiscalStateSnapshot.initial("bc1-doc-homolog", created),
                          scope=_scope(tenant, FiscalEnvironment.HOMOLOGATION))
        uow.commit()
        standing = uow.commercial_access.standing(tenant, at=created)
    assert standing.documents_used == 1 and standing.allowed

    _set_plan(database, tenant, status="canceled", quotas=[])
    with database.unit_of_work() as uow, pytest.raises(CommercialAccessDenied) as revoked:
        uow.lifecycle.add(FiscalStateSnapshot.initial("bc1-doc-3", created),
                          scope=_scope(tenant, FiscalEnvironment.HOMOLOGATION))
    assert revoked.value.code == "COMMERCIAL_ACCESS_REVOKED"
    # The document created while the plan was active is still there.
    with database.unit_of_work() as uow:
        assert uow.lifecycle.get("bc1-doc-1") is not None
