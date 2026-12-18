"""Regras determinísticas de Cesta Básica Nacional (0%) e reduções 30%/60% IBS/CBS (A8).

LC 214/2025:
- Cesta Básica Nacional de Alimentos: redução de 100% (alíquota efetiva zero).
- Regimes diferenciados com redução de 60% (alimentos selecionados, saúde, educação, etc.).
- Profissões regulamentadas / regimes diferenciados com redução de 30%.

Segurança (V3):
- A elegibilidade NÃO pode ser autodeclarada por booleano de payload externo.
- Exige `ReviewedRtcReductionAuthority` emitida no backend com selo determinístico
  SHA-256 (`authority_seal`) vinculado à regra revisada / `TaxDecision`.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Literal

from kordena_fiscal.domain import FiscalValidationError

if TYPE_CHECKING:
    from .models import TaxDecision

_FOUR_DP = Decimal("0.0001")
_HUNDRED = Decimal("100")
_CCLASS_RE = re.compile(r"^[0-9]{6}$")
_SEAL_RE = re.compile(r"^[0-9a-f]{64}$")

ReductionCategory = Literal[
    "cesta_basica_nacional_zero",
    "reducao_60_pct",
    "reducao_30_pct",
]

ALLOWED_REDUCTION_PERCENTAGES: dict[ReductionCategory, Decimal] = {
    "cesta_basica_nacional_zero": Decimal("100.0000"),
    "reducao_60_pct": Decimal("60.0000"),
    "reducao_30_pct": Decimal("30.0000"),
}

ALLOWED_REDUCTION_VALUES: frozenset[Decimal] = frozenset(ALLOWED_REDUCTION_PERCENTAGES.values())


def _compute_authority_seal(
    *,
    c_class_trib: str,
    category: ReductionCategory,
    reduction_pct: Decimal,
    legal_basis: str,
    reviewed_by: str,
    approval_reference: str,
    rule_id: str,
) -> str:
    payload = json.dumps(
        {
            "approval_reference": approval_reference.strip(),
            "c_class_trib": c_class_trib,
            "category": category,
            "legal_basis": legal_basis.strip(),
            "reduction_pct": f"{reduction_pct.quantize(_FOUR_DP):.4f}",
            "reviewed_by": reviewed_by.strip(),
            "rule_id": rule_id.strip(),
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class ReviewedRtcReductionAuthority:
    """Autoridade de elegibilidade selada pelo backend (nunca por booleano de cliente)."""

    c_class_trib: str
    category: ReductionCategory
    reduction_pct: Decimal
    legal_basis: str
    reviewed_by: str
    approval_reference: str
    rule_id: str
    authority_seal: str

    def __post_init__(self) -> None:
        if not isinstance(self.c_class_trib, str) or not _CCLASS_RE.fullmatch(self.c_class_trib):
            raise FiscalValidationError("autoridade RTC exige cClassTrib de 6 digitos")
        if self.category not in ALLOWED_REDUCTION_PERCENTAGES:
            raise FiscalValidationError(f"categoria de reducao RTC invalida: {self.category}")
        expected_pct = ALLOWED_REDUCTION_PERCENTAGES[self.category]
        if (
            not isinstance(self.reduction_pct, Decimal)
            or self.reduction_pct.quantize(_FOUR_DP) != expected_pct
        ):
            raise FiscalValidationError(
                f"percentual de reducao {self.reduction_pct} diverge da categoria {self.category}"
            )
        for field_name, value in (
            ("legal_basis", self.legal_basis),
            ("reviewed_by", self.reviewed_by),
            ("approval_reference", self.approval_reference),
            ("rule_id", self.rule_id),
        ):
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise FiscalValidationError(f"autoridade RTC exige {field_name} nao vazio")
        if not isinstance(self.authority_seal, str) or not _SEAL_RE.fullmatch(self.authority_seal):
            raise FiscalValidationError("selo criptografico da autoridade RTC invalido")
        expected_seal = _compute_authority_seal(
            c_class_trib=self.c_class_trib,
            category=self.category,
            reduction_pct=expected_pct,
            legal_basis=self.legal_basis,
            reviewed_by=self.reviewed_by,
            approval_reference=self.approval_reference,
            rule_id=self.rule_id,
        )
        if self.authority_seal != expected_seal:
            raise FiscalValidationError(
                "selo de elegibilidade RTC nao confere com a autoridade de backend"
            )

    @classmethod
    def issue_backend(
        cls,
        *,
        c_class_trib: str,
        category: ReductionCategory,
        legal_basis: str,
        reviewed_by: str,
        approval_reference: str,
        rule_id: str,
    ) -> ReviewedRtcReductionAuthority:
        if category not in ALLOWED_REDUCTION_PERCENTAGES:
            raise FiscalValidationError(f"categoria de reducao RTC invalida: {category}")
        pct = ALLOWED_REDUCTION_PERCENTAGES[category]
        seal = _compute_authority_seal(
            c_class_trib=c_class_trib,
            category=category,
            reduction_pct=pct,
            legal_basis=legal_basis,
            reviewed_by=reviewed_by,
            approval_reference=approval_reference,
            rule_id=rule_id,
        )
        return cls(
            c_class_trib=c_class_trib,
            category=category,
            reduction_pct=pct,
            legal_basis=legal_basis,
            reviewed_by=reviewed_by,
            approval_reference=approval_reference,
            rule_id=rule_id,
            authority_seal=seal,
        )

    @classmethod
    def from_tax_decision(
        cls,
        decision: TaxDecision,
        *,
        category: ReductionCategory,
        legal_basis: str,
        reviewed_by: str,
        approval_reference: str,
    ) -> ReviewedRtcReductionAuthority:
        c_class_trib = decision.outcome.ibs_cbs_classification_code
        if not isinstance(c_class_trib, str) or not _CCLASS_RE.fullmatch(c_class_trib):
            raise FiscalValidationError(
                "TaxDecision nao possui cClassTrib valido para autoridade de reducao RTC"
            )
        return cls.issue_backend(
            c_class_trib=c_class_trib,
            category=category,
            legal_basis=legal_basis,
            reviewed_by=reviewed_by,
            approval_reference=approval_reference,
            rule_id=decision.rule_id,
        )


def compute_effective_rate(nominal_rate: Decimal, reduction_pct: Decimal) -> Decimal:
    """Calcula alíquota efetiva com 4 casas decimais: nominal * (1 - reducao/100)."""
    if not isinstance(nominal_rate, Decimal) or not nominal_rate.is_finite() or nominal_rate < 0:
        raise FiscalValidationError("aliquota nominal RTC invalida")
    if (
        not isinstance(reduction_pct, Decimal)
        or not reduction_pct.is_finite()
        or not Decimal("0") <= reduction_pct <= _HUNDRED
    ):
        raise FiscalValidationError("percentual de reducao RTC fora do intervalo [0, 100]")
    factor = (_HUNDRED - reduction_pct) / _HUNDRED
    return (nominal_rate * factor).quantize(_FOUR_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class RtcReductionRule:
    """Regra validada de redução RTC (Cesta Básica 100%, 60% ou 30%)."""

    c_class_trib: str
    cst: str
    category: ReductionCategory
    reduction_pct: Decimal
    authority: ReviewedRtcReductionAuthority

    def validate(self) -> None:
        if not isinstance(self.authority, ReviewedRtcReductionAuthority):
            raise FiscalValidationError(
                "reducao RTC exige ReviewedRtcReductionAuthority emitida pelo backend"
            )
        if self.cst != "200":
            raise FiscalValidationError("reducao de aliquota IBS/CBS exige CST 200")
        if not isinstance(self.c_class_trib, str) or not self.c_class_trib.startswith("200"):
            raise FiscalValidationError("cClassTrib de reducao deve pertencer ao CST 200")
        if self.authority.c_class_trib != self.c_class_trib:
            raise FiscalValidationError("cClassTrib diverge da autoridade revisada")
        if self.authority.category != self.category:
            raise FiscalValidationError("categoria de reducao diverge da autoridade revisada")
        expected = ALLOWED_REDUCTION_PERCENTAGES[self.category]
        if self.reduction_pct.quantize(_FOUR_DP) != expected:
            raise FiscalValidationError("percentual de reducao diverge do teto legal da categoria")

    def effective_rates(
        self,
        *,
        ibs_uf_nominal: Decimal,
        ibs_mun_nominal: Decimal,
        cbs_nominal: Decimal,
    ) -> tuple[Decimal, Decimal, Decimal]:
        self.validate()
        return (
            compute_effective_rate(ibs_uf_nominal, self.reduction_pct),
            compute_effective_rate(ibs_mun_nominal, self.reduction_pct),
            compute_effective_rate(cbs_nominal, self.reduction_pct),
        )


def validate_nfe_rtc_reduction_policy(
    *,
    rtc_cst: str,
    c_class_trib: str,
    uf_reduction: Decimal,
    municipal_reduction: Decimal,
    cbs_reduction: Decimal,
    authority: ReviewedRtcReductionAuthority | None = None,
) -> None:
    """Valida coerência de reduções IBS/CBS no motor de cálculo NF-e."""
    if rtc_cst != "200":
        raise FiscalValidationError("reducoes RTC so sao permitidas no CST 200")
    if not isinstance(c_class_trib, str) or not c_class_trib.startswith("200"):
        raise FiscalValidationError("cClassTrib de reducao deve iniciar com 200")
    for label, value in (
        ("IBS UF", uf_reduction),
        ("IBS Municipal", municipal_reduction),
        ("CBS", cbs_reduction),
    ):
        if (
            not isinstance(value, Decimal)
            or not value.is_finite()
            or value <= Decimal("0")
            or value > _HUNDRED
        ):
            raise FiscalValidationError(f"reducao {label} fora do intervalo permitido (0, 100]")
    if authority is not None:
        if not isinstance(authority, ReviewedRtcReductionAuthority):
            raise FiscalValidationError(
                "autoridade de reducao RTC deve ser ReviewedRtcReductionAuthority"
            )
        if authority.c_class_trib != c_class_trib:
            raise FiscalValidationError("autoridade de reducao RTC nao corresponde ao cClassTrib")
        expected = authority.reduction_pct.quantize(_FOUR_DP)
        for value in (uf_reduction, municipal_reduction, cbs_reduction):
            if value.quantize(_FOUR_DP) != expected:
                raise FiscalValidationError(
                    "percentuais de reducao NF-e divergem da autoridade revisada"
                )
