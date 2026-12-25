"""Governed per-tenant fiscal production release (Bloco Comercial 1).

Replaces the operator-edited NFS-e grants file and gives NF-e/NFC-e the same
path. A cell is released only by a platform administrator with
``capability.write`` who records an explicit human decision, and only when the
official homologation evidence of that exact cell is complete. Without that
decision every cell stays in "Aguardando aprovação humana".
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from kordena_fiscal.control_plane.commercial_models import HomologationEvidenceRecord
from kordena_fiscal.control_plane.models import AdminPrincipal
from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.gateway.production_activation import (
    FiscalProductionActivationService,
    FiscalProductionApprovalError,
    HumanProductionApproval,
    OfficialHomologationProof,
    ProductionActivationKey,
    ProductionActivationRecord,
    ProductionActivationState,
    ProductionExecutionAuthority,
)
from kordena_fiscal.persistence.fiscal_production_grants import GrantStoreFactory

EvidenceLookup = Callable[[ProductionActivationKey], HomologationEvidenceRecord | None]


class FiscalProductionGrantAdministration:
    def __init__(
        self,
        store_factory: GrantStoreFactory,
        evidence_lookup: EvidenceLookup,
        *,
        activation: FiscalProductionActivationService | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._store_factory = store_factory
        self._evidence_lookup = evidence_lookup
        self._activation = activation or FiscalProductionActivationService()
        self._clock = clock or (lambda: datetime.now(UTC))

    def latest(self, tenant_id: str | None = None) -> tuple[ProductionActivationRecord, ...]:
        with self._store_factory() as store:
            return ProductionExecutionAuthority(store.records(tenant_id)).latest_records()

    def approve(
        self,
        *,
        actor: AdminPrincipal,
        key: ProductionActivationKey,
        approval_reference: str,
        correlation_id: str,
    ) -> ProductionActivationRecord:
        evidence = self._evidence_lookup(key)
        if evidence is None:
            raise FiscalProductionApprovalError(
                "official homologation evidence is not recorded for this exact cell"
            )
        proof = OfficialHomologationProof.from_record(evidence)
        approval = HumanProductionApproval(
            key=key,
            approved_by=actor.actor_id,
            approval_reference=approval_reference,
            approved_at=self._clock(),
            correlation_id=correlation_id,
        )
        record = self._activation.activate(
            actor=actor, approval=approval, proof=proof, correlation_id=correlation_id,
        )
        with self._store_factory() as store:
            current = ProductionExecutionAuthority(store.records(key.tenant_id)).latest(key)
            if current is not None and current.state is ProductionActivationState.ACTIVE:
                raise FiscalProductionApprovalError("this production cell is already released")
            return store.append(record)

    def revoke(
        self,
        *,
        actor: AdminPrincipal,
        key: ProductionActivationKey,
        correlation_id: str,
    ) -> ProductionActivationRecord:
        with self._store_factory() as store:
            current = ProductionExecutionAuthority(store.records(key.tenant_id)).latest(key)
            if current is None or current.state is not ProductionActivationState.ACTIVE:
                raise FiscalValidationError("no active production release for this exact cell")
            record = self._activation.revoke(
                actor=actor, current=current, correlation_id=correlation_id,
            )
            return store.append(record)


__all__ = ["EvidenceLookup", "FiscalProductionGrantAdministration"]
