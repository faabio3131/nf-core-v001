"""Bloco Comercial 1: v29 governed production grants on real PostgreSQL."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from test_cl11_commercial_activation import database  # noqa: F401 - pytest fixture

from kordena_fiscal.domain import BrazilianJurisdiction, FiscalDocumentKind
from kordena_fiscal.gateway.production_activation import (
    ProductionActivationKey,
    ProductionActivationRecord,
    ProductionActivationState,
)
from kordena_fiscal.gateway.provider import ProviderOperation
from kordena_fiscal.persistence.fiscal_production_grants import GovernedProductionAuthority
from kordena_fiscal.persistence.ports import PersistenceStateError
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase

BASE = (*range(1, 20), 22, 23, 28)


def test_schema_gate_treats_29_as_drift_unless_governed_grants_are_enabled() -> None:
    class Probe(PostgresFiscalDatabase):
        def __init__(self, applied: tuple[int, ...]) -> None:
            self._applied = applied

        def applied_migrations(self) -> tuple[int, ...]:
            return self._applied

        def _catalog_connection(self):  # type: ignore[no-untyped-def]
            raise RuntimeError("catalog reached")

    flags = {"require_mfa": False, "require_economy": False, "require_tenant_rls": False}

    def gate(applied: tuple[int, ...], enabled: bool) -> str:
        """'ledger' = refused by the migration ledger; 'catalog' = ledger accepted."""
        with pytest.raises(PersistenceStateError) as refused:
            Probe(applied).require_current_schema(
                require_fiscal_production_grants=enabled, **flags,
            )
        cause = refused.value.__cause__
        return "catalog" if isinstance(cause, RuntimeError) else "ledger"

    assert gate(BASE, False) == "catalog"
    assert gate((*BASE, 29), False) == "ledger"
    assert gate(BASE, True) == "ledger"
    assert gate((*BASE, 29), True) == "catalog"

def test_v29_round_trip_and_live_authority(database: PostgresFiscalDatabase) -> None:  # noqa: F811
    assert 29 not in database.applied_migrations()
    assert database.initialize(enable_fiscal_production_grants=True) == (29,)
    assert 29 in database.applied_migrations()
    key = ProductionActivationKey(
        tenant_id="sistem", unit_id="matriz", provider_id="nfse-nacional-producao-restrita",
        document_kind=FiscalDocumentKind.NFSE,
        jurisdiction=BrazilianJurisdiction("SP", "3550308"), operation=ProviderOperation.AUTHORIZE,
    )
    authority = GovernedProductionAuthority(database.fiscal_production_grants)
    assert authority.released_units("sistem") == frozenset()

    def record(state: ProductionActivationState, second: int) -> ProductionActivationRecord:
        return ProductionActivationRecord(
            key=key, state=state, approval_reference="GO Fabio", external_evidence_id="prot-1",
            changed_by="fm-admin", changed_at=datetime(2026, 12, 25, 12, 0, second, tzinfo=UTC),
            correlation_id="bc1",
        )

    with database.fiscal_production_grants() as store:
        store.append(record(ProductionActivationState.ACTIVE, 1))
    assert authority.released_units("sistem") == frozenset({"matriz"})
    with database.fiscal_production_grants() as store:
        with pytest.raises(Exception, match="forward in time"):
            store.append(record(ProductionActivationState.REVOKED, 1))
    with database.fiscal_production_grants() as store:
        store.append(record(ProductionActivationState.REVOKED, 2))
        assert len(store.records("sistem")) == 2
    assert authority.released_units("sistem") == frozenset()
    assert authority.production_activated is False
