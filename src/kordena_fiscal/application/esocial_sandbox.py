"""T28 mock-only delivery using the canonical fiscal outbox and audit worker.

Only digests and the event code enter the outbox, not employee or certificate data.
The signed XML stays with its authorized source; no external transport exists.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from hashlib import sha256

from cryptography import x509

from kordena_fiscal.application.outbox_worker import DurableFiscalOutboxWorker
from kordena_fiscal.contingency import (
    FiscalDispatchResult,
    FiscalDispatchStatus,
    FiscalOutboxEnqueueResult,
    FiscalOutboxEntry,
    FiscalOutboxService,
    FiscalRetryPolicy,
)
from kordena_fiscal.contingency.outbox import OutboxClaimSelection
from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.signing.esocial_xmldsig import verify_esocial_sandbox_xml
from kordena_fiscal.xml.esocial_schema import EVENTS, EsocialSandboxSchemas, inspect_sandbox_event

OPERATION = "esocial.sandbox.verify"
_DIGEST = re.compile(r"[0-9a-f]{64}")


def _selection(scope: ExecutionScope) -> OutboxClaimSelection:
    if not scope.host_namespace or scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise FiscalValidationError("eSocial mock queue requires scoped homologation")
    return OutboxClaimSelection(scope, frozenset({OPERATION}))


def enqueue_esocial_simulation(
    uow_factory: FiscalUnitOfWorkFactory,
    *,
    scope: ExecutionScope,
    code: str,
    signed_xml: bytes,
    employer: tuple[str, str],
    certificate: x509.Certificate,
    schemas: EsocialSandboxSchemas,
    now: datetime,
) -> FiscalOutboxEnqueueResult:
    """Verify before enqueue; a changed signed payload under the same Id conflicts.

    Employer, certificate and scope must be resolved together by the existing
    trusted composition. This function is not registered in the live worker.
    """
    _selection(scope)
    validated = verify_esocial_sandbox_xml(
        code, signed_xml, scope=scope, employer=employer,
        certificate=certificate, schemas=schemas,
    )
    root = inspect_sandbox_event(code, signed_xml, employer=employer)
    identity = sha256(root[0].get("Id", "").encode()).hexdigest()
    payload = json.dumps(
        {
            "event": code,
            "mode": "simulation_only",
            "event_identity_sha256": identity,
            "xml_sha256": validated.xml_sha256,
            "schema_package_sha256": validated.schema_package_sha256,
        },
        sort_keys=True, separators=(",", ":"),
    ).encode()
    with uow_factory() as uow:
        result = FiscalOutboxService(uow.outbox).enqueue(
            scope=scope, operation=OPERATION, deduplication_key=identity,
            payload=payload, created_at=now,
        )
        uow.commit()
        return result


class EsocialSimulationHandler:
    """Deterministic mock receipt, never a government protocol or external I/O."""

    def __init__(self, scope: ExecutionScope) -> None:
        self._selection = _selection(scope)

    def dispatch(self, entry: FiscalOutboxEntry) -> FiscalDispatchResult:
        if not self._selection.matches(entry):
            return FiscalDispatchResult(
                FiscalDispatchStatus.FATAL_FAILURE, error="ESOCIAL_SCOPE_MISMATCH",
            )
        try:
            data = json.loads(entry.payload)
            if (
                not isinstance(data, dict)
                or set(data) != {
                    "event", "mode", "event_identity_sha256", "xml_sha256",
                    "schema_package_sha256",
                }
                or not isinstance(data["event"], str)
                or data["event"] not in EVENTS
                or data["mode"] != "simulation_only"
                or data["event_identity_sha256"] != entry.deduplication_key
                or any(
                    not isinstance(data[key], str) or not _DIGEST.fullmatch(data[key])
                    for key in ("event_identity_sha256", "xml_sha256", "schema_package_sha256")
                )
            ):
                raise ValueError
        except (ValueError, UnicodeError, TypeError):
            return FiscalDispatchResult(
                FiscalDispatchStatus.FATAL_FAILURE, error="ESOCIAL_INVALID_MOCK_PAYLOAD",
            )
        return FiscalDispatchResult(
            FiscalDispatchStatus.SUCCEEDED,
            reference="simulated-esocial:" + entry.entry_id,
        )


def isolated_esocial_simulation_worker(
    uow_factory: FiscalUnitOfWorkFactory,
    *,
    scope: ExecutionScope,
    retry_policy: FiscalRetryPolicy | None = None,
) -> DurableFiscalOutboxWorker:
    """Use only with a disposable internal database; not wired to runtime."""
    return DurableFiscalOutboxWorker(
        uow_factory=uow_factory,
        handler=EsocialSimulationHandler(scope),
        retry_policy=retry_policy,
        claim_selection=_selection(scope),
    )
