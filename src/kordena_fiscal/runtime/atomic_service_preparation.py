"""Atomic internal NFS-e service preparation. No HTTP registration or dispatch."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, replace
from datetime import UTC, datetime

from kordena_fiscal.application.service import (
    DurablePreparedAuthorization,
    FiscalApplicationService,
)
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.compliance import CapabilityReadinessService
from kordena_fiscal.contract_packs import ProductContractPackRegistry
from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.issuance import NfseAuthorizationRequest
from kordena_fiscal.operations import FiscalOperationSnapshot
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import AuthorizedFiscalRequest, WorkloadAuthenticator

from .bridge_preparation_identity import service_preparation_keys
from .governed_service_nfse import (
    GovernedServiceIntent,
    plan_governed_service_nfse,
    validate_governed_service_facts,
)
from .nfse_preparation_core import pin_reviewed_nfse_policy
from .sales_governance import MODULE_ID, exact_binding, require_registry_module
from .service_preparation_admission import validate_service_preparation_admission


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


def _replay(
    uow: FiscalUnitOfWork, app: FiscalApplicationService, authorized: AuthorizedFiscalRequest,
    receipt: Mapping[str, object], expected_document_id: str,
    source_key: str, fingerprint: str, intent: GovernedServiceIntent, binding: str,
) -> DurablePreparedAuthorization:
    document_id = receipt.get("document_id")
    if document_id != expected_document_id or not isinstance(document_id, str):
        raise PersistenceStateError("Service preparation receipt identity mismatch")
    scope = authorized.scope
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
    return DurablePreparedAuthorization(attempts[-1], state, prepared, True)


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
) -> DurablePreparedAuthorization:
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
        document_id = "native-service-" + source_key.rsplit(":", 1)[1][:40]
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
            result = _replay(
                uow, app, prepared_authority, original, document_id,
                source_key, fingerprint, intent, binding,
            )
            for key in other_keys:
                uow.commercial.complete_configuration_command(scope, key, original)
            uow.commit()
            return result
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
