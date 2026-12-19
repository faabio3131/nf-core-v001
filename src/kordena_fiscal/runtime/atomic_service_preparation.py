"""Atomic NFS-e service preparation. No provider dispatch."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime

from kordena_fiscal.application.service import (
    GOVERNED_SERVICE_DOCUMENT_PREFIX,
    DurablePreparedAuthorization,
    FiscalApplicationService,
)
from kordena_fiscal.archive import FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.compliance import (
    CapabilityReadinessError,
    CapabilityReadinessService,
    FiscalActionCapability,
)
from kordena_fiscal.contract_packs import ProductContractPackDescriptor, ProductContractPackRegistry
from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation
from kordena_fiscal.domain import ExecutionScope, FiscalDocumentKind, FiscalValidationError
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.issuance import NfseAuthorizationRequest
from kordena_fiscal.operations import FiscalOperationSnapshot
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import (
    AuthorizedFiscalRequest,
    FiscalCapability,
    WorkloadAuthenticator,
    WorkloadAuthorizationError,
)

from .bridge_preparation_identity import service_preparation_keys, service_preparation_source_key
from .governed_sale_review import reference
from .governed_service_nfse import (
    GovernedReference,
    GovernedServiceIntent,
    parse_service_review,
    plan_governed_service_nfse,
    validate_governed_service_facts,
)
from .native_nfse_policy import current_nfse_policy_metadata
from .nfse_preparation_core import pin_reviewed_nfse_policy, reviewed_nfse_policy_reference
from .sales_governance import MODULE_ID, GovernedRegistry, exact_binding, require_registry_module
from .service_preparation_admission import validate_service_preparation_admission


@dataclass(frozen=True, slots=True)
class ServicePreparationProvenance:
    """Only opaque, durable and scope-checked preparation facts."""

    issuer_profile_id: str
    issuer_profile_version: int
    service_version: int
    service_review_version: int
    policy_id: str
    policy_version: int
    policy_sha256: str
    provider_id: str
    capability_version: str


@dataclass(frozen=True, slots=True)
class DurableServicePreparation(DurablePreparedAuthorization):
    provenance: ServicePreparationProvenance


def _fingerprint(
    source_key: str, operation: FiscalOperationSnapshot, intent: GovernedServiceIntent,
) -> str:
    # All other monetary/payment facts are checked before hashing. Do not hash
    # transport correlation, retry key, mutable policy resolution or raw secrets.
    facts = {
        "source": source_key,
        "model": "nfse",
        "operation_kind": operation.operation_kind.value,
        "occurred_at": operation.occurred_at.astimezone(UTC).isoformat(),
        "competence": intent.competence_date.isoformat(),
        "use_case": intent.use_case_id,
        "service": asdict(intent.service),
        "review": asdict(intent.review),
        "description": intent.description,
        "gross": format(intent.gross_amount.amount, ".2f"),
        "taker": asdict(intent.taker),
    }
    # Preserve prior fingerprints for requests without an email. An explicit
    # contact fact, if supplied, is bound to the immutable source fingerprint.
    if intent.recipient_email is not None:
        facts["recipient_email"] = intent.recipient_email
    return hashlib.sha256(
        json.dumps(facts, sort_keys=True, separators=(",", ":")).encode(),
    ).hexdigest()


def _provenance(
    uow: FiscalUnitOfWork, prepared: NfseAuthorizationRequest,
    receipt: Mapping[str, object], *, service_version: int, review_version: int,
) -> ServicePreparationProvenance:
    document = prepared.document
    treatment = document.national_tax_treatment
    policy_id = receipt.get("policy_id")
    policy_version = receipt.get("policy_version")
    digest = receipt.get("policy_sha256")
    provider = receipt.get("provider_id")
    capability = receipt.get("capability_version")
    if (
        not isinstance(policy_id, str) or not 1 <= len(policy_id) <= 63
        or type(policy_version) is not int or policy_version < 1
        or not isinstance(digest, str) or re.fullmatch(r"[a-f0-9]{64}", digest) is None
        or treatment is None or treatment.policy_id is None
        or not treatment.policy_id.startswith(policy_id + ":")
        or digest != treatment.policy_sha256
        or provider != NACIONAL_HOMOLOGATION_PROVIDER_ID
        or not isinstance(capability, str)
        or re.fullmatch(r"r[1-9][0-9]*-[a-f0-9]{16}", capability) is None
    ):
        raise PersistenceStateError("Service preparation receipt metadata invalid")
    policy_key = reviewed_nfse_policy_reference(policy_id, policy_version)
    scope = document.scope
    pinned = uow.commercial.configuration_receipt(scope, policy_key)
    entries = [
        entry for entry in uow.archive.list_for_document(scope, policy_key)
        if entry.kind is FiscalArchiveKind.OTHER
        and entry.media_type == "application/vnd.nfcore.nfse-fiscal-policy.v1+json"
    ]
    if (
        pinned != {"sha256": digest} or len(entries) != 1
        or hashlib.sha256(entries[0].content).hexdigest() != digest
    ):
        raise PersistenceStateError("Service preparation policy archive mismatch")
    return ServicePreparationProvenance(
        issuer_profile_id=document.issuer.profile_id,
        issuer_profile_version=document.issuer.version,
        service_version=service_version,
        service_review_version=review_version,
        policy_id=policy_id, policy_version=policy_version, policy_sha256=digest,
        provider_id=NACIONAL_HOMOLOGATION_PROVIDER_ID, capability_version=capability,
    )


def _provenance_seal_key(source_key: str) -> str:
    """Independent reserved receipt key in the existing commercial ledger."""
    return "bridge-service-provenance:" + source_key.rsplit(":", 1)[1]


def _provenance_seal(receipt: Mapping[str, object]) -> dict[str, str]:
    # Seal the exact canonical receipt, not today's capability/policy.
    # Its digest is also the independent reservation fingerprint.
    digest = hashlib.sha256(
        json.dumps(dict(receipt), sort_keys=True, separators=(",", ":")).encode(),
    ).hexdigest()
    return {"schema": "nfcore.service-provenance/v1", "receipt_sha256": digest}


def _pin_provenance_seal(
    uow: FiscalUnitOfWork, scope: ExecutionScope, source_key: str,
    receipt: Mapping[str, object],
) -> None:
    seal = _provenance_seal(receipt)
    key = _provenance_seal_key(source_key)
    existing = uow.commercial.reserve_configuration_command(scope, key, seal["receipt_sha256"])
    if existing is not None:
        raise PersistenceStateError("Unexpected existing service provenance seal")
    uow.commercial.complete_configuration_command(scope, key, seal)


def _require_provenance_seal(
    uow: FiscalUnitOfWork, scope: ExecutionScope, source_key: str,
    receipt: Mapping[str, object],
) -> None:
    key = _provenance_seal_key(source_key)
    seal = _provenance_seal(receipt)
    record = uow.commercial.configuration_command_record(scope, key)
    # One SELECT checks both stored columns; never reserve/backfill the seal on replay.
    if record is None or record[1] != seal:
        raise PersistenceStateError("Service preparation provenance seal mismatch")
    if record[0] != seal["receipt_sha256"]:
        raise PersistenceStateError("Service preparation provenance reservation mismatch")


def require_service_lifecycle_origin(
    uow: FiscalUnitOfWork,
    authorized: AuthorizedFiscalRequest,
    prepared: NfseAuthorizationRequest,
    registry_key: bytes,
    pack: ProductContractPackDescriptor,
    clock: Callable[[], datetime],
    first_dispatch: bool,
) -> datetime:
    # Historical evidence is required for every action; current approval only for new dispatch.
    scope = authorized.scope
    host = authorized.host_scope
    document = prepared.document
    if (
        host is None
        or authorized.capability not in {FiscalCapability.ISSUE, FiscalCapability.RECONCILE}
        or document.scope.identity_partition_key != scope.identity_partition_key
        or not document.document_id.startswith(GOVERNED_SERVICE_DOCUMENT_PREFIX)
    ):
        raise WorkloadAuthorizationError("Exact governed service origin required")
    if first_dispatch:
        # Hold the existing authority rows through the durable dispatch claim.
        uow.lock_service_preparation_authority(scope, host, MODULE_ID)
        require_registry_module(uow, scope)
    binding = exact_binding(uow, scope, host.tenant_id, host.unit_id)
    source_key = service_preparation_source_key(scope, host, binding, document.source)
    expected_id = GOVERNED_SERVICE_DOCUMENT_PREFIX + source_key.rsplit(":", 1)[1][:40]
    if document.document_id != expected_id:
        raise WorkloadAuthorizationError("Exact governed service origin required")
    record = uow.commercial.configuration_command_record(scope, source_key)
    if record is None:
        raise PersistenceStateError("Governed service origin unavailable")
    fingerprint, receipt = record
    if receipt is None:
        raise PersistenceStateError("Governed service origin unavailable")
    _require_provenance_seal(uow, scope, source_key, receipt)
    if (
        receipt.get("document_id") != expected_id
        or receipt.get("document_kind") != "nfse"
        or receipt.get("source_key") != source_key
        or receipt.get("binding_id") != binding
        or receipt.get("fingerprint") != fingerprint
        or receipt.get("request_fingerprint") != prepared.request_fingerprint
        or receipt.get("issuer_profile_id") != document.issuer.profile_id
        or receipt.get("issuer_profile_version") != document.issuer.version
    ):
        raise PersistenceStateError("Governed service origin inconsistent")
    try:
        service_ref = GovernedReference(*reference(receipt.get("service")))
        review_ref = GovernedReference(*reference(receipt.get("review")))
        registry = GovernedRegistry(uow, scope, host.tenant_id, host.unit_id, registry_key)
        # Read the original authenticated registry revisions, not today's approval.
        review_record, review_data = registry.pinned_approved_revision(
            "review", review_ref.external_id, review_ref.version, review_ref.pin,
        )
        service_record, service_data = registry.pinned_approved_revision(
            "service", service_ref.external_id, service_ref.version, service_ref.pin,
        )
        review = parse_service_review(review_data)
    except FiscalValidationError as exc:
        raise PersistenceStateError("Governed service historical approval unavailable") from exc
    provenance = _provenance(
        uow, prepared, receipt, service_version=service_ref.version,
        review_version=review_ref.version,
    )
    if (
        review_record["state"] != "approved" or review_record["pin"] != review_ref.pin
        or service_record["state"] != "approved" or service_record["pin"] != service_ref.pin
        or review.service != service_ref
        or review.issuer_profile_id != document.issuer.profile_id
        or review.issuer_profile_version != document.issuer.version
        or review.policy.policy_id != provenance.policy_id
        or review.policy.version != provenance.policy_version
        or review.policy.digest != provenance.policy_sha256
        or len(document.services) != 1
    ):
        raise PersistenceStateError("Governed service historical provenance inconsistent")
    line = document.services[0]
    if (
        service_data.get("description") != line.description
        or service_data.get("municipal_service_code") != line.municipal_service_code
        or service_data.get("national_taxation_code") != line.national_taxation_code
        or service_data.get("iss_withheld") != line.iss_withheld
        or service_data.get("source_normative") != line.source_normative
        or service_data.get("rule_version") != line.rule_version
        or service_data.get("nbs_code") != line.nbs_code
        or service_data.get("municipal_taxation_detail") != line.municipal_taxation_detail
        or service_data.get("state_code") != document.service_jurisdiction.state_code
        or service_data.get("municipality_ibge_code")
        != document.service_jurisdiction.municipality_ibge_code
    ):
        raise PersistenceStateError("Governed service archived facts inconsistent")
    action = (
        FiscalActionCapability.ISSUE if authorized.capability is FiscalCapability.ISSUE
        else FiscalActionCapability.RECONCILE
    )
    use_case = pack.get_use_case(review.use_case_id)
    if (
        pack.host_namespace != scope.host_namespace or use_case is None
        or FiscalDocumentKind.NFSE not in use_case.document_kinds
        or action not in use_case.fiscal_actions
    ):
        raise CapabilityReadinessError("Independent service use-case action not declared")
    if not first_dispatch:
        return clock()
    # The registry CAS locks and provider row lock are the existing preparation
    # authorities. A revocation that commits before the dispatch claim wins.
    try:
        registry.approved(
            "review", review_ref.external_id, review_ref.version, review_ref.pin,
            now=clock(), lock=True,
        )
        registry.approved(
            "service", service_ref.external_id, service_ref.version, service_ref.pin,
            now=clock(), lock=True,
        )
    except FiscalValidationError as exc:
        raise PersistenceConflictError("Current service approval unavailable") from exc
    uow.lock_service_preparation_provider(scope, document.issuer.address.jurisdiction)
    provider = uow.commercial.resolve_provider_binding(
        tenant_id=scope.tenant_id, unit_id=scope.unit_id, environment=scope.environment,
        document_kind=FiscalDocumentKind.NFSE,
        jurisdiction=document.issuer.address.jurisdiction,
        operation=ConfiguredFiscalOperation.AUTHORIZE,
    )
    if provider is None or not provider.enabled or provider.provider_id != provenance.provider_id:
        raise PersistenceConflictError("Current provider differs from reviewed provider")
    try:
        policy = current_nfse_policy_metadata(os.environ, scope)
    except FiscalValidationError as exc:
        raise PersistenceConflictError("Current reviewed policy unavailable") from exc
    if (
        policy.get("policy_id") != provenance.policy_id
        or policy.get("version") != provenance.policy_version
        or policy.get("policy_sha256") != provenance.policy_sha256
    ):
        raise PersistenceConflictError("Current reviewed policy changed")
    # A row lock may have waited. Evaluate expiry/effective profile at a fresh
    # instant after acquiring the existing authority locks, before the claim.
    now = clock()
    registry.approved(
        "review", review_ref.external_id, review_ref.version, review_ref.pin, now=now,
    )
    registry.approved(
        "service", service_ref.external_id, service_ref.version, service_ref.pin, now=now,
    )
    profile = uow.control_plane.resolve_profile(
        host_namespace=host.namespace.value, tenant_id=scope.tenant_id,
        unit_id=scope.unit_id, environment=scope.environment, instant=now,
    )
    if (
        profile is None
        or profile.scope.identity_partition_key != document.issuer.scope.identity_partition_key
        or replace(profile, scope=document.issuer.scope) != document.issuer
    ):
        raise PersistenceConflictError("Current issuer differs from reviewed profile")
    return now


def _replay(
    uow: FiscalUnitOfWork, app: FiscalApplicationService, authorized: AuthorizedFiscalRequest,
    receipt: Mapping[str, object], expected_document_id: str,
    source_key: str, fingerprint: str, intent: GovernedServiceIntent, binding: str,
) -> DurableServicePreparation:
    document_id = receipt.get("document_id")
    if document_id != expected_document_id or not isinstance(document_id, str):
        raise PersistenceStateError("Service preparation receipt identity mismatch")
    scope = authorized.scope
    _require_provenance_seal(uow, scope, source_key, receipt)
    uow.lifecycle.assert_scope(document_id, scope)
    state = uow.lifecycle.get(document_id)
    prepared = app._load_prepared_from_uow(uow, scope, document_id)
    if state is None or not isinstance(prepared, NfseAuthorizationRequest):
        raise PersistenceStateError("Service preparation receipt has no durable document")
    document = prepared.document
    treatment = document.national_tax_treatment
    if (
        receipt.get("source_key") != source_key or receipt.get("fingerprint") != fingerprint
        or receipt.get("binding_id") != binding or receipt.get("document_kind") != "nfse"
        or receipt.get("request_fingerprint") != prepared.request_fingerprint
        or receipt.get("service") != asdict(intent.service)
        or receipt.get("review") != asdict(intent.review)
        or receipt.get("issuer_profile_id") != document.issuer.profile_id
        or receipt.get("issuer_profile_version") != document.issuer.version
        or treatment is None or receipt.get("policy_sha256") != treatment.policy_sha256
    ):
        raise PersistenceStateError("Service preparation receipt provenance mismatch")
    attempts = uow.idempotency.attempts(prepared.idempotency_key)
    if not attempts or attempts[-1].document_id != document_id:
        raise PersistenceStateError("Service preparation receipt has no durable attempt")
    return DurableServicePreparation(
        attempts[-1], state, prepared, True, _provenance(
            uow, prepared, receipt, service_version=intent.service.version,
            review_version=intent.review.version,
        ),
    )


def prepare_governed_service_nfse(
    *,
    factory: FiscalUnitOfWorkFactory,
    authorized: AuthorizedFiscalRequest,
    authenticator: WorkloadAuthenticator,
    packs: ProductContractPackRegistry,
    readiness: CapabilityReadinessService,
    operation: FiscalOperationSnapshot,
    intent: GovernedServiceIntent,
    idempotency_key: str,
    registry_key: bytes,
    now: datetime,
    environ: Mapping[str, str] | None = None,
) -> DurableServicePreparation:
    """Revalidate, reserve, number and archive within one canonical transaction."""
    validate_governed_service_facts(authorized, operation, intent, now)
    scope = authorized.scope
    host = authorized.host_scope
    if host is None or not isinstance(authenticator, WorkloadAuthenticator):
        raise FiscalValidationError("Bound authenticated authority required")
    app = FiscalApplicationService(factory)
    with factory() as uow:
        uow.lock_service_preparation_authority(scope, host, MODULE_ID)
        authenticator.revalidate(authorized.caller, now=now)
        snapshot = validate_service_preparation_admission(
            authorized, unit_of_work_factory=factory, registry=packs, readiness=readiness,
            use_case_id=intent.use_case_id, operation_kind=operation.operation_kind,
            idempotency_key=idempotency_key, instant=now, unit_of_work=uow,
        )
        require_registry_module(uow, scope)
        binding = exact_binding(uow, scope, host.tenant_id, host.unit_id)
        source_key, other_keys = service_preparation_keys(
            scope, host, binding, operation.operation_reference, idempotency_key,
        )
        fingerprint = _fingerprint(source_key, operation, intent)
        document_id = GOVERNED_SERVICE_DOCUMENT_PREFIX + source_key.rsplit(":", 1)[1][:40]
        original = uow.commercial.reserve_configuration_command(scope, source_key, fingerprint)
        for key in other_keys:
            prior = uow.commercial.reserve_configuration_command(scope, key, fingerprint)
            if original is not None and key.startswith("bridge-sale-source:") and prior is None:
                raise PersistenceStateError("Legacy source fence missing from durable receipt")
            if prior is not None and (original is None or prior != original):
                raise PersistenceConflictError("Service preparation source or command conflicts")
        # Stable canonical correlation survives transport retries.
        prepared_scope = replace(scope, correlation_id="service-preparation-" + source_key[-64:])
        prepared_authority = replace(
            authorized, scope=prepared_scope, correlation_id=prepared_scope.correlation_id,
        )
        if original is not None:
            replayed = _replay(
                uow, app, prepared_authority, original, document_id,
                source_key, fingerprint, intent, binding,
            )
            for key in other_keys:
                uow.commercial.complete_configuration_command(scope, key, original)
            uow.commit()
            return replayed
        plan = plan_governed_service_nfse(
            factory=factory, authorized=prepared_authority, packs=packs, readiness=readiness,
            operation=replace(operation, scope=prepared_scope), intent=intent,
            idempotency_key=idempotency_key, document_id=document_id, registry_key=registry_key,
            now=now, environ=environ, unit_of_work=uow, lock_reviews=True,
        )
        if plan.policy is None or plan.sp4_original_builder is not None:
            raise PersistenceStateError("Reviewed national service preparation required")
        pin_reviewed_nfse_policy(uow, prepared_scope, plan.policy, now=now)
        result = app._prepare_nfse_authorization_in_uow(
            uow, plan.document, occurred_at=now,
            retention=RetentionPolicyMetadata("nfcore-nfse-preparation", 1),
        )
        if result.replay:
            raise PersistenceStateError("Fiscal replay without commercial source receipt")
        receipt = {
            "document_id": document_id,
            "document_kind": "nfse",
            "source_key": source_key,
            "fingerprint": fingerprint,
            "binding_id": binding,
            "service": asdict(intent.service),
            "review": asdict(intent.review),
            "issuer_profile_id": plan.document.issuer.profile_id,
            "issuer_profile_version": plan.document.issuer.version,
            "policy_id": plan.policy.policy_id,
            "policy_version": plan.policy.version,
            "policy_sha256": plan.policy.digest,
            "provider_id": plan.provider_id,
            "capability_version": snapshot.capability_version,
            "request_fingerprint": result.request.request_fingerprint,
        }
        _pin_provenance_seal(uow, scope, source_key, receipt)
        for key in (source_key, *other_keys):
            uow.commercial.complete_configuration_command(scope, key, receipt)
        # Read the canonical archive before committing; both first response
        # and replay use the same persisted representation (including issuer scope).
        persisted = _replay(
            uow, app, prepared_authority, receipt, document_id,
            source_key, fingerprint, intent, binding,
        )
        if persisted.request.request_fingerprint != result.request.request_fingerprint:
            raise PersistenceStateError("Canonical service archive fingerprint mismatch")
        uow.commit()
        return replace(persisted, replay=False)
