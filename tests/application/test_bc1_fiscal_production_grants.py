"""Bloco Comercial 1: per-tenant fiscal production release governed in the database."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from kordena_fiscal.application.fiscal_production_grants import (
    FiscalProductionGrantAdministration,
)
from kordena_fiscal.control_plane.commercial_models import HomologationEvidenceRecord
from kordena_fiscal.control_plane.models import AdminPrincipal, ControlPlanePermission
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    FiscalDocumentKind,
    FiscalDomainError,
    FiscalEnvironment,
    FiscalValidationError,
)
from kordena_fiscal.gateway.nfse_national_environment import (
    load_nfse_production_authority,
    require_national_production_grant,
)
from kordena_fiscal.gateway.production_activation import (
    ProductionActivationKey,
    ProductionActivationState,
)
from kordena_fiscal.gateway.provider import ProviderOperation
from kordena_fiscal.persistence.fiscal_production_grant_schema import (
    FISCAL_PRODUCTION_GRANTS_SCHEMA,
)
from kordena_fiscal.persistence.fiscal_production_grants import (
    BindableGrantStoreFactory,
    FiscalProductionGrantStore,
    GovernedProductionAuthority,
)

NFSE_PROVIDER = "nfse-nacional-producao-restrita"
ADMIN = AdminPrincipal(actor_id="fm-platform-admin", global_scope=True,
                       permissions=frozenset({ControlPlanePermission.CAPABILITY_WRITE}))


class _PsycopgStyle:
    """sqlite stand-in for the psycopg connection (``%s`` placeholders)."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def execute(self, query: str, params: Sequence[object] = ()) -> Any:
        return self._connection.execute(query.replace("%s", "?"), tuple(params))


class _Database:
    def __init__(self) -> None:
        self.connection = sqlite3.connect(":memory:")
        for statement in FISCAL_PRODUCTION_GRANTS_SCHEMA:
            self.connection.execute(statement)
        self.fail = False

    @contextmanager
    def fiscal_production_grants(self) -> Iterator[FiscalProductionGrantStore]:
        if self.fail:
            raise RuntimeError("database unavailable")
        yield FiscalProductionGrantStore(_PsycopgStyle(self.connection))
        self.connection.commit()


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 25, 12, tzinfo=UTC)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def _key(kind: FiscalDocumentKind = FiscalDocumentKind.NFSE, tenant: str = "sistem",
         operation: ProviderOperation = ProviderOperation.AUTHORIZE) -> ProductionActivationKey:
    nfse = kind is FiscalDocumentKind.NFSE
    return ProductionActivationKey(
        tenant_id=tenant, unit_id="matriz",
        provider_id=NFSE_PROVIDER if nfse else "sefaz-sp",
        document_kind=kind,
        jurisdiction=BrazilianJurisdiction("SP", "3550308" if nfse else None),
        operation=operation,
    )


def _evidence(key: ProductionActivationKey, *, official: bool = True) -> HomologationEvidenceRecord:
    return HomologationEvidenceRecord(
        tenant_id=key.tenant_id, unit_id=key.unit_id, environment=FiscalEnvironment.HOMOLOGATION,
        provider_id=key.provider_id, document_kind=key.document_kind,
        jurisdiction=key.jurisdiction, operation=key.operation.value,
        provider_adapter_available=True, credentials_reference_configured=True,
        signer_capability=True, csc_reference_configured=True, transport_configured=True,
        resilience_certified=True, contract_tests_certified=True, jurisdiction_mapping=True,
        operation_supported=True, requires_signer=True,
        requires_csc=key.document_kind is FiscalDocumentKind.NFCE,
        external_evidence_id="protocolo-homologacao-123" if official else None,
        external_official=official, recorded_at=datetime(2026, 12, 20, tzinfo=UTC),
    )


def _stack(evidence: dict[ProductionActivationKey, HomologationEvidenceRecord] | None = None):
    database = _Database()
    stores = BindableGrantStoreFactory()
    stores.bind(database)
    known = evidence or {}
    administration = FiscalProductionGrantAdministration(stores, known.get, clock=_Clock())
    return database, stores, administration, GovernedProductionAuthority(stores)


def test_cells_stay_locked_until_a_human_approves_with_official_evidence() -> None:
    key = _key()
    _, _, administration, authority = _stack({key: _evidence(key)})
    assert authority.production_activated is False
    assert authority.released_units("sistem") == frozenset()
    with pytest.raises(FiscalValidationError):
        require_national_production_grant(authority, tenant_id="sistem", unit_id="matriz",
                                          jurisdiction=key.jurisdiction,
                                          operation=ProviderOperation.AUTHORIZE)
    record = administration.approve(actor=ADMIN, key=key, approval_reference="GO Fabio 25/12",
                                    correlation_id="bc1")
    assert record.state is ProductionActivationState.ACTIVE
    assert record.external_evidence_id == "protocolo-homologacao-123"
    assert authority.released_units("sistem") == frozenset({"matriz"})
    require_national_production_grant(authority, tenant_id="sistem", unit_id="matriz",
                                      jurisdiction=key.jurisdiction,
                                      operation=ProviderOperation.AUTHORIZE)
    with pytest.raises(FiscalDomainError):
        administration.approve(actor=ADMIN, key=key, approval_reference="again", correlation_id="x")


def test_approval_needs_official_complete_evidence_and_capability() -> None:
    key = _key(FiscalDocumentKind.NFE)
    _, _, without, _ = _stack()
    with pytest.raises(FiscalDomainError):
        without.approve(actor=ADMIN, key=key, approval_reference="GO", correlation_id="x")
    _, _, unofficial, _ = _stack({key: _evidence(key, official=False)})
    with pytest.raises(FiscalDomainError):
        unofficial.approve(actor=ADMIN, key=key, approval_reference="GO", correlation_id="x")
    _, _, administration, authority = _stack({key: _evidence(key)})
    reader = AdminPrincipal(actor_id="reader", global_scope=True, permissions=frozenset())
    with pytest.raises(FiscalDomainError):
        administration.approve(actor=reader, key=key, approval_reference="GO", correlation_id="x")
    assert authority.production_activated is False


def test_nfe_and_nfce_get_the_same_governed_path_and_revocation_is_immediate() -> None:
    nfe, nfce = _key(FiscalDocumentKind.NFE), _key(FiscalDocumentKind.NFCE, tenant="outra")
    _, _, administration, authority = _stack({nfe: _evidence(nfe), nfce: _evidence(nfce)})
    administration.approve(actor=ADMIN, key=nfe, approval_reference="GO NF-e", correlation_id="a")
    administration.approve(actor=ADMIN, key=nfce, approval_reference="GO NFC-e", correlation_id="b")
    assert authority.require_key(nfe).key == nfe
    assert authority.released_units("outra") == frozenset({"matriz"})
    assert {r.key for r in administration.latest()} == {nfe, nfce}
    assert [r.key for r in administration.latest("outra")] == [nfce]
    revoked = administration.revoke(actor=ADMIN, key=nfe, correlation_id="c")
    assert revoked.state is ProductionActivationState.REVOKED
    with pytest.raises(FiscalDomainError):
        authority.require_key(nfe)
    assert authority.released_units("sistem") == frozenset()
    with pytest.raises(FiscalValidationError):
        administration.revoke(actor=ADMIN, key=nfe, correlation_id="d")


def test_unbound_or_failing_database_keeps_production_closed() -> None:
    key = _key()
    database, _, administration, authority = _stack({key: _evidence(key)})
    administration.approve(actor=ADMIN, key=key, approval_reference="GO", correlation_id="a")
    database.fail = True
    assert authority.production_activated is False
    with pytest.raises(FiscalDomainError):
        authority.require_key(key)
    assert GovernedProductionAuthority(BindableGrantStoreFactory()).active_count == 0
    stores = BindableGrantStoreFactory()
    stores.bind(database)
    with pytest.raises(FiscalValidationError):
        stores.bind(_Database())


def test_governed_flag_replaces_the_grants_file(tmp_path: Any) -> None:
    grants = tmp_path / "grants.json"
    grants.write_text('{"grants": []}', encoding="utf-8")
    flag = {"NFCORE_FISCAL_PRODUCTION_GRANTS_DB": "enabled"}
    assert isinstance(load_nfse_production_authority(flag), GovernedProductionAuthority)
    with pytest.raises(FiscalValidationError):
        load_nfse_production_authority({**flag, "NFCORE_NFSE_PRODUCTION_GRANTS_FILE": str(grants)})
    legacy = load_nfse_production_authority({"NFCORE_NFSE_PRODUCTION_GRANTS_FILE": str(grants)})
    assert legacy is not None and not isinstance(legacy, GovernedProductionAuthority)
