"""Negative NFS-e gates for two RS issuers. No provider selection or I/O.

See docs/coverage/NFCORE_RS_NFSE_2026-12-22.md. Only new issuance uses
this matrix. Never reclassify a receipt, RPS, query or cancellation by today.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from kordena_fiscal.domain import BrazilianJurisdiction, FiscalValidationError, TaxRegimeCode

_CACHOEIRINHA = "4303103"
_SAO_LEOPOLDO = "4318705"
_IPM_END = date(2027, 1, 4)
# Evidence floor, NOT a claim that the general regime switched on this day.
_LEOPOLDO_CONFIRMED = date(2026, 12, 22)
_SIMPLES = (TaxRegimeCode.SIMPLES_NACIONAL, TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT)


class RsChannel(StrEnum):
    NATIONAL = "national"
    IPM = "ipm"
    REVIEW = "review"


def is_rs_transition(jurisdiction: BrazilianJurisdiction) -> bool:
    if not isinstance(jurisdiction, BrazilianJurisdiction):
        raise FiscalValidationError("Missing issuer jurisdiction")
    code = jurisdiction.municipality_ibge_code
    if jurisdiction.state_code == "RS" and code is None:
        raise FiscalValidationError("Missing RS issuer municipality")
    if code not in (_CACHOEIRINHA, _SAO_LEOPOLDO):
        return False
    if jurisdiction.state_code != "RS":
        raise FiscalValidationError("Inconsistent RS issuer municipality")
    return True


def rs_issuance_channel(
    jurisdiction: BrazilianJurisdiction, regime: TaxRegimeCode,
    issued_at: datetime, competence: date,
) -> RsChannel | None:
    """Return None outside this scope. IPM is a historical indication only."""
    if not is_rs_transition(jurisdiction):
        return None
    if (
        not isinstance(regime, TaxRegimeCode) or type(competence) is not date
        or not isinstance(issued_at, datetime) or issued_at.utcoffset() is None
    ):
        raise FiscalValidationError("RS NFS-e requires reviewed regime, competence and instant")
    issued = issued_at.astimezone(ZoneInfo("America/Sao_Paulo")).date()
    if competence > issued:
        raise FiscalValidationError("RS NFS-e competence after civil issue date")
    if regime is TaxRegimeCode.MEI:
        return RsChannel.NATIONAL if competence >= date(2023, 9, 1) else RsChannel.REVIEW
    if jurisdiction.municipality_ibge_code == _SAO_LEOPOLDO:
        floor = date(2025, 12, 1) if regime in _SIMPLES else _LEOPOLDO_CONFIRMED
        return RsChannel.NATIONAL if competence >= floor else RsChannel.REVIEW
    if regime in _SIMPLES and competence >= date(2026, 11, 1):
        return RsChannel.NATIONAL
    if issued < date(2026, 1, 1):
        return RsChannel.REVIEW
    if issued < _IPM_END:
        return RsChannel.IPM
    # A prior competence across the switch is not proof of RPS conversion rights.
    return RsChannel.NATIONAL if competence >= _IPM_END else RsChannel.REVIEW


def require_rs_issuance_channel(
    jurisdiction: BrazilianJurisdiction, regime: TaxRegimeCode,
    issued_at: datetime, competence: date, *, national: bool,
) -> None:
    """Veto unsupported combinations even if a persisted binding exists."""
    channel = rs_issuance_channel(jurisdiction, regime, issued_at, competence)
    if channel is None:
        return
    if channel is not RsChannel.NATIONAL or national is not True:
        raise FiscalValidationError(
            f"RS NFS-e {jurisdiction.municipality_ibge_code}: "
            f"channel unavailable for new issuance ({channel.value})"
        )
