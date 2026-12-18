"""Regimes Especiais RTC: Imposto Seletivo (IS), Monofásico e ZFM/ALC (A15 — LC 214/2025).

Integrado verticalmente ao fluxo de cálculo (`nfe_calculation.py`) e emissão
(`nfe_builder.py`):
- Imposto Seletivo (IS): fail-closed até regulamentação de alíquotas e vigência (2027+).
- Monofásico IBS/CBS (combustíveis/específicos): fail-closed para emissão XML enquanto
  o grupo `gIBSCBSMono` não estiver homologado no builder/XSD ativo; cálculo consultivo
  ad rem exige alíquota unitária e base normativa explícitas.
- ZFM / ALC: rejeita autodeclaração de cliente; exige `VerifiedSuframaStatus` emitido
  por autoridade verificada no backend com validade ativa na data da operação.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from kordena_fiscal.domain import FiscalValidationError

_CENT = Decimal("0.01")
_FOUR_DP = Decimal("0.0001")
_SUFRAMA_RE = re.compile(r"^[0-9]{9}$")
_SEAL_RE = re.compile(r"^[0-9a-f]{64}$")

RtcSpecialRegimeKind = Literal["seletivo", "monofasico", "zfm_alc"]


def _suframa_seal(
    *,
    registration_number: str,
    verified_by: str,
    verification_reference: str,
    verified_at: date,
    expires_at: date,
    active: bool,
    zone_code: str,
) -> str:
    payload = json.dumps(
        {
            "active": active,
            "expires_at": expires_at.isoformat(),
            "registration_number": registration_number,
            "verification_reference": verification_reference.strip(),
            "verified_at": verified_at.isoformat(),
            "verified_by": verified_by.strip(),
            "zone_code": zone_code,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class VerifiedSuframaStatus:
    """Evidência de inscrição SUFRAMA verificada no backend (não autodeclarada)."""

    registration_number: str
    zone_code: Literal["ZFM", "ALC"]
    active: bool
    verified_at: date
    expires_at: date
    verified_by: str
    verification_reference: str
    source: Literal["backend_suframa_registry"]
    verification_seal: str

    def __post_init__(self) -> None:
        if not isinstance(self.registration_number, str) or not _SUFRAMA_RE.fullmatch(
            self.registration_number
        ):
            raise FiscalValidationError("inscricao SUFRAMA deve conter exatamente 9 digitos")
        if self.zone_code not in {"ZFM", "ALC"}:
            raise FiscalValidationError("zona incentivada deve ser ZFM ou ALC")
        if type(self.active) is not bool:
            raise FiscalValidationError("status ativo SUFRAMA invalido")
        if type(self.verified_at) is not date or type(self.expires_at) is not date:
            raise FiscalValidationError("datas de verificacao SUFRAMA devem ser date")
        if self.expires_at < self.verified_at:
            raise FiscalValidationError("validade SUFRAMA anterior a data de verificacao")
        if self.source != "backend_suframa_registry":
            raise FiscalValidationError(
                "autodeclaracao de cliente nao e aceita para SUFRAMA; "
                "exige origem backend_suframa_registry"
            )
        for field_name, value in (
            ("verified_by", self.verified_by),
            ("verification_reference", self.verification_reference),
        ):
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise FiscalValidationError(f"evidencia SUFRAMA exige {field_name}")
        if not isinstance(self.verification_seal, str) or not _SEAL_RE.fullmatch(
            self.verification_seal
        ):
            raise FiscalValidationError("selo de verificacao SUFRAMA invalido")
        expected = _suframa_seal(
            registration_number=self.registration_number,
            verified_by=self.verified_by,
            verification_reference=self.verification_reference,
            verified_at=self.verified_at,
            expires_at=self.expires_at,
            active=self.active,
            zone_code=self.zone_code,
        )
        if self.verification_seal != expected:
            raise FiscalValidationError("selo SUFRAMA adulterado ou divergente")

    @classmethod
    def issue_backend(
        cls,
        *,
        registration_number: str,
        zone_code: Literal["ZFM", "ALC"],
        active: bool,
        verified_at: date,
        expires_at: date,
        verified_by: str,
        verification_reference: str,
    ) -> VerifiedSuframaStatus:
        seal = _suframa_seal(
            registration_number=registration_number,
            verified_by=verified_by,
            verification_reference=verification_reference,
            verified_at=verified_at,
            expires_at=expires_at,
            active=active,
            zone_code=zone_code,
        )
        return cls(
            registration_number=registration_number,
            zone_code=zone_code,
            active=active,
            verified_at=verified_at,
            expires_at=expires_at,
            verified_by=verified_by,
            verification_reference=verification_reference,
            source="backend_suframa_registry",
            verification_seal=seal,
        )

    def require_valid_on(self, operation_date: date) -> None:
        if type(operation_date) is not date:
            raise FiscalValidationError("data da operacao ZFM/ALC invalida")
        if not self.active:
            raise FiscalValidationError("inscricao SUFRAMA inativa na verificacao de backend")
        if operation_date < self.verified_at or operation_date > self.expires_at:
            raise FiscalValidationError(
                "evidencia SUFRAMA expirada ou fora da janela de validade na data da operacao"
            )


def calculate_monophasic_ad_rem_preview(
    *,
    taxable_quantity: Decimal,
    ad_rem_rate: Decimal,
    normative_reference: str,
    unit_code: str,
) -> Decimal:
    """Cálculo determinístico consultivo ad rem (monofásico IBS/CBS — LC 214/2025)."""
    if not isinstance(normative_reference, str) or not normative_reference.strip():
        raise FiscalValidationError("calculo monofasico exige referencia normativa explicita")
    if not isinstance(unit_code, str) or not unit_code.strip():
        raise FiscalValidationError("calculo monofasico exige unidade tributavel")
    if (
        not isinstance(taxable_quantity, Decimal)
        or not taxable_quantity.is_finite()
        or taxable_quantity <= Decimal("0")
    ):
        raise FiscalValidationError("quantidade tributavel monofasica deve ser positiva")
    if (
        not isinstance(ad_rem_rate, Decimal)
        or not ad_rem_rate.is_finite()
        or ad_rem_rate <= Decimal("0")
        or ad_rem_rate != ad_rem_rate.quantize(_FOUR_DP)
    ):
        raise FiscalValidationError("aliquota ad rem deve ser positiva com ate 4 casas decimais")
    return (taxable_quantity * ad_rem_rate).quantize(_CENT, rounding=ROUND_HALF_UP)


def validate_nfe_rtc_special_regime(
    *,
    special_regime: RtcSpecialRegimeKind,
    operation_date: date | None = None,
    suframa_evidence: VerifiedSuframaStatus | None = None,
    for_xml_emission: bool = False,
) -> None:
    """Guarda vertical do fluxo NF-e para IS, Monofásico e ZFM/ALC (fail-closed)."""
    if special_regime == "seletivo":
        raise FiscalValidationError(
            "Imposto Seletivo (IS) bloqueado em fail-closed: regulamentacao de aliquotas "
            "e grupo XML IS nao vigentes/homologados para emissao em 2026"
        )
    if special_regime == "monofasico":
        raise FiscalValidationError(
            "Regime monofasico IBS/CBS bloqueado em fail-closed para emissao NF-e: "
            "grupo gIBSCBSMono nao homologado no builder/XSD ativo"
        )
    if special_regime == "zfm_alc":
        if not isinstance(suframa_evidence, VerifiedSuframaStatus):
            raise FiscalValidationError(
                "Operacao ZFM/ALC exige VerifiedSuframaStatus emitido por autoridade de backend"
            )
        if operation_date is None:
            raise FiscalValidationError("Operacao ZFM/ALC exige data da operacao para validacao")
        suframa_evidence.require_valid_on(operation_date)
        if for_xml_emission:
            raise FiscalValidationError(
                "Emissao XML ZFM/ALC RTC bloqueada em fail-closed: "
                "grupo de desoneracao/incentivo ZFM IBS/CBS pendente de homologacao XSD"
            )
        return
    raise FiscalValidationError(f"regime especial RTC desconhecido: {special_regime}")
