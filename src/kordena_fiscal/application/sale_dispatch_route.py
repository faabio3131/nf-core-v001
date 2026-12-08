"""Provider route evidence for bound XML sale claims, in the existing fiscal archive."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime

from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation, ProviderBinding
from kordena_fiscal.domain import BrazilianJurisdiction, ExecutionScope, FiscalDocumentKind
from kordena_fiscal.gateway import AuthorizationRequest
from kordena_fiscal.lifecycle import IssuanceAttempt
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, PersistenceStateError

ROUTE_MEDIA_TYPE = "application/vnd.nfcore.xml-sale-dispatch-route.v1+json"


def xml_provider_jurisdiction(
    kind: FiscalDocumentKind, jurisdiction: BrazilianJurisdiction,
) -> BrazilianJurisdiction:
    # Preserve existing routing: MG and SP model 55 use state authority;
    # SP model 65 is explicitly municipality-bound.
    if jurisdiction.state_code == "SP" and kind is FiscalDocumentKind.NFCE:
        return jurisdiction
    return BrazilianJurisdiction(jurisdiction.state_code)


def resolve_locked_sale_provider(
    uow: FiscalUnitOfWork, scope: ExecutionScope, kind: FiscalDocumentKind,
    jurisdiction: BrazilianJurisdiction, operation: ConfiguredFiscalOperation,
) -> ProviderBinding:
    jurisdiction = xml_provider_jurisdiction(kind, jurisdiction)
    uow.lock_provider_binding(scope, kind, jurisdiction, operation.value)
    binding = uow.commercial.resolve_provider_binding(
        tenant_id=scope.tenant_id, unit_id=scope.unit_id, environment=scope.environment,
        document_kind=kind, jurisdiction=jurisdiction, operation=operation,
    )
    if binding is None or not binding.enabled:
        raise PersistenceStateError("Exact enabled XML sale provider unavailable")
    return binding


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _identity(
    request: AuthorizationRequest, attempt: IssuanceAttempt,
) -> dict[str, object]:
    return {
        "scope": list(request.scope.identity_material),
        "document_id": attempt.document_id,
        "request_fingerprint": request.request_fingerprint,
        "idempotency_key": attempt.key.value,
        "generation": attempt.generation,
        "access_key": request.access_key.value,
    }


def record_sale_dispatch_provider(
    uow: FiscalUnitOfWork, request: AuthorizationRequest, attempt: IssuanceAttempt,
    binding: ProviderBinding, *, registry_key: bytes | None, occurred_at: datetime,
) -> None:
    if registry_key is None:
        raise PersistenceStateError("Authenticated XML dispatch route authority unavailable")
    evidence = _identity(request, attempt) | {
        "provider_id": binding.provider_id,
        "provider_binding_id": binding.binding_id,
    }
    pin = hmac.new(registry_key, _canonical(evidence), hashlib.sha256).hexdigest()
    uow.archive.append(FiscalArchiveEntry.build(
        scope=request.scope, document_reference=attempt.document_id, kind=FiscalArchiveKind.OTHER,
        content=_canonical({"route": evidence, "pin": pin}), media_type=ROUTE_MEDIA_TYPE,
        archived_at=occurred_at, retention=RetentionPolicyMetadata("nfcore-fiscal-archive", 1),
    ))


def read_sale_dispatch_provider(
    uow: FiscalUnitOfWork, request: AuthorizationRequest, attempt: IssuanceAttempt,
    *, registry_key: bytes | None,
) -> str | None:
    """Distinguish missing historical evidence from malformed or conflicting evidence."""
    matches: list[str] = []
    expected = _identity(request, attempt)
    for entry in uow.archive.list_for_document(request.scope, attempt.document_id):
        if entry.media_type != ROUTE_MEDIA_TYPE or entry.kind is not FiscalArchiveKind.OTHER:
            continue
        try:
            envelope = json.loads(entry.content)
            route = envelope["route"]
            if not isinstance(route, dict):
                raise ValueError("invalid route")
            if route["generation"] != attempt.generation:
                continue
            if (
                registry_key is None
                or set(route) != set(expected) | {"provider_id", "provider_binding_id"}
                or any(route.get(k) != v for k, v in expected.items())
                or not isinstance(route["provider_id"], str)
                or not route["provider_id"]
                or not isinstance(route["provider_binding_id"], str)
                or not route["provider_binding_id"]
                or not isinstance(envelope["pin"], str)
                or not hmac.compare_digest(
                    envelope["pin"],
                    hmac.new(registry_key, _canonical(route), hashlib.sha256).hexdigest(),
                )
            ):
                raise ValueError("route identity or authentication differs")
            matches.append(route["provider_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PersistenceStateError("Historical XML dispatch route inconsistent") from exc
    if len(matches) > 1:
        raise PersistenceStateError("Conflicting historical XML dispatch routes")
    return matches[0] if matches else None
