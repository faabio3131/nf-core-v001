"""Durable ERP-06 local review worker, never a fiscal issuance handler."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Any

from kordena_fiscal.application.outbox_worker import DurableFiscalOutboxWorker
from kordena_fiscal.contingency.outbox import (
    FiscalDispatchResult,
    FiscalDispatchStatus,
    FiscalOutboxEntry,
    FiscalOutboxStatus,
    FiscalRetryPolicy,
    OutboxClaimSelection,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.events.inbox import FiscalInboxStatus
from kordena_fiscal.integrations.erp_ingress import PROCESS_OPERATION, SEMANTIC_PRODUCER
from kordena_fiscal.integrations.erp_registry import (
    ErpInstallationAuthority,
    ErpInstallationSelection,
    resolve_active_installation,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory


def _failure(code: str, *, retry: bool = False) -> FiscalDispatchResult:
    status = (
        FiscalDispatchStatus.RETRYABLE_FAILURE if retry
        else FiscalDispatchStatus.FATAL_FAILURE
    )
    return FiscalDispatchResult(status, error=code)


def _selection(
    authority: ErpInstallationAuthority, scope: ExecutionScope, facts: dict[str, Any],
    *, uow: FiscalUnitOfWork,
) -> ErpInstallationSelection | None:
    selected = resolve_active_installation(authority, scope, uow=uow)
    if (
        selected is None or not selected.active
        or selected.binding.scope.identity_partition_key != scope.identity_partition_key
        or not selected.enabled_operations
    ):
        return None
    expected = selected.binding.source_claims()
    source = facts.get("source_identity")
    if not isinstance(source, dict) or facts.get("scope") != selected.binding.scope_claims():
        return None
    # The product version is not business identity. Historical versions remain
    # reviewable, but only within the still active, exact installation.
    if any(source.get(key) != value for key, value in expected.items()
           if key != "product_version"):
        return None
    return selected


class ErpReviewHandler:
    """Move immutable imported facts to durable REVIEW_REQUIRED, not approved.

    No mutable business projection or external effect is produced. Opaque
    source versions are preserved separately, and conflicts never overwrite
    a prior version. A later governed review may select a business snapshot.
    The inbox is the durable review reference; it is not a fiscal document.
    """

    def __init__(
        self, uow_factory: FiscalUnitOfWorkFactory, authority: ErpInstallationAuthority,
        scope: ExecutionScope, clock: Callable[[], datetime],
    ) -> None:
        if scope.environment is not FiscalEnvironment.HOMOLOGATION:
            raise ValueError("ERP review worker is internal homologation only")
        self._uow_factory = uow_factory
        self._authority = authority
        self._selection = OutboxClaimSelection(scope, frozenset({PROCESS_OPERATION}))
        self._clock = clock

    def dispatch(self, job: FiscalOutboxEntry) -> FiscalDispatchResult:
        if (
            not self._selection.matches(job)
            or job.status is not FiscalOutboxStatus.IN_FLIGHT
        ):
            return _failure("ERP review claim scope or state differs")
        try:
            entry_id = job.payload.decode("ascii")
        except UnicodeError:
            return _failure("ERP review payload differs")
        if entry_id != job.deduplication_key:
            return _failure("ERP review identity differs")
        with self._uow_factory() as uow:
            current = uow.outbox.get(job.entry_id)
            if (
                current is None or current.status is not FiscalOutboxStatus.IN_FLIGHT
                or current.attempt_count != job.attempt_count
                or current.payload != job.payload
                or not self._selection.matches(current)
            ):
                return _failure("ERP review claim is stale", retry=True)
            now = self._clock()
            if now.tzinfo is None or now.utcoffset() is None:
                return _failure("ERP review clock unavailable", retry=True)
            if current.lease_until is None or current.lease_until <= now:
                return _failure("ERP review claim lease expired", retry=True)
            entry = uow.inbox.get(entry_id)
            if (
                entry is None or entry.producer != SEMANTIC_PRODUCER
                or entry.scope.identity_partition_key != job.scope.identity_partition_key
                or entry.event_type != "erp.facts.v1"
                or entry.idempotency_key != entry.event_id
            ):
                return _failure("ERP review inbox identity differs")
            try:
                facts = json.loads(entry.payload)
            except (ValueError, UnicodeError):
                return _failure("ERP review evidence is invalid")
            if not isinstance(facts, dict):
                return _failure("ERP review evidence is invalid")
            selected = _selection(self._authority, job.scope, facts, uow=uow)
            if selected is None:
                return _failure("ERP installation inactive or scope differs")
            reference = f"erp-review-required:{entry.entry_id}"
            if entry.status is FiscalInboxStatus.PROCESSED:
                if entry.outcome_reference != reference:
                    return _failure("ERP review outcome differs")
                return FiscalDispatchResult(FiscalDispatchStatus.SUCCEEDED, reference=reference)
            if entry.status is FiscalInboxStatus.REJECTED:
                return _failure("ERP inbox rejected")
            if entry.status is FiscalInboxStatus.RECEIVED:
                entry = uow.inbox.begin_processing(
                    entry.entry_id, expected_version=entry.version,
                )
            uow.inbox.mark_processed(
                entry.entry_id, expected_version=entry.version,
                processed_at=now, outcome_reference=reference,
            )
            if _selection(self._authority, job.scope, facts, uow=uow) != selected:
                return _failure("ERP installation changed during review", retry=True)
            # The inbox CAS is the idempotent local effect. If the process dies
            # before outbox finalization, the next lease observes this reference.
            uow.commit()
            return FiscalDispatchResult(FiscalDispatchStatus.SUCCEEDED, reference=reference)


def build_erp_review_worker(
    uow_factory: FiscalUnitOfWorkFactory, authority: ErpInstallationAuthority,
    scope: ExecutionScope, clock: Callable[[], datetime],
    *, retry_policy: FiscalRetryPolicy | None = None,
) -> DurableFiscalOutboxWorker:
    return DurableFiscalOutboxWorker(
        uow_factory=uow_factory,
        handler=ErpReviewHandler(uow_factory, authority, scope, clock),
        retry_policy=retry_policy,
        claim_selection=OutboxClaimSelection(scope, frozenset({PROCESS_OPERATION})),
    )
