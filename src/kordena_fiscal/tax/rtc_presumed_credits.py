"""Regras determinísticas de Créditos Presumidos IBS/CBS (A9 — LC 214/2025).

Módulo puro de domínio (sem persistência própria e sem SQLite paralelo).
A persistência canônica é provida por `application.rtc_presumed_credit_service`
sobre `EconomyStore` (PostgreSQL com RLS em `fm_economy_snapshots`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_official_tables import load_official_rtc_table

_CENT = Decimal("0.01")
_HUNDRED = Decimal("100")
_FOUR_DP = Decimal("0.0001")
_ACCESS_KEY_RE = re.compile(r"^[0-9]{44}$")
_CCREDPRES_RE = re.compile(r"^[0-9]{2,6}$")

PresumedCreditTax = Literal["IBS", "CBS"]
PresumedCreditChannel = Literal["documento", "evento"]
PresumedCreditStatus = Literal["appropriated", "partially_reversed", "fully_reversed"]


@dataclass(frozen=True, slots=True)
class PresumedCreditAppropriationInput:
    """Entrada determinística para apropriação de crédito presumido IBS/CBS."""

    document_access_key: str
    item_number: int
    tax_code: PresumedCreditTax
    c_cred_pres: str
    table_version: str
    normative_reference: str
    base_amount: Decimal
    credit_rate_pct: Decimal
    reviewed_by: str
    approval_reference: str
    # Canal da apropriacao: na propria NF (gCredPresOper) ou pelo evento 211110. A
    # tabela oficial cCredPres diz qual canal cada codigo admite (NT 2025.002, UB122-12).
    appropriation_channel: PresumedCreditChannel

    def validate(self) -> None:
        if self.appropriation_channel not in ("documento", "evento"):
            raise FiscalValidationError(
                "credito presumido exige o canal de apropriacao: documento ou evento"
            )
        if not isinstance(self.document_access_key, str) or not _ACCESS_KEY_RE.fullmatch(
            self.document_access_key
        ):
            raise FiscalValidationError("chave de acesso NF-e deve ter 44 digitos numericos")
        if type(self.item_number) is not int or self.item_number < 1 or self.item_number > 990:
            raise FiscalValidationError("numero do item NF-e deve estar entre 1 e 990")
        if self.tax_code not in {"IBS", "CBS"}:
            raise FiscalValidationError("tributo de credito presumido deve ser IBS ou CBS")
        if not isinstance(self.c_cred_pres, str) or not _CCREDPRES_RE.fullmatch(self.c_cred_pres):
            raise FiscalValidationError("codigo cCredPres invalido")
        for field_name, value in (
            ("table_version", self.table_version),
            ("normative_reference", self.normative_reference),
            ("reviewed_by", self.reviewed_by),
            ("approval_reference", self.approval_reference),
        ):
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise FiscalValidationError(f"credito presumido exige {field_name} explicito")
        if (
            not isinstance(self.base_amount, Decimal)
            or not self.base_amount.is_finite()
            or self.base_amount <= Decimal("0")
            or self.base_amount != self.base_amount.quantize(_CENT)
        ):
            raise FiscalValidationError("base de credito presumido deve ser positiva com 2 casas")
        if (
            not isinstance(self.credit_rate_pct, Decimal)
            or not self.credit_rate_pct.is_finite()
            or not Decimal("0") < self.credit_rate_pct <= _HUNDRED
            or self.credit_rate_pct != self.credit_rate_pct.quantize(_FOUR_DP)
        ):
            raise FiscalValidationError(
                "percentual de credito presumido deve estar em (0, 100] com 4 casas"
            )

    def calculate_credit_cents(self) -> int:
        self.validate()
        amount = (self.base_amount * self.credit_rate_pct / _HUNDRED).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
        cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
        if cents <= 0:
            raise FiscalValidationError("valor calculado de credito presumido deve ser positivo")
        return cents


@dataclass(frozen=True, slots=True)
class PresumedCreditReversalInput:
    """Entrada determinística para estorno total ou parcial de crédito presumido."""

    reversal_reference: str
    amount_cents: int
    reason: str
    reviewed_by: str

    def validate(self) -> None:
        for field_name, value in (
            ("reversal_reference", self.reversal_reference),
            ("reason", self.reason),
            ("reviewed_by", self.reviewed_by),
        ):
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise FiscalValidationError(f"estorno de credito presumido exige {field_name}")
        if type(self.amount_cents) is not int or self.amount_cents <= 0:
            raise FiscalValidationError("valor do estorno deve ser inteiro positivo em centavos")


@dataclass(frozen=True, slots=True)
class OfficialCCredPresEntry:
    """Registro oficial da tabela cCredPres (IT 2025.002 v.1.70 SVRS)."""

    code: str
    description: str
    lc_214_2025: str
    via_nf: bool
    via_event: bool
    allows_cbs: bool
    allows_ibs: bool
    ind_nfe: bool
    ind_nfce: bool


def load_official_ccredpres_catalog() -> dict[str, OfficialCCredPresEntry]:
    """Consulta resumida; a mesma planilha verificada governa a consulta completa."""
    rows = load_official_rtc_table("cCredPres", "1.70").sheets["cCredPres"]
    return {
        code: OfficialCCredPresEntry(
            code=code,
            description=str(row["Descrição"]),
            lc_214_2025=str(row["LC 214/2025"]),
            via_nf=row["Apropria via NF?"] == 1,
            via_event=row["Apropria via evento?"] == 1,
            allows_cbs=row["ind_gCBSCredPres"] == 1,
            allows_ibs=row["ind_gIBSCredPres"] == 1,
            ind_nfe=row["indNFe"] == 1,
            ind_nfce=row["indNFCe"] == 1,
        )
        for code, row in rows.items()
    }


def get_official_ccredpres_entry(code: str) -> OfficialCCredPresEntry:
    if not isinstance(code, str):
        raise FiscalValidationError("codigo cCredPres deve ser texto")
    catalog = load_official_ccredpres_catalog()
    normalized = code.strip().zfill(2) if code.strip().isdigit() else code.strip()
    entry = catalog.get(normalized)
    if entry is None:
        raise FiscalValidationError(
            f"codigo cCredPres {code!r} nao consta na tabela oficial IT 2025.002 v1.70"
        )
    return entry


def validate_official_ccredpres_eligibility(
    c_cred_pres: str, tax_code: PresumedCreditTax
) -> OfficialCCredPresEntry:
    """Verifica existência/tributo; sem prova de vigência ou direito ao crédito."""
    if tax_code not in ("IBS", "CBS"):
        raise FiscalValidationError("tributo de credito presumido invalido")
    entry = get_official_ccredpres_entry(c_cred_pres)
    if (tax_code == "CBS" and not entry.allows_cbs) or (tax_code == "IBS" and not entry.allows_ibs):
        raise FiscalValidationError(
            f"cCredPres {entry.code} nao admite apropriacao de {tax_code} "
            "na tabela oficial IT 2025.002 v1.70"
        )
    return entry
