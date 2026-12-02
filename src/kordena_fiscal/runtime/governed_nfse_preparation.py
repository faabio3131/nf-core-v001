"""Prepare one governed National DPS without granting transmission authority."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.compliance.nfse_preaudit import nfse_preaudit
from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    Cnpj,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalValidationError,
    Money,
    SourceReference,
)
from kordena_fiscal.gateway.mg_nfse_channel_guard import require_mg_national_channel_eligibility
from kordena_fiscal.gateway.municipal_sp_routing import require_guarulhos_nfse_channel
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.issuance import (
    NfseAuthorizationRequest,
    NfseCanonicalDocument,
    NfseServiceLine,
    NfseServiceTaker,
)
from kordena_fiscal.issuance.nfse_dps_builder import validate_sefin_dps_input
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
)

from .sales_governance import canonical
from .sales_preparation import CONTRACT as PREPARATION_CONTRACT
from .sales_preparation import _digest


def prepare_governed_nfse(
    factory: FiscalUnitOfWorkFactory, scope: ExecutionScope,
    material: Mapping[str, Any], review: Mapping[str, Any], key: str,
    *, governance_guard: Callable[[FiscalUnitOfWork], None],
) -> Mapping[str, Any]:
    """Only the reviewed domestic, ordinary taxable, single-service pack.

    Source/command reservations use the SAME keys as merchandise preparation;
    the reviewed document model cannot be switched to produce a second invoice.
    No settlement attestation or transmission is inferred from preparation.
    """
    if scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise FiscalValidationError("Governed service preparation requires homologation")
    source, service = material["source"], material["service"]
    issuer, recipient, policy = material["issuer"], material["recipient"], material["policy"]
    treatment = policy.treatment
    gross: Decimal = material["gross"]
    issued: datetime = material["issued_at"]
    if (
        treatment.iss_taxation_code != "1" or treatment.special_regime_code != "0"
        or treatment.iss_rate is None or treatment.deduction_documents
        or treatment.municipal_benefit_id is not None or service["iss_withheld"]
    ):
        raise FiscalValidationError("Service treatment outside reviewed preparation pack")
    source_id = _digest([
        PREPARATION_CONTRACT, source["tenant_id"], source["unit_id"], source["snapshot_id"],
    ])
    stable_scope = replace(scope, correlation_id="sales-preparation-" + source_id)
    source_identity = hashlib.sha256(
        json.dumps([*stable_scope.identity_material, source_id]).encode()
    ).hexdigest()
    identity = hashlib.sha256(
        json.dumps([*stable_scope.identity_material, "nfse", source_id]).encode()
    ).hexdigest()
    document_id = "native-sale-" + identity[:40]
    fingerprint = hashlib.sha256(canonical({
        "document_kind": "nfse", "source": source, "review": dict(review),
        "policy_sha256": policy.digest, "issuer_profile_id": issuer.profile_id,
        "issuer_profile_version": issuer.version,
    })).hexdigest()
    keys = (
        "bridge-sale-source:" + source_identity,
        "bridge-sale-command:" + hashlib.sha256(key.encode()).hexdigest(),
    )
    line = NfseServiceLine(
        line_number=1, municipal_service_code=service["municipal_service_code"],
        national_taxation_code=service.get("national_taxation_code"),
        description=service["description"], gross_amount=Money(gross),
        iss_amount=Money((gross * Decimal(treatment.iss_rate) / 100).quantize(
            Decimal(".01"), rounding=ROUND_HALF_UP,
        )),
        iss_withheld=False, source_normative=service["source_normative"],
        rule_version=service["rule_version"], nbs_code=service.get("nbs_code"),
        municipal_taxation_detail=service.get("municipal_taxation_detail"),
    )
    document = NfseCanonicalDocument(
        document_id=document_id, scope=stable_scope,
        source=SourceReference("nfcore-bridge-sale", source_id),
        issued_at=issued, competence_date=issued.date(), issuer=issuer,
        service_jurisdiction=BrazilianJurisdiction(
            service["state_code"], service["municipality_ibge_code"],
        ),
        services=(line,),
        service_taker_reference=(
            ("cnpj:" if isinstance(recipient.document, Cnpj) else "cpf:")
            + recipient.document.value
        ),
        service_taker=NfseServiceTaker(
            tax_id=recipient.document, legal_name=recipient.name, address=recipient.address,
        ),
        national_tax_treatment=treatment,
    )
    require_guarulhos_nfse_channel(
        issuer_jurisdiction=issuer.address.jurisdiction, tax_regime=issuer.tax_regime,
        competence_date=document.competence_date, provider_id=NACIONAL_HOMOLOGATION_PROVIDER_ID,
    )
    require_mg_national_channel_eligibility(
        jurisdiction=issuer.address.jurisdiction, tax_regime=issuer.tax_regime,
        competence_date=document.competence_date,
        national_taxation_code=line.national_taxation_code,
    )
    validate_sefin_dps_input(document)
    nfse_preaudit(NfseAuthorizationRequest.build(document))
    now = datetime.now(UTC)

    def before_preparation(uow: FiscalUnitOfWork) -> None:
        governance_guard(uow)
        binding = uow.commercial.resolve_provider_binding(
            tenant_id=scope.tenant_id, unit_id=scope.unit_id, environment=scope.environment,
            document_kind=FiscalDocumentKind.NFSE, jurisdiction=issuer.address.jurisdiction,
            operation=ConfiguredFiscalOperation.AUTHORIZE,
        )
        if (
            binding is None or not binding.enabled
            or binding.provider_id != NACIONAL_HOMOLOGATION_PROVIDER_ID
        ):
            raise PersistenceConflictError("Exact National NFS-e provider binding required")
        for reservation in keys:
            previous = uow.commercial.reserve_configuration_command(
                stable_scope, reservation, fingerprint,
            )
            if previous is not None and previous != {"document_id": document_id}:
                raise PersistenceConflictError("Sale preparation identity changed")
            uow.commercial.complete_configuration_command(
                stable_scope, reservation, {"document_id": document_id},
            )
        policy_key = "native-nfse-policy:" + hashlib.sha256(
            json.dumps([policy.policy_id, policy.version]).encode()
        ).hexdigest()
        previous = uow.commercial.reserve_configuration_command(
            stable_scope, policy_key, policy.digest,
        )
        if previous is None:
            uow.archive.append(FiscalArchiveEntry.build(
                scope=stable_scope, document_reference=policy_key,
                kind=FiscalArchiveKind.OTHER, content=policy.content,
                media_type="application/vnd.nfcore.nfse-fiscal-policy.v1+json",
                archived_at=now, retention=RetentionPolicyMetadata("nfcore-fiscal-policy", 1),
            ))
        uow.commercial.complete_configuration_command(
            stable_scope, policy_key, {"sha256": policy.digest},
        )

    result = FiscalApplicationService(factory).prepare_nfse_authorization(
        document, occurred_at=now, retention=RetentionPolicyMetadata("nfcore-fiscal-archive", 1),
        before_preparation=before_preparation,
    )
    return {
        "source": source, "document_kind": "nfse", "document_id": document_id,
        "status": result.lifecycle.state.value, "replay": result.replay,
        "environment": "homologation", "transmitted": False,
    }
