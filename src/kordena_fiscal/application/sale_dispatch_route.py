"""Provider route evidence for bound XML sale claims, in the existing fiscal archive."""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime

from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation, ProviderBinding
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalValidationError,
)
from kordena_fiscal.gateway import AuthorizationRequest
from kordena_fiscal.gateway.nfe_sp_homologation import (
    MG_NFCE_HOMOLOGATION_PROVIDER_ID,
    MG_NFE_HOMOLOGATION_PROVIDER_ID,
    SP_NFCE_HOMOLOGATION_PROVIDER_ID,
)
from kordena_fiscal.lifecycle import IssuanceAttempt
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, PersistenceStateError

ROUTE_MEDIA_TYPE = "application/vnd.nfcore.xml-sale-dispatch-route.v1+json"


SP_NFE_HOMOLOGATION_PROVIDER_ID = "sefaz-sp-homologacao-nfe4"


def expected_xml_sale_provider(state: str, kind: FiscalDocumentKind) -> str:
    """The same explicit target contract used by sale preparation and dispatch."""
    provider = {
        ("SP", FiscalDocumentKind.NFE): SP_NFE_HOMOLOGATION_PROVIDER_ID,
        ("SP", FiscalDocumentKind.NFCE): SP_NFCE_HOMOLOGATION_PROVIDER_ID,
        ("MG", FiscalDocumentKind.NFE): MG_NFE_HOMOLOGATION_PROVIDER_ID,
        ("MG", FiscalDocumentKind.NFCE): MG_NFCE_HOMOLOGATION_PROVIDER_ID,
    }.get((state, kind))
    if provider is None:
        raise FiscalValidationError("Unsupported XML sale provider target")
    return provider


def resolve_locked_sale_provider(
    uow: FiscalUnitOfWork, scope: ExecutionScope, kind: FiscalDocumentKind,
    jurisdiction: BrazilianJurisdiction, operation: ConfiguredFiscalOperation,
) -> ProviderBinding:
    # Preparation requires the archived issuer municipality, not a state fallback.
    if jurisdiction.municipality_ibge_code is None:
        raise PersistenceStateError("Exact XML sale issuer municipality unavailable")
    uow.lock_provider_binding(scope, kind, jurisdiction, operation.value)
    binding = uow.commercial.resolve_provider_binding(
        tenant_id=scope.tenant_id, unit_id=scope.unit_id, environment=scope.environment,
        document_kind=kind, jurisdiction=jurisdiction, operation=operation,
    )
    if (
        binding is None or not binding.enabled
        or binding.provider_id != expected_xml_sale_provider(jurisdiction.state_code, kind)
    ):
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


def _route_pin(route: object, registry_key: bytes | None, require_hmac: bool) -> str:
    proof = "hmac-sha256" if require_hmac else "archive-sha256"
    material = _canonical({"proof": proof, "route": route})
    if require_hmac:
        if registry_key is None:
            raise PersistenceStateError("Authenticated XML dispatch route authority unavailable")
        return hmac.new(registry_key, material, hashlib.sha256).hexdigest()
    return hashlib.sha256(material).hexdigest()


def record_sale_dispatch_provider(
    uow: FiscalUnitOfWork, request: AuthorizationRequest, attempt: IssuanceAttempt,
    binding: ProviderBinding, *, registry_key: bytes | None, occurred_at: datetime,
    require_hmac: bool = True,
) -> None:
    if read_sale_dispatch_provider(
        uow, request, attempt, registry_key=registry_key, require_hmac=require_hmac,
    ) is not None:
        raise PersistenceStateError("XML dispatch route already exists for this claim")
    evidence = _identity(request, attempt) | {
        "provider_id": binding.provider_id,
        "provider_binding_id": binding.binding_id,
    }
    pin = _route_pin(evidence, registry_key, require_hmac)
    proof = "hmac-sha256" if require_hmac else "archive-sha256"
    uow.archive.append(FiscalArchiveEntry.build(
        scope=request.scope, document_reference=attempt.document_id, kind=FiscalArchiveKind.OTHER,
        content=_canonical({"route": evidence, "pin": pin, "proof": proof}),
        media_type=ROUTE_MEDIA_TYPE,
        archived_at=occurred_at, retention=RetentionPolicyMetadata("nfcore-fiscal-archive", 1),
    ))


def read_sale_dispatch_provider(
    uow: FiscalUnitOfWork, request: AuthorizationRequest, attempt: IssuanceAttempt,
    *, registry_key: bytes | None, require_hmac: bool = True,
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
                set(envelope) != {"route", "pin", "proof"}
                or envelope["proof"] != ("hmac-sha256" if require_hmac else "archive-sha256")
                or set(route) != set(expected) | {"provider_id", "provider_binding_id"}
                or any(route.get(k) != v for k, v in expected.items())
                or not isinstance(route["provider_id"], str)
                or not route["provider_id"]
                or not isinstance(route["provider_binding_id"], str)
                or not route["provider_binding_id"]
                or not isinstance(envelope["pin"], str)
                or not hmac.compare_digest(
                    envelope["pin"],
                    _route_pin(route, registry_key, require_hmac),
                )
            ):
                raise ValueError("route identity or authentication differs")
            matches.append(route["provider_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PersistenceStateError("Historical XML dispatch route inconsistent") from exc
    if len(matches) > 1:
        raise PersistenceStateError("Conflicting historical XML dispatch routes")
    return matches[0] if matches else None
