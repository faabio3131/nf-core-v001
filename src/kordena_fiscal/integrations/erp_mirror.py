"""Governed fiscal mirror queue, scoped archive verification and sandbox delivery.

Only an explicitly approved, archived Core projection may leave the fiscal
boundary. No fiscal calculation, XML emission or generic network client exists
in this component.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from kordena_fiscal.application.outbox_worker import DurableFiscalOutboxWorker
from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind
from kordena_fiscal.contingency.outbox import (
    FiscalDispatchResult,
    FiscalDispatchStatus,
    FiscalOutboxEnqueueResult,
    FiscalOutboxEntry,
    FiscalOutboxService,
    FiscalOutboxStatus,
    FiscalRetryPolicy,
    OutboxClaimSelection,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ValidatedErpEnvelope,
    canonical_erp_json,
    validate_erp_fiscal_result,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ResolvedErpConnector,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory

MIRROR_OPERATION = "erp_archived_mirror_v1"
PROJECTION_MEDIA_TYPE = "application/vnd.nfcore.erp-fiscal-result.v1+json"
_TAX_FIELDS = frozenset({
    "cBenef", "vICMSDeson_minor", "ibs_minor", "cbs_minor",
    "ibs_cbs_base_minor", "cst_ibs_cbs", "cClassTrib",
})


class ErpMirrorError(ErpContractError):
    """The canonical archive, capability or destination authorization differs."""


@dataclass(frozen=True, slots=True)
class ErpMirrorGrant:
    """Server-side approval; an ERP request cannot construct this authority."""

    selection: ErpInstallationSelection
    operation_id: str
    document_id: str
    result_reference: str
    projection_entry_id: str
    result_archive_entry_id: str
    allowed_tax_fields: frozenset[str]
    allow_review_reference: bool
    review_proof_sha256: str | None = None


class ErpMirrorAuthority(Protocol):
    def current(
        self, resolved: ResolvedErpConnector, document_id: str,
    ) -> ErpMirrorGrant | None: ...


class ErpMirrorTransport(Protocol):
    """In-process sandbox transport bound to the exact authorized destination.

    A concrete destination must guarantee atomic publish-once by key/digest.
    Read returns a committed digest or None, not an optimistic acknowledgement.
    Unsupported destinations remain undeclared. No network transport is implied.
    """

    def read_digest(self, key: str) -> str | None: ...

    def publish_once(self, key: str, payload: bytes, digest: str) -> None: ...


class ErpMirrorTransportAuthority(Protocol):
    def transport(
        self, resolved: ResolvedErpConnector, grant: ErpMirrorGrant,
    ) -> ErpMirrorTransport | None: ...


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _archive(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str, entry_id: str,
) -> FiscalArchiveEntry:
    if not isinstance(entry_id, str) or not re.fullmatch(r"[a-f0-9]{64}", entry_id):
        raise ErpMirrorError("ERP mirror archive identity is invalid")
    entry = uow.archive.get(entry_id)
    if (
        entry is None or entry.entry_id != entry_id
        or entry.scope.identity_partition_key != scope.identity_partition_key
        or entry.document_reference != document_id
        or _sha(entry.content) != entry.content_sha256
    ):
        raise ErpMirrorError("ERP mirror archive is not the scoped immutable evidence")
    return entry


def _evidence(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    reference: dict[str, Any],
) -> FiscalArchiveEntry:
    entry = _archive(uow, scope, document_id, reference["reference"])
    if (
        reference["sha256"] != entry.content_sha256
        or reference["media_type"] != entry.media_type
        or reference["size_bytes"] != len(entry.content)
    ):
        raise ErpMirrorError("ERP mirror evidence metadata differs")
    return entry


def _projection(
    uow: FiscalUnitOfWork, resolved: ResolvedErpConnector, grant: ErpMirrorGrant,
) -> ValidatedErpEnvelope:
    scope = resolved.selection.binding.scope
    if (
        grant.selection != resolved.selection
        or grant.operation_id != resolved.operation.operation_id
        or not isinstance(grant.allowed_tax_fields, frozenset)
        or not grant.allowed_tax_fields.issubset(_TAX_FIELDS)
        or type(grant.allow_review_reference) is not bool
        or grant.review_proof_sha256 is not None and (
            not grant.allow_review_reference
            or not isinstance(grant.review_proof_sha256, str)
            or not re.fullmatch(r"[a-f0-9]{64}", grant.review_proof_sha256)
        )
    ):
        raise ErpMirrorError("ERP mirror grant is not the current declared capability")
    projection = _archive(uow, scope, grant.document_id, grant.projection_entry_id)
    archive = _archive(uow, scope, grant.document_id, grant.result_archive_entry_id)
    if (
        projection.kind is not FiscalArchiveKind.OTHER
        or projection.media_type != PROJECTION_MEDIA_TYPE
        or archive.entry_id == projection.entry_id
        or archive.kind not in {
            FiscalArchiveKind.AUTHORIZED_XML, FiscalArchiveKind.AUTHORIZATION_PROTOCOL,
            FiscalArchiveKind.FISCAL_EVENT, FiscalArchiveKind.PROVIDER_RESPONSE,
        }
    ):
        raise ErpMirrorError("ERP mirror requires a separate archived Core projection")
    validated = validate_erp_fiscal_result(
        projection.content, resolved.selection.binding,
        expected_document_id=grant.document_id,
        expected_result_reference=grant.result_reference,
        expected_archive_sha256=archive.content_sha256,
    )
    wire = validated.payload()
    if wire["delivery"]["mode"] != resolved.operation.delivery_mode:
        raise ErpMirrorError("ERP mirror delivery mode is undeclared")
    facts = wire["record"]["facts"]
    if _evidence(uow, scope, grant.document_id, facts["archive_reference"]) != archive:
        raise ErpMirrorError("ERP mirror archive reference differs")
    if "review_reference" in facts:
        if not grant.allow_review_reference:
            raise ErpMirrorError("ERP review reference not supported by destination contract")
        review = _evidence(uow, scope, grant.document_id, facts["review_reference"])
        if grant.review_proof_sha256 is None or review.content_sha256 != grant.review_proof_sha256:
            raise ErpMirrorError("ERP review evidence differs from the approved proof")
    elif grant.review_proof_sha256 is not None:
        raise ErpMirrorError("ERP approved review reference is missing from projection")
    for line in facts["tax_lines"]:
        if not (set(line) - {"line_id", "evidence"}).issubset(grant.allowed_tax_fields):
            raise ErpMirrorError("ERP tax mirror fields not supported by destination contract")
        _evidence(uow, scope, grant.document_id, line["evidence"])
    return validated


def _job_key(resolved: ResolvedErpConnector, grant: ErpMirrorGrant) -> str:
    return _sha(canonical_erp_json([
        *resolved.selection.binding.identity_material, grant.document_id, grant.result_reference,
        grant.operation_id,
    ]))


def _job_payload(
    resolved: ResolvedErpConnector, grant: ErpMirrorGrant, validated: ValidatedErpEnvelope,
) -> bytes:
    return canonical_erp_json({
        "installation_id": resolved.selection.binding.installation_id,
        "operation_id": grant.operation_id,
        "document_id": grant.document_id,
        "result_reference": grant.result_reference,
        "projection_entry_id": grant.projection_entry_id,
        "archive_entry_id": grant.result_archive_entry_id,
        "manifest_sha256": resolved.descriptor.manifest_sha256,
        "configuration_reference": resolved.selection.configuration_reference,
        "configuration_revision": resolved.selection.configuration_revision,
        "projection_sha256": _sha(validated.canonical_bytes),
        "allowed_tax_fields": sorted(grant.allowed_tax_fields),
        "allow_review_reference": grant.allow_review_reference,
        "review_proof_sha256": grant.review_proof_sha256,
    })


class ErpMirrorService:
    """Queue a server-selected canonical archive projection, never caller JSON."""

    def __init__(
        self, runtime: ErpConnectorRuntime, uow_factory: FiscalUnitOfWorkFactory,
        authority: ErpMirrorAuthority,
    ) -> None:
        self._runtime = runtime
        self._uow_factory = uow_factory
        self._authority = authority

    def current(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        document_id: str,
    ) -> tuple[ResolvedErpConnector, ErpMirrorGrant]:
        resolved = self._runtime.resolve_mirror(scope, installation_id, operation_id)
        grant = self._authority.current(resolved, document_id)
        if not isinstance(grant, ErpMirrorGrant) or grant.document_id != document_id:
            raise ErpMirrorError("ERP mirror has no current approved projection")
        return resolved, grant

    def approved_projection(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        document_id: str,
    ) -> tuple[
        ResolvedErpConnector, ErpMirrorGrant, ValidatedErpEnvelope, FiscalArchiveEntry,
    ]:
        """Read the same approved archive as enqueue; no delivery or state change."""
        args = (scope, installation_id, operation_id, document_id)
        resolved, grant = self.current(*args)
        with self._uow_factory() as uow:
            validated = _projection(uow, resolved, grant)
            archive = _archive(uow, scope, document_id, grant.result_archive_entry_id)
        if self.current(*args) != (resolved, grant):
            raise ErpMirrorError("ERP mirror approval changed before planning")
        return resolved, grant, validated, archive

    def enqueue(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        document_id: str, *, now: datetime,
    ) -> FiscalOutboxEnqueueResult:
        resolved, grant = self.current(scope, installation_id, operation_id, document_id)
        with self._uow_factory() as uow:
            validated = _projection(uow, resolved, grant)
            result = FiscalOutboxService(uow.outbox).enqueue(
                scope=scope, operation=MIRROR_OPERATION,
                deduplication_key=_job_key(resolved, grant),
                payload=_job_payload(resolved, grant, validated), created_at=now,
            )
            if self.current(scope, installation_id, operation_id, document_id) != (resolved, grant):
                raise ErpMirrorError("ERP mirror approval changed before enqueue")
            uow.commit()
            return result


class ErpMirrorHandler:
    """Reconcile-before-retry over explicit idempotent sandbox transport."""

    def __init__(
        self, service: ErpMirrorService, uow_factory: FiscalUnitOfWorkFactory,
        transports: ErpMirrorTransportAuthority, scope: ExecutionScope,
        clock: Callable[[], datetime],
    ) -> None:
        if scope.environment is not FiscalEnvironment.HOMOLOGATION:
            raise ErpMirrorError("ERP mirror worker requires internal homologation")
        self._service = service
        self._uow_factory = uow_factory
        self._transports = transports
        self._selection = OutboxClaimSelection(scope, frozenset({MIRROR_OPERATION}))
        self._clock = clock

    def dispatch(self, job: FiscalOutboxEntry) -> FiscalDispatchResult:
        fatal = FiscalDispatchStatus.FATAL_FAILURE
        retry = FiscalDispatchStatus.RETRYABLE_FAILURE
        if not self._selection.matches(job) or job.status is not FiscalOutboxStatus.IN_FLIGHT:
            return FiscalDispatchResult(fatal, error="ERP mirror claim differs")
        try:
            payload = json.loads(job.payload)
            request = (
                job.scope, payload["installation_id"], payload["operation_id"],
                payload["document_id"],
            )
            resolved, grant = self._service.current(*request)
            with self._uow_factory() as uow:
                current = uow.outbox.get(job.entry_id)
                if (
                    current is None or not self._selection.matches(current)
                    or current.status is not FiscalOutboxStatus.IN_FLIGHT
                    or current.attempt_count != job.attempt_count
                    or current.payload != job.payload or current.lease_until is None
                    or current.lease_until <= self._clock()
                ):
                    return FiscalDispatchResult(retry, error="ERP mirror claim expired")
                validated = _projection(uow, resolved, grant)
                if (
                    _job_key(resolved, grant) != job.deduplication_key
                    or _job_payload(resolved, grant, validated) != job.payload
                ):
                    return FiscalDispatchResult(fatal, error="ERP mirror approval changed")
            transport = self._transports.transport(resolved, grant)
            if transport is None:
                return FiscalDispatchResult(fatal, error="ERP mirror transport undeclared")
            if self._service.current(*request) != (resolved, grant):
                return FiscalDispatchResult(fatal, error="ERP mirror authorization changed")
            digest = _sha(validated.canonical_bytes)
            existing = transport.read_digest(job.deduplication_key)
            if existing is None:
                if self._service.current(*request) != (resolved, grant):
                    return FiscalDispatchResult(fatal, error="ERP mirror authorization changed")
                transport.publish_once(job.deduplication_key, validated.canonical_bytes, digest)
                existing = transport.read_digest(job.deduplication_key)
            if existing is None:
                return FiscalDispatchResult(retry, error="ERP mirror delivery unconfirmed")
            if existing != digest:
                return FiscalDispatchResult(fatal, error="ERP mirror destination conflict")
            return FiscalDispatchResult(
                FiscalDispatchStatus.SUCCEEDED, reference=f"erp-mirror:{digest}",
            )
        except (ErpContractError, KeyError, TypeError, ValueError):
            return FiscalDispatchResult(fatal, error="ERP mirror evidence or authority rejected")
        except Exception:
            # Never persist provider exception text or resend blindly after timeout.
            return FiscalDispatchResult(retry, error="ERP mirror delivery requires reconciliation")


def build_erp_mirror_worker(
    service: ErpMirrorService, uow_factory: FiscalUnitOfWorkFactory,
    transports: ErpMirrorTransportAuthority, scope: ExecutionScope,
    clock: Callable[[], datetime], *, retry_policy: FiscalRetryPolicy | None = None,
) -> DurableFiscalOutboxWorker:
    return DurableFiscalOutboxWorker(
        uow_factory=uow_factory,
        handler=ErpMirrorHandler(service, uow_factory, transports, scope, clock),
        retry_policy=retry_policy,
        claim_selection=OutboxClaimSelection(scope, frozenset({MIRROR_OPERATION})),
    )
