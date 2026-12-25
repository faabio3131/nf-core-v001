"""Append-only governed fiscal production grants and the authority built from them.

Every row is one immutable ProductionActivationRecord produced by
FiscalProductionActivationService (human PRODUCTION_APPROVED + official
homologation evidence). The latest exact-cell record wins and REVOKED is
fail-closed, exactly like the injected ProductionExecutionAuthority.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any, Protocol

from kordena_fiscal.domain import BrazilianJurisdiction, FiscalDocumentKind, FiscalValidationError
from kordena_fiscal.gateway.production_activation import (
    ProductionActivationKey,
    ProductionActivationRecord,
    ProductionActivationState,
    ProductionExecutionAuthority,
)
from kordena_fiscal.gateway.provider import ProviderOperation, ProviderRequest


class _Cursor(Protocol):
    def fetchall(self) -> list[Sequence[Any]]: ...


class GrantConnection(Protocol):
    def execute(self, query: str, params: Sequence[object] = ...) -> _Cursor: ...


_COLUMNS = (
    "tenant_id, unit_id, provider_id, document_kind, state_code, municipality_ibge_code, "
    "operation, state, approval_reference, external_evidence_id, changed_by, changed_at, "
    "correlation_id"
)


def _row(record: ProductionActivationRecord) -> tuple[object, ...]:
    key = record.key
    return (
        key.tenant_id, key.unit_id, key.provider_id, key.document_kind.value,
        key.jurisdiction.state_code, key.jurisdiction.municipality_ibge_code or "",
        key.operation.value, record.state.value, record.approval_reference,
        record.external_evidence_id, record.changed_by, record.changed_at.isoformat(),
        record.correlation_id,
    )


def _record(row: Sequence[Any]) -> ProductionActivationRecord:
    return ProductionActivationRecord(
        key=ProductionActivationKey(
            tenant_id=str(row[0]), unit_id=str(row[1]), provider_id=str(row[2]),
            document_kind=FiscalDocumentKind(str(row[3])),
            jurisdiction=BrazilianJurisdiction(str(row[4]), str(row[5]) or None),
            operation=ProviderOperation(str(row[6])),
        ),
        state=ProductionActivationState(str(row[7])),
        approval_reference=str(row[8]),
        external_evidence_id=str(row[9]),
        changed_by=str(row[10]),
        changed_at=datetime.fromisoformat(str(row[11])),
        correlation_id=str(row[12]),
    )


class FiscalProductionGrantStore:
    """Postgres store (psycopg ``%s`` placeholders); never deletes or rewrites a row."""

    def __init__(self, connection: GrantConnection) -> None:
        self._connection = connection

    def records(self, tenant_id: str | None = None) -> tuple[ProductionActivationRecord, ...]:
        query = f"SELECT {_COLUMNS} FROM fm_fiscal_production_grants"
        params: tuple[object, ...] = ()
        if tenant_id is not None:
            query += " WHERE tenant_id = %s"
            params = (tenant_id,)
        rows = self._connection.execute(query + " ORDER BY changed_at", params).fetchall()
        return tuple(_record(row) for row in rows)

    def append(self, record: ProductionActivationRecord) -> ProductionActivationRecord:
        if not isinstance(record, ProductionActivationRecord):
            raise FiscalValidationError("record must be ProductionActivationRecord")
        latest = ProductionExecutionAuthority(self.records(record.key.tenant_id))
        current = latest.latest(record.key)
        if current is not None and record.changed_at <= current.changed_at:
            raise FiscalValidationError("production grant records must move forward in time")
        self._connection.execute(
            f"INSERT INTO fm_fiscal_production_grants ({_COLUMNS}) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            _row(record),
        )
        return record


GrantStoreFactory = Callable[[], AbstractContextManager[FiscalProductionGrantStore]]


class _GrantDatabase(Protocol):
    def fiscal_production_grants(self) -> AbstractContextManager[FiscalProductionGrantStore]: ...


class BindableGrantStoreFactory:
    """Handlers are composed before the database exists; until the runtime binds
    its one database every read fails, so production stays closed."""

    def __init__(self) -> None:
        self._database: _GrantDatabase | None = None

    def bind(self, database: _GrantDatabase) -> None:
        if self._database is not None and self._database is not database:
            raise FiscalValidationError("governed production grants are bound to another database")
        self._database = database

    def __call__(self) -> AbstractContextManager[FiscalProductionGrantStore]:
        if self._database is None:
            raise FiscalValidationError("governed production grants database is not bound")
        return self._database.fiscal_production_grants()


#: Process-wide binder shared by the entrypoint handlers and the runtime app.
GOVERNED_GRANT_STORES = BindableGrantStoreFactory()


class GovernedProductionAuthority(ProductionExecutionAuthority):
    """Production authority read from the governed table on every decision.

    A grant approved or revoked while the service runs takes effect on the next
    request; there is no file to edit on the host and no restart to forget.
    Any read failure is fail-closed (no production).
    """

    def __init__(self, store_factory: GrantStoreFactory) -> None:
        super().__init__(())
        self._store_factory = store_factory

    def _current(self) -> ProductionExecutionAuthority:
        try:
            with self._store_factory() as store:
                return ProductionExecutionAuthority(store.records())
        except Exception:
            return ProductionExecutionAuthority(())

    @property
    def active_count(self) -> int:
        return self._current().active_count

    @property
    def production_activated(self) -> bool:
        return self._current().production_activated

    def released_units(self, tenant_id: str) -> frozenset[str]:
        return self._current().released_units(tenant_id)

    def latest(self, key: ProductionActivationKey) -> ProductionActivationRecord | None:
        return self._current().latest(key)

    def require_key(self, key: ProductionActivationKey) -> ProductionActivationRecord:
        return self._current().require_key(key)

    def require(self, request: ProviderRequest, *, provider_id: str) -> ProductionActivationRecord:
        return self._current().require(request, provider_id=provider_id)


__all__ = [
    "GOVERNED_GRANT_STORES",
    "BindableGrantStoreFactory",
    "FiscalProductionGrantStore",
    "GovernedProductionAuthority",
    "GrantStoreFactory",
]
