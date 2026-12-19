"""Trusted Portal composition for the read-only A9 review."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date
from typing import Any

from fastapi import HTTPException
from lxml import etree

from kordena_fiscal.application.rtc_presumed_credit_review import (
    PresumedCreditReview,
    PresumedCreditReviewSelection,
    review_presumed_credit_operation,
)
from kordena_fiscal.domain import FiscalDomainError, FiscalEnvironment
from kordena_fiscal.security.human_identity import AuthenticatedHuman

from .federal_benefits_api import _authorized_federal_scope, monthly_issuer_profile
from .portal_evidence import SurfaceReader

PresumedCreditReviewRunner = Callable[
    [AuthenticatedHuman, str, FiscalEnvironment, date, PresumedCreditReviewSelection],
    PresumedCreditReview,
]


def build_presumed_credit_review_runner(
    reader: SurfaceReader, uow_factory: Callable[[], AbstractContextManager[Any]],
) -> PresumedCreditReviewRunner:
    def run(
        authority: AuthenticatedHuman, unit: str, environment: FiscalEnvironment,
        competence: date, choice: PresumedCreditReviewSelection,
    ) -> PresumedCreditReview:
        if environment is not FiscalEnvironment.HOMOLOGATION:
            raise HTTPException(403, detail={"code": "PRESUMED_CREDIT_HOMOLOGATION_REQUIRED"})
        scope = _authorized_federal_scope(reader, authority, unit, environment)
        try:
            issuer, _, _ = monthly_issuer_profile(uow_factory, scope, competence)
            with uow_factory() as uow:
                return review_presumed_credit_operation(uow, scope, issuer.cnpj, competence, choice)
        except (FiscalDomainError, TypeError, ValueError, etree.LxmlError):
            # Same response for an unknown document and one owned by another tenant.
            raise HTTPException(
                422, detail={
                    "code": "PRESUMED_CREDIT_EVIDENCE_INVALID",
                    "message": "Documento ou item sem prova compatível no escopo da consulta.",
                },
            ) from None
    return run
