"""Shared, transport-free NFS-e preparation planning and numbering strategy.

The Portal adapter authenticates and translates reviewed human facts. A governed
service adapter resolves its material separately. Neither may provide numbering,
a provider identifier, signed XML or a fiscal authorization. The new governed
path is a plan only in 1C-2b-2: its atomic mutation is deferred to 1C-2b-3.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.compliance.nfse_preaudit import nfse_preaudit
from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalAddress,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalProfile,
    FiscalValidationError,
    Money,
    SourceReference,
    TaxRegimeCode,
)
from kordena_fiscal.gateway.mg_nfse_channel_guard import require_mg_national_channel_eligibility
from kordena_fiscal.gateway.municipal_sp_routing import (
    require_guarulhos_nfse_channel,
    require_sp_municipal_nfse_issuance_permitted,
)
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.gateway.rs_nfse_channel_guard import require_rs_issuance_channel
from kordena_fiscal.gateway.sp4_municipal_canonical import Sp4OriginalRps
from kordena_fiscal.issuance import (
    NfseAuthorizationRequest,
    NfseCanonicalDocument,
    NfseForeignAddress,
    NfseServiceLine,
    NfseServiceTaker,
)
from kordena_fiscal.issuance.nfse_dps_builder import validate_sefin_dps_input
from kordena_fiscal.issuance.sp4_original_rps_archive import build_sp4_original_from_reservation
from kordena_fiscal.numbering import FiscalNumberReservation
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, PersistenceConflictError
from kordena_fiscal.runtime.native_nfse_policy import ReviewedNfsePolicy, resolve_national_treatment

_BARUERI_PROVIDER = "barueri-pmb004-homologation"
_CAJAMAR_PROVIDER = "cajamar-geisweb-homologation"
_OSASCO_PROVIDER = "osasco-rtc-homologation"
_JUNDIAI_PROVIDER = "jundiai-giss-v2-homologation"
_GUARULHOS_PROVIDER = "guarulhos-giss-v2-homologation"
_SANTANA_PROVIDER = "santana-simpliss-v1-homologation"
_SANTANA_IBGE = "3547304"
_DIGITS_9 = re.compile(r"[0-9]{9}\Z")

@dataclass(frozen=True, slots=True)
class NfseReviewedFacts:
    """Service facts already checked by the adapter; no provider or number."""

    service_jurisdiction: BrazilianJurisdiction
    national_taxation_code: str
    municipal_service_code: str
    description: str
    gross_amount: Decimal
    deduction_amount: Decimal
    iss_amount: Decimal | None
    iss_withheld: bool
    source_normative: str
    rule_version: int
    nbs_code: str | None = None
    municipal_taxation_detail: str | None = None


@dataclass(frozen=True, slots=True)
class NfsePreparationMaterial:
    scope: ExecutionScope
    issuer: FiscalProfile
    document_id: str
    source: SourceReference
    issued_at: datetime
    competence_date: date
    taker: NfseServiceTaker
    taker_reference: str
    facts: NfseReviewedFacts


@dataclass(frozen=True, slots=True)
class NfseReviewedPolicyPin:
    """Pin resolved from a durable approval, never an authorization boolean."""

    policy_id: str
    version: int
    digest: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.policy_id, str) or not 1 <= len(self.policy_id) <= 63
            or self.policy_id != self.policy_id.strip()
            or type(self.version) is not int or self.version < 1
            or not isinstance(self.digest, str)
            or re.fullmatch(r"[a-f0-9]{64}", self.digest) is None
        ):
            raise FiscalValidationError("Invalid reviewed national policy pin")


@dataclass(frozen=True, slots=True)
class NfsePreparationPlan:
    document: NfseCanonicalDocument
    provider_id: str
    policy: ReviewedNfsePolicy | None
    municipal_rps_series: str | None

    @property
    def sp4_rps_series(self) -> int | None:
        return 1 if self.municipal_rps_series is not None else None

    @property
    def sp4_original_builder(
        self,
    ) -> Callable[[NfseAuthorizationRequest, FiscalNumberReservation], Sp4OriginalRps] | None:
        if self.municipal_rps_series is None:
            return None
        series = self.municipal_rps_series

        def municipal_original(
            prepared: NfseAuthorizationRequest,
            reserved: FiscalNumberReservation,
        ) -> Sp4OriginalRps:
            return build_sp4_original_from_reservation(prepared, reserved, rps_series=series)

        return municipal_original


def governed_civil_date(instant: datetime) -> date:
    """Canonical Brazilian fiscal civil date; never trust the caller's offset as authority."""
    if not isinstance(instant, datetime) or instant.tzinfo is None or instant.utcoffset() is None:
        raise FiscalValidationError("Fiscal instant must be timezone-aware")
    return instant.astimezone(ZoneInfo("America/Sao_Paulo")).date()


def governed_service_gross(amount: Decimal) -> Decimal:
    """Validate exact cents and normalize equivalent BRL amounts before fingerprinting."""
    if (
        not isinstance(amount, Decimal) or not amount.is_finite()
        or not Decimal("0") < amount <= Decimal("999999999.99")
    ):
        raise FiscalValidationError("Invalid governed service gross")
    cents = amount.quantize(Decimal(".01"))
    if amount != cents:
        raise FiscalValidationError("Governed service gross requires exact cents")
    return cents


def plan_nfse_preparation(
    app: FiscalApplicationService,
    material: NfsePreparationMaterial,
    *,
    now: datetime,
    previous: NfseAuthorizationRequest | None = None,
    required_policy: NfseReviewedPolicyPin | None = None,
    environ: Mapping[str, str] | None = None,
    unit_of_work: FiscalUnitOfWork | None = None,
) -> NfsePreparationPlan:
    """Resolve canonical routing and treatment; build, but do not reserve anything.

    The governed path supplies a server-resolved policy pin and no ISS amount.
    The historical Portal path supplies explicit human-reviewed amounts and may
    replay prior material. Its ordinary fallback and municipal behavior remain.
    """
    current_civil_date = governed_civil_date(now)
    if not isinstance(material, NfsePreparationMaterial) or (
        required_policy is not None and not isinstance(required_policy, NfseReviewedPolicyPin)
    ):
        raise FiscalValidationError("Invalid NFS-e preparation material")
    scope, profile = material.scope, material.issuer
    source, document_id = material.source, material.document_id
    competence, issued_at = material.competence_date, material.issued_at
    taker, taker_reference = material.taker, material.taker_reference
    taker_address, facts = taker.address, material.facts
    service_jurisdiction = facts.service_jurisdiction
    gross, deductions, iss = facts.gross_amount, facts.deduction_amount, facts.iss_amount
    if (
        scope.environment is not FiscalEnvironment.HOMOLOGATION
        or profile.scope.identity_partition_key != scope.identity_partition_key
        or not profile.is_effective_at(issued_at)
    ):
        raise FiscalValidationError("Scoped homologation issuer is required")
    if required_policy is not None and previous is not None:
        raise FiscalValidationError("Governed replay requires the atomic preparation gate")
    if (iss is None) != (required_policy is not None):
        raise FiscalValidationError("Reviewed ISS or governed policy calculation is required")
    environ = os.environ if environ is None else environ
    provider = app.resolve_configured_provider_id(
        scope=scope, document_kind=FiscalDocumentKind.NFSE,
        jurisdiction=profile.address.jurisdiction,
        operation=ConfiguredFiscalOperation.AUTHORIZE.value,
        **({} if unit_of_work is None else {"unit_of_work": unit_of_work}),
    )
    if required_policy is not None and provider != NACIONAL_HOMOLOGATION_PROVIDER_ID:
        raise FiscalValidationError("Governed service preparation requires exact National provider")
    municipal_barueri = provider == _BARUERI_PROVIDER
    municipal_cajamar = provider == _CAJAMAR_PROVIDER
    municipal_osasco = provider == _OSASCO_PROVIDER
    municipal_jundiai = provider == _JUNDIAI_PROVIDER
    municipal_guarulhos = provider == _GUARULHOS_PROVIDER
    require_guarulhos_nfse_channel(
        issuer_jurisdiction=profile.address.jurisdiction,
        tax_regime=profile.tax_regime, competence_date=competence,
        provider_id=provider,
    )
    if previous is None:
        require_rs_issuance_channel(
            profile.address.jurisdiction, profile.tax_regime, issued_at, competence,
            national=provider == NACIONAL_HOMOLOGATION_PROVIDER_ID,
        )
    # A national provider binding is necessary, not sufficient: for MG-W1
    # cities, the federal/municipal channel and competence must be valid
    # before recording READY_TO_TRANSMIT or reserving any fiscal number.
    # Replays preserve immutable prior facts; the deterministic gateway
    # repeats this negative gate before reading A1 or calling SEFIN.
    if previous is None and provider == NACIONAL_HOMOLOGATION_PROVIDER_ID:
        require_mg_national_channel_eligibility(
            jurisdiction=profile.address.jurisdiction,
            tax_regime=profile.tax_regime,
            competence_date=competence,
            national_taxation_code=facts.national_taxation_code,
        )
    municipal_sp = (
        municipal_barueri or municipal_cajamar
        or municipal_osasco or municipal_jundiai or municipal_guarulhos
    )
    if (
        provider not in (NACIONAL_HOMOLOGATION_PROVIDER_ID, _SANTANA_PROVIDER)
        and not municipal_sp
    ):
        raise FiscalValidationError("Configured NFS-e provider is not supported")
    if provider == _SANTANA_PROVIDER and (
        profile.address.jurisdiction.state_code != "SP"
        or profile.address.jurisdiction.municipality_ibge_code != _SANTANA_IBGE
    ):
        raise FiscalValidationError("Santana Simpliss requires its exact issuer city")
    if provider == _SANTANA_PROVIDER and not _DIGITS_9.fullmatch(
        str(facts.nbs_code or "")
    ):
        raise FiscalValidationError("Santana requires reviewed NBS 2.0 nine-digit code")
    # Santana's Simpliss is municipal even though its payload reuses the
    # national DPS schema. Do not bypass the same federal Simples/MEI cutoffs.
    if provider == _SANTANA_PROVIDER and previous is None:
        require_sp_municipal_nfse_issuance_permitted(
            issuer_jurisdiction=profile.address.jurisdiction,
            tax_regime=profile.tax_regime, competence_date=competence,
        )
    if municipal_sp:
        expected_city = (
            "3505708" if municipal_barueri else
            "3509205" if municipal_cajamar else
            "3534401" if municipal_osasco else
            "3525904" if municipal_jundiai else "3518800"
        )
        if (
            profile.address.jurisdiction.state_code != "SP"
            or profile.address.jurisdiction.municipality_ibge_code != expected_city
            or not isinstance(taker_address, FiscalAddress)
        ):
            raise FiscalValidationError(
                "Municipal NFS-e requires issuer city and complete taker address"
            )
        require_sp_municipal_nfse_issuance_permitted(
            issuer_jurisdiction=profile.address.jurisdiction,
            tax_regime=profile.tax_regime, competence_date=competence,
        )
    policy = None
    treatment = previous.document.national_tax_treatment if previous else None
    if previous is None and provider == NACIONAL_HOMOLOGATION_PROVIDER_ID:
        policy = resolve_national_treatment(environ, scope, {
            "issuer_profile_id": profile.profile_id,
            "issuer_profile_version": profile.version,
            "issuer_cnpj": profile.cnpj.value,
            "issuer_tax_regime": int(profile.tax_regime),
            "issuer_municipality_ibge": profile.address.jurisdiction.municipality_ibge_code,
            "service_state_code": service_jurisdiction.state_code,
            "service_municipality_ibge": service_jurisdiction.municipality_ibge_code,
            "national_taxation_code": facts.national_taxation_code,
            "municipal_service_code": facts.municipal_service_code,
            "taker_country": (
                taker_address.country_code
                if isinstance(taker_address, NfseForeignAddress) else "BR"
            ),
            "iss_withheld": facts.iss_withheld,
            "nbs_code": facts.nbs_code,
            "municipal_taxation_detail": facts.municipal_taxation_detail,
            "source_normative": facts.source_normative.strip(),
            "rule_version": facts.rule_version,
        }, competence, source_type=source.source_type, source_id=source.source_id)
        treatment = policy.treatment if policy is not None else None
    if required_policy is not None:
        gross = governed_service_gross(gross)
        if (
            policy is None or policy.policy_id != required_policy.policy_id
            or policy.version != required_policy.version or policy.digest != required_policy.digest
        ):
            raise PersistenceConflictError("Reviewed national policy pin changed or unavailable")
        treatment = policy.treatment
        if (
            treatment.iss_taxation_code != "1" or treatment.special_regime_code != "0"
            or treatment.iss_rate is None or treatment.deduction_documents
            or treatment.municipal_benefit_id is not None or facts.iss_withheld
            or not isinstance(deductions, Decimal) or not deductions.is_finite()
            or deductions != Decimal("0") or not isinstance(taker_address, FiscalAddress)
            or taker.tax_id is None or profile.tax_regime is TaxRegimeCode.MEI
            or not profile.is_effective_at(now)
            or issued_at > now or competence > governed_civil_date(issued_at)
            or competence > current_civil_date
            or current_civil_date < treatment.effective_from
            or (treatment.effective_to is not None and current_civil_date >= treatment.effective_to)
        ):
            raise FiscalValidationError("Service treatment outside reviewed ordinary preparation")
        deductions = Decimal("0.00")
        iss = (gross * Decimal(treatment.iss_rate) / 100).quantize(
            Decimal(".01"), rounding=ROUND_HALF_UP,
        )
    if iss is None:
        raise FiscalValidationError("Service ISS decision unavailable")
    if treatment is not None and provider != NACIONAL_HOMOLOGATION_PROVIDER_ID:
        raise FiscalValidationError("National decision cannot change municipal treatment")
    # Estimativa (2) and BH ato cooperado (1) are explicitly permitted
    # by a scoped, reviewed policy to avoid ISS highlighting.
    no_iss_highlight = treatment is not None and (
        treatment.special_regime_code == "2" or (
            profile.address.jurisdiction.municipality_ibge_code == "3106200"
            and treatment.special_regime_code == "1"
        )
    )
    # For MEI the national invoice is taxable but ISS is collected in the
    # fixed DAS-SIMEI, never assessed or highlighted per service invoice.
    # The canonical document itself rejects any nonzero ISS or retention.
    mei_national = (
        provider == NACIONAL_HOMOLOGATION_PROVIDER_ID
        and profile.tax_regime is TaxRegimeCode.MEI
    )
    ordinary_taxable = not mei_national and (
        treatment is None or (
            treatment.iss_taxation_code == "1" and not no_iss_highlight
        )
    )
    if ordinary_taxable and iss <= 0:
        raise FiscalValidationError("Taxable service requires positive reviewed ISS")
    if no_iss_highlight and (
        iss > 0 or facts.iss_withheld
    ):
        raise FiscalValidationError("Reviewed special regime cannot highlight or withhold ISS")
    # BH documentary deductions are checked by NfseCanonicalDocument,
    # including direct API/gateway paths; no Portal-only fiscal rule.
    if profile.tax_regime is TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT and (
        provider != NACIONAL_HOMOLOGATION_PROVIDER_ID
        or treatment is None or treatment.simples_assessment_code is None
    ):
        raise FiscalValidationError("Simples sublimit requires an approved national decision")
    line = NfseServiceLine(
        line_number=1,
        municipal_service_code=facts.municipal_service_code,
        national_taxation_code=facts.national_taxation_code,
        description=facts.description,
        gross_amount=Money(gross), deduction_amount=Money(deductions),
        iss_amount=Money(iss), iss_withheld=facts.iss_withheld,
        source_normative=facts.source_normative.strip(),
        rule_version=facts.rule_version,
        nbs_code=facts.nbs_code,
        municipal_taxation_detail=facts.municipal_taxation_detail,
    )
    document = NfseCanonicalDocument(
        document_id=document_id, scope=scope, source=source,
        issued_at=issued_at, competence_date=competence, issuer=profile,
        service_jurisdiction=service_jurisdiction, services=(line,),
        service_taker_reference=taker_reference,
        service_taker=taker, national_tax_treatment=treatment,
    )

    return NfsePreparationPlan(
        document=document, provider_id=provider, policy=policy,
        municipal_rps_series=(
            ("" if municipal_barueri else "NF" if municipal_cajamar else "R1")
            if municipal_sp else None
        ),
    )


def validate_nfse_preparation_plan(plan: NfsePreparationPlan) -> None:
    """Common preaudit; a Portal replacement link is attached before this step."""
    if plan.provider_id == NACIONAL_HOMOLOGATION_PROVIDER_ID:
        validate_sefin_dps_input(plan.document)
    nfse_preaudit(NfseAuthorizationRequest.build(plan.document))


def reviewed_nfse_policy_reference(policy_id: str, version: int) -> str:
    """Stable reference shared by pinning and the immutable receipt projection."""
    return "native-nfse-policy:" + hashlib.sha256(json.dumps(
        [policy_id, version]
    ).encode()).hexdigest()


def pin_reviewed_nfse_policy(
    uow: FiscalUnitOfWork, scope: ExecutionScope, policy: ReviewedNfsePolicy, *, now: datetime,
) -> None:
    """Use the existing durable policy identity; transaction ownership stays with caller."""
    policy_key = reviewed_nfse_policy_reference(policy.policy_id, policy.version)
    replay = uow.commercial.reserve_configuration_command(scope, policy_key, policy.digest)
    if replay is None:
        uow.archive.append(FiscalArchiveEntry.build(
            scope=scope, document_reference=policy_key,
            kind=FiscalArchiveKind.OTHER, content=policy.content,
            media_type="application/vnd.nfcore.nfse-fiscal-policy.v1+json",
            archived_at=now,
            retention=RetentionPolicyMetadata("nfcore-fiscal-policy", 1),
        ))
    uow.commercial.complete_configuration_command(scope, policy_key, {"sha256": policy.digest})
