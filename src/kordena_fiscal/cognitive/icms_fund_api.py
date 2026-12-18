"""R1-RTC B9: Fundo de Compensação do ICMS no Portal (EC 132/2023, art. 12).

Same Portal session, unit and issuer authority as the other economy screens.
Reading is open to audit.read; recording a triage or a milestone is a human act
of the designated accountant, with a recent MFA step-up, as in T13. Nothing here
transmits, requests habilitation or estimates an amount.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from kordena_fiscal.application.icms_compensation_fund_service import (
    DECISIONS,
    STAGES,
    list_fund_records,
    record_fund_milestone,
    record_fund_triage,
    view_fund_record,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.security.human_identity import AuthenticatedHuman, PortalRole

from .federal_benefits_api import _authorized_federal_scope, monthly_issuer_profile
from .portal_evidence import SurfaceReader

ACTIONS = ("list", "view", "triage", "milestone")
IcmsFundRunner = Callable[
    [AuthenticatedHuman, str, FiscalEnvironment, date, str, dict[str, Any]], dict[str, Any]
]
_BRASILIA = ZoneInfo("America/Sao_Paulo")


def _milestone_args(raw: object) -> dict[str, Any]:
    """Shape check only; the service enforces order, dates and evidence."""
    if not isinstance(raw, dict):
        raise FiscalValidationError("fundo ICMS: marco deve ser um objeto")
    allowed = {"stage", "on", "evidence_reference", "decision", "amount_cents"}
    if not {"stage", "on", "evidence_reference"} <= set(raw) or set(raw) - allowed:
        raise FiscalValidationError("fundo ICMS: campos do marco inválidos")
    if raw["stage"] not in STAGES:
        raise FiscalValidationError("fundo ICMS: etapa desconhecida")
    if "decision" in raw and raw["decision"] not in DECISIONS:
        raise FiscalValidationError("fundo ICMS: decisão desconhecida")
    if not isinstance(raw["on"], str):
        raise FiscalValidationError("fundo ICMS: data do marco inválida")
    try:
        on = date.fromisoformat(raw["on"])
    except ValueError as exc:
        raise FiscalValidationError("fundo ICMS: data do marco inválida") from exc
    return {
        "stage": raw["stage"], "on": on, "evidence_reference": raw["evidence_reference"],
        "decision": raw.get("decision"), "amount_cents": raw.get("amount_cents"),
    }


def build_icms_fund_runner(
    reader: SurfaceReader,
    store_factory: Callable[[ExecutionScope], AbstractContextManager[EconomyStore]],
    uow_factory: Callable[[], AbstractContextManager[Any]],
    step_up: Callable[[str, datetime], bool] | None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> IcmsFundRunner:
    def run(
        authority: AuthenticatedHuman, unit: str, environment: FiscalEnvironment,
        competence: date, action: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        if action not in ACTIONS:
            raise HTTPException(400, detail={"code": "INVALID_ICMS_FUND_ACTION"})
        scope = _authorized_federal_scope(reader, authority, unit, environment)
        designated = (
            authority.account.role is PortalRole.ACCOUNTANT
            and authority.account.unit_ids is not None
            and unit in authority.account.unit_ids
        )
        writes = action in {"triage", "milestone"}
        if writes:
            if not designated:
                raise HTTPException(403, detail={"code": "ACCOUNTANT_REQUIRED"})
            if step_up is None:
                raise HTTPException(503, detail={"code": "ICMS_FUND_MFA_UNAVAILABLE"})
            if not step_up(authority.session_id, clock()):
                raise HTTPException(403, detail={"code": "STEP_UP_REQUIRED"})
        try:
            profile, _, _ = monthly_issuer_profile(uow_factory, scope, competence)
            issuer = profile.cnpj
            today = clock().astimezone(_BRASILIA).date()
            with store_factory(scope) as store:
                if action == "list":
                    report = list_fund_records(store, issuer)
                elif action == "view":
                    report = view_fund_record(store, issuer, payload["record_id"])
                elif action == "triage":
                    saved = record_fund_triage(
                        store, issuer, competence, payload["facts"], today,
                    )
                    report = view_fund_record(store, issuer, saved["record_id"])
                    report["created"] = saved["created"]
                else:
                    args = _milestone_args(payload["milestone"])
                    record_fund_milestone(store, issuer, payload["record_id"], **args)
                    report = view_fund_record(store, issuer, payload["record_id"])
        except (FiscalValidationError, KeyError, TypeError, ValueError):
            raise HTTPException(
                422, detail={"code": "ICMS_FUND_EVIDENCE_INVALID"},
            ) from None
        report["can_record"] = designated and step_up is not None
        return report

    return run
