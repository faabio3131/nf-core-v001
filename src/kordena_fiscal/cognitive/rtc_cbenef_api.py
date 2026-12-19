"""Internal verification of an archived NF-e item against the official cBenef table."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date
from typing import Any

from fastapi import HTTPException
from lxml import etree

from kordena_fiscal.application.rtc_archived_review import (
    load_archived_review_item,
    nfe_child,
    nfe_text,
)
from kordena_fiscal.domain import FiscalDomainError, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.security.human_identity import AuthenticatedHuman
from kordena_fiscal.tax.rtc_cbenef_catalog import verify_cbenef_cst_validity

from .federal_benefits_api import _authorized_federal_scope, monthly_issuer_profile
from .portal_evidence import SurfaceReader

CbenefReviewRunner = Callable[
    [AuthenticatedHuman, str, FiscalEnvironment, date, str, int], dict[str, Any],
]

# Verified snapshots; not a regional default or a substitute for current curatorial review.
_VERSION = {"ES": "2026-11-12", "RS": "2026-12-14"}
_STATE_CODE = {"ES": "32", "RS": "43"}
_NS = "{http://www.portalfiscal.inf.br/nfe}"


def build_cbenef_review_runner(
    reader: SurfaceReader, uow_factory: Callable[[], AbstractContextManager[Any]],
) -> CbenefReviewRunner:
    def run(
        authority: AuthenticatedHuman, unit: str, environment: FiscalEnvironment,
        competence: date, document_id: str, item_number: int,
    ) -> dict[str, Any]:
        if environment is not FiscalEnvironment.HOMOLOGATION:
            raise HTTPException(403, detail={"code": "CBENEF_HOMOLOGATION_REQUIRED"})
        scope = _authorized_federal_scope(reader, authority, unit, environment)
        try:
            issuer, _, _ = monthly_issuer_profile(uow_factory, scope, competence)
            uf = issuer.address.jurisdiction.state_code
            if uf not in _VERSION:
                raise HTTPException(422, detail={
                    "code": "CBENEF_OFFICIAL_PERIOD_UNAVAILABLE",
                    "message": "Sem tabela operacional de CST e vigência para a UF da unidade.",
                })
            with uow_factory() as uow:
                item = load_archived_review_item(uow, scope, competence, document_id, item_number)
                if item.issuer != issuer.cnpj or item.direction not in {"0", "1"}:
                    raise FiscalValidationError("emitente do item difere do perfil fiscal")
                address = nfe_child(nfe_child(item.invoice_info, "emit"), "enderEmit")
                xml_uf = nfe_text(address, "UF")
                if xml_uf != uf or item.access_key.value[:2] != _STATE_CODE[uf]:
                    raise FiscalValidationError("UF do documento difere do perfil fiscal")
                code = nfe_text(nfe_child(item.node, "prod"), "cBenef")
                icms = nfe_child(nfe_child(item.node, "imposto"), "ICMS")
                groups = [child for child in icms if isinstance(child.tag, str)]
                if len(groups) != 1 or not groups[0].tag.startswith(_NS + "ICMS"):
                    raise FiscalValidationError("grupo de ICMS ausente ou ambíguo")
                cst = nfe_text(groups[0], "CST")
                proof = verify_cbenef_cst_validity(
                    uf=uf, code=code, version=_VERSION[uf], icms_cst=cst,
                    operation_date=item.on,
                )
        except (FiscalDomainError, TypeError, ValueError, etree.LxmlError):
            raise HTTPException(422, detail={
                "code": "CBENEF_EVIDENCE_INVALID",
                "message": "Não foi possível comprovar código, CST e vigência na fonte oficial.",
            }) from None
        return {
            "schema_version": "nfcore.rtc.cbenef-review/v1",
            "document_id": document_id, "item_number": item_number,
            "document_sha256": item.document_sha256, "uf": proof.uf, "code": proof.code,
            "icms_cst": proof.icms_cst, "operation_date": proof.operation_date.isoformat(),
            "source_url": proof.source_url, "source_sha256": proof.source_sha256,
            "source_version": proof.version, "starts_on": proof.starts_on.isoformat(),
            "ends_on": proof.ends_on.isoformat() if proof.ends_on is not None else None,
            "review_required": True, "transmission_authorized": False,
        }
    return run
