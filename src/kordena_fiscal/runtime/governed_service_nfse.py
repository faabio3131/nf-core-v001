"""Resolve a reusable, approved service review into a read-only NFS-e plan.

No new approval authority, endpoint, receipt, numbering allocation or write is
introduced here. In 1C-2b-3 the binding, review, profile, readiness and policy
must be revalidated within the same transaction as the source/command reservation.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.compliance import CapabilityReadinessService
from kordena_fiscal.contract_packs import ProductContractPackRegistry
from kordena_fiscal.contract_packs.base import _token
from kordena_fiscal.domain import (
    Cnpj,
    Cpf,
    FiscalAddress,
    FiscalValidationError,
    Money,
)
from kordena_fiscal.domain.primitives import _required_text
from kordena_fiscal.issuance import NfseServiceTaker
from kordena_fiscal.operations import FiscalOperationSnapshot
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
)
from kordena_fiscal.security.s2s import AuthorizedFiscalRequest

from .governed_sale_review import reference
from .nfse_preparation_core import (
    NfsePreparationMaterial,
    NfsePreparationPlan,
    NfseReviewedFacts,
    NfseReviewedPolicyPin,
    governed_civil_date,
    governed_service_gross,
    plan_nfse_preparation,
    validate_nfse_preparation_plan,
)
from .sales_governance import (
    GovernedRegistry,
    _validate_jurisdiction,
    require_registry_module,
    version,
)
from .service_preparation_admission import validate_service_preparation_admission


@dataclass(frozen=True, slots=True)
class GovernedReference:
    external_id: str
    version: int
    pin: str

    def __post_init__(self) -> None:
        reference({
            "external_id": self.external_id, "version": self.version, "pin": self.pin,
        })


@dataclass(frozen=True, slots=True)
class ReviewedServiceApproval:
    service: GovernedReference
    use_case_id: str
    issuer_profile_id: str
    issuer_profile_version: int
    policy: NfseReviewedPolicyPin


def parse_service_review(data: dict[str, object]) -> ReviewedServiceApproval:
    """Strict server-side shape for a reusable service review, not a sale review."""
    if not isinstance(data, dict) or set(data) != {
        "document_kind", "service_ref", "use_case_id", "issuer_profile_id",
        "issuer_profile_version", "policy_id", "policy_version", "policy_sha256",
    } or data["document_kind"] != "nfse":
        raise FiscalValidationError("Reusable NFS-e service review required")
    service = GovernedReference(*reference(data["service_ref"]))
    issuer_version = version(data["issuer_profile_version"])
    if issuer_version == 0:
        raise FiscalValidationError("Reviewed issuer version required")
    policy_id, policy_digest = data["policy_id"], data["policy_sha256"]
    if not isinstance(policy_id, str) or not isinstance(policy_digest, str):
        raise FiscalValidationError("Reviewed national policy identity required")
    use_case, profile_id = data["use_case_id"], data["issuer_profile_id"]
    if not isinstance(use_case, str) or not isinstance(profile_id, str):
        raise FiscalValidationError("Reviewed use case and issuer identity required")
    if use_case != _token(use_case, "use_case_id") or profile_id != _required_text(
        profile_id, "profile_id", max_length=128,
    ):
        raise FiscalValidationError("Reviewed use case and issuer identity must be canonical")
    return ReviewedServiceApproval(
        service=service, use_case_id=use_case,
        issuer_profile_id=profile_id,
        issuer_profile_version=issuer_version,
        policy=NfseReviewedPolicyPin(policy_id, version(data["policy_version"]), policy_digest),
    )


def validate_service_recipient_email(value: str) -> str:
    """Validate optional contact fact without treating it as an approval."""
    if not isinstance(value, str) or len(value) > 254 or value.count("@") != 1:
        raise FiscalValidationError("Invalid service recipient email")
    local, domain = value.split("@")
    if (
        not 1 <= len(local) <= 64 or local.startswith(".") or local.endswith(".")
        or ".." in local
        or re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+", local) is None
        or re.fullmatch(
            r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
            r"[A-Za-z]{2,63}", domain,
        ) is None
    ):
        raise FiscalValidationError("Invalid service recipient email")
    return value


@dataclass(frozen=True, slots=True)
class GovernedServiceIntent:
    """Typed internal facts shared by the strict ingress parser and executor."""

    service: GovernedReference
    review: GovernedReference
    use_case_id: str
    competence_date: date
    description: str
    gross_amount: Money
    taker: NfseServiceTaker
    recipient_email: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.service, GovernedReference)
            or not isinstance(self.review, GovernedReference)
            or not isinstance(self.use_case_id, str)
            or type(self.competence_date) is not date
            or not isinstance(self.description, str)
            or not isinstance(self.gross_amount, Money)
            or not isinstance(self.taker, NfseServiceTaker)
        ):
            raise FiscalValidationError("Invalid governed service intent")
        if self.recipient_email is not None:
            validate_service_recipient_email(self.recipient_email)


def validate_governed_service_facts(
    authorized: AuthorizedFiscalRequest,
    operation: FiscalOperationSnapshot,
    intent: GovernedServiceIntent,
    now: datetime,
) -> tuple[Decimal, date]:
    # Validate immutable commercial facts before both replay and new preparation.
    if (
        not isinstance(authorized, AuthorizedFiscalRequest)
        or not isinstance(operation, FiscalOperationSnapshot)
        or not isinstance(intent, GovernedServiceIntent)
        or operation.scope != authorized.scope
    ):
        raise FiscalValidationError("Invalid scoped service facts or competence")
    current_civil_date = governed_civil_date(now)
    occurrence_civil_date = governed_civil_date(operation.occurred_at)
    if (
        operation.occurred_at > now
        or intent.competence_date > current_civil_date
        or intent.competence_date > occurrence_civil_date
    ):
        raise FiscalValidationError("Invalid scoped service facts or competence")
    gross = governed_service_gross(operation.totals.gross_amount.amount)
    if (
        intent.gross_amount != operation.totals.gross_amount
        or operation.totals.net_amount != operation.totals.gross_amount
        or operation.totals.discount_amount != Money.zero()
        or operation.totals.surcharge_amount != Money.zero()
        or operation.payments or operation.settled_at is not None
        or operation.change_amount != Money.zero()
    ):
        raise FiscalValidationError("Service gross and unsettled operation facts must conserve")
    taker = intent.taker
    if (
        not isinstance(taker, NfseServiceTaker)
        or not isinstance(taker.tax_id, (Cnpj, Cpf))
        or not isinstance(taker.address, FiscalAddress)
        or taker.municipal_registration is not None
    ):
        raise FiscalValidationError("Domestic inline service taker is required")
    _validate_jurisdiction(
        taker.address.jurisdiction.state_code, taker.address.jurisdiction.municipality_ibge_code,
    )
    return gross, occurrence_civil_date


class ServiceReviewReferenceError(FiscalValidationError):
    """The referenced reusable service review or catalog record is unavailable."""


class ServiceReviewConflictError(PersistenceConflictError):
    """The approved review no longer matches the effective fiscal authorities."""


def _approved_service_record(
    registry: GovernedRegistry, kind: str, ref: GovernedReference, *,
    now: datetime, lock: bool,
) -> dict[str, Any]:
    try:
        return registry.approved(kind, ref.external_id, ref.version, ref.pin, now=now, lock=lock)
    except PersistenceConflictError as exc:
        raise ServiceReviewConflictError(str(exc)) from exc
    except FiscalValidationError as exc:
        raise ServiceReviewReferenceError(str(exc)) from exc


def plan_governed_service_nfse(
    *,
    factory: FiscalUnitOfWorkFactory,
    authorized: AuthorizedFiscalRequest,
    packs: ProductContractPackRegistry,
    readiness: CapabilityReadinessService,
    operation: FiscalOperationSnapshot,
    intent: GovernedServiceIntent,
    idempotency_key: str,
    document_id: str,
    registry_key: bytes,
    now: datetime,
    environ: Mapping[str, str] | None = None,
    unit_of_work: FiscalUnitOfWork | None = None,
    lock_reviews: bool = False,
) -> NfsePreparationPlan:
    """Read existing canonical authorities and use the same planner as the Portal."""
    if lock_reviews and unit_of_work is None:
        raise FiscalValidationError("Review locks require an active unit of work")
    gross, occurrence_civil_date = validate_governed_service_facts(
        authorized, operation, intent, now,
    )
    taker = intent.taker
    assert isinstance(taker.tax_id, (Cnpj, Cpf))
    scope = authorized.scope
    snapshot = validate_service_preparation_admission(
        authorized, unit_of_work_factory=factory, registry=packs, readiness=readiness,
        use_case_id=intent.use_case_id, operation_kind=operation.operation_kind,
        idempotency_key=idempotency_key, instant=now, unit_of_work=unit_of_work,
    )
    host = authorized.host_scope
    if host is None:
        raise FiscalValidationError("Bound host scope required")
    with (nullcontext(unit_of_work) if unit_of_work is not None else factory()) as uow:
        require_registry_module(uow, scope)
        registry = GovernedRegistry(uow, scope, host.tenant_id, host.unit_id, registry_key)
        # Read-only by default; the atomic executor holds the same UoW and CAS locks.
        try:
            review = parse_service_review(_approved_service_record(
                registry, "review", intent.review, now=now, lock=lock_reviews,
            ))
        except FiscalValidationError as exc:
            raise ServiceReviewReferenceError(str(exc)) from exc
        if review.service != intent.service or review.use_case_id != intent.use_case_id:
            raise ServiceReviewConflictError("Service review does not match service or use case")
        service = _approved_service_record(
            registry, "service", intent.service, now=now, lock=lock_reviews,
        )
        if intent.description != service["description"] or service["iss_withheld"] is not False:
            raise FiscalValidationError("Commercial service facts differ from reviewed service")
        profile = uow.control_plane.resolve_profile(
            host_namespace=host.namespace.value, tenant_id=scope.tenant_id,
            unit_id=scope.unit_id, environment=scope.environment, instant=now,
        )
        if (
            profile is None or profile.profile_id != review.issuer_profile_id
            or profile.version != review.issuer_profile_version
            or profile.scope.identity_partition_key != scope.identity_partition_key
            or profile.address.jurisdiction != snapshot.jurisdiction
        ):
            raise ServiceReviewConflictError("Current scoped issuer differs from service review")
        # Do not silently use today's issuer for a historical competence.
        # For the occurrence's civil day use the factual instant. Otherwise
        # require one profile throughout the explicit competence day.
        instants = [operation.occurred_at]
        if intent.competence_date != occurrence_civil_date:
            civil_zone = ZoneInfo("America/Sao_Paulo")
            instants.extend((
                datetime.combine(intent.competence_date, time.min, civil_zone),
                datetime.combine(intent.competence_date, time.max, civil_zone),
            ))
        for instant in instants:
            effective = uow.control_plane.resolve_profile(
                host_namespace=host.namespace.value, tenant_id=scope.tenant_id,
                unit_id=scope.unit_id, environment=scope.environment, instant=instant,
            )
            if effective != profile:
                raise ServiceReviewConflictError("Competence requires a distinct fiscal review")

    if lock_reviews and unit_of_work is not None:
        unit_of_work.lock_service_preparation_provider(scope, profile.address.jurisdiction)
    facts = NfseReviewedFacts(
        service_jurisdiction=_validate_jurisdiction(
            service["state_code"], service["municipality_ibge_code"],
        ),
        national_taxation_code=service.get("national_taxation_code") or "",
        municipal_service_code=service["municipal_service_code"],
        description=service["description"], gross_amount=gross,
        deduction_amount=Decimal("0.00"), iss_amount=None, iss_withheld=False,
        source_normative=service["source_normative"], rule_version=service["rule_version"],
        nbs_code=service.get("nbs_code"),
        municipal_taxation_detail=service.get("municipal_taxation_detail"),
    )
    try:
        plan = plan_nfse_preparation(
            FiscalApplicationService(factory),
            NfsePreparationMaterial(
                scope=scope, issuer=profile, document_id=document_id,
                source=operation.operation_reference, issued_at=operation.occurred_at,
                competence_date=intent.competence_date, taker=taker,
                taker_reference=("cnpj:" if isinstance(taker.tax_id, Cnpj) else "cpf:")
                + taker.tax_id.value,
                facts=facts,
            ),
            now=now, required_policy=review.policy, environ=environ, unit_of_work=unit_of_work,
        )
    except PersistenceConflictError as exc:
        raise ServiceReviewConflictError(str(exc)) from exc
    validate_nfse_preparation_plan(plan)
    return plan
