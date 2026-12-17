"""R1-RTC: versioned legal transition of the legacy consumption taxes (2026-2033).

Single authority for *when* PIS/Cofins, ICMS and ISS stop or shrink. It holds no
tax rate: only the constitutional fractions and dates, each with its provision
and source. Callers must fail closed outside what is published here.

Sources (official, consulted 17 Dec 2026, research cut-off 17 Dec 2026):
- EC 132/2023, ADCT arts. 126 (PIS/Cofins extinct from 2027), 128 (ICMS/ISS at
  9/10, 8/10, 7/10, 6/10 of the rates fixed in law in 2029-2032; §1 benefits
  reduced in the same proportion) and 129 (ICMS/ISS extinct from 2033).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from kordena_fiscal.domain import FiscalValidationError

SCHEDULE_VERSION = "nfcore.rtc-transition/2026-12-17-v1"
EC132_SOURCE = (
    "https://www.planalto.gov.br/ccivil_03/constituicao/Emendas/Emc/Emc132.htm"
)
LC224_SOURCE = "https://legis.senado.leg.br/norma/41886467/publicacao/41889674"

PIS_COFINS_EXTINCTION = date(2027, 1, 1)
# ADCT art. 126, III, a: IPI rates at zero from 2027 (ZFM-incentivised excepted).
IPI_ZERO_RATE_START = date(2027, 1, 1)
# LC 224/2025, art. 14: art. 4 produces effects on 1 Jan 2026 (III) or, for taxes
# under CF art. 150, III, c (noventena), on 1 Apr 2026 (I). Which one applies is a
# reviewed input per benefit; it is never inferred here.
LC224_STANDARD_EFFECTS = date(2026, 1, 1)
LC224_TIMELINESS_EFFECTS = date(2026, 4, 1)
ICMS_ISS_REDUCTION_START = date(2029, 1, 1)
ICMS_ISS_EXTINCTION = date(2033, 1, 1)
# ADCT art. 128, caput: tenths of the rates fixed in each tax's own law. Kept as
# written in the Constitution ("8/10", not "4/5") so evidence reads like the text.
ADCT128_TENTHS: dict[int, int] = {2029: 9, 2030: 8, 2031: 7, 2032: 6}
ADCT128_FACTORS: dict[int, Fraction] = {
    year: Fraction(tenths, 10) for year, tenths in ADCT128_TENTHS.items()
}
LegacyTax = Literal["PIS_COFINS", "ICMS", "ISS"]
_TAXES = frozenset({"PIS_COFINS", "ICMS", "ISS"})


@dataclass(frozen=True, slots=True)
class LegacyTaxPosition:
    tax: str
    competence: date
    status: Literal["full", "reduced", "extinct"]
    factor: Fraction | None
    legal_basis: str
    reason_code: str

    def as_json(self) -> dict[str, object]:
        return {
            "tax": self.tax, "competence": self.competence.isoformat(),
            "status": self.status,
            "factor": None if self.factor is None else
            f"{ADCT128_TENTHS[self.competence.year]}/10",
            "rate_reference": "aliquota_fixada_em_lei" if self.status == "reduced" else None,
            "legal_basis": self.legal_basis, "source": EC132_SOURCE,
            "schedule_version": SCHEDULE_VERSION,
        }


def legacy_tax_position(tax: str, competence: date) -> LegacyTaxPosition:
    """Where a legacy tax stands at a competence; unknown taxes are refused."""
    if type(competence) is not date:
        raise FiscalValidationError("RTC transition requires a competence date")
    if tax not in _TAXES:
        raise FiscalValidationError(
            f"tributo {tax!r} sem cronograma RTC versionado em {SCHEDULE_VERSION}; "
            "cadastre a norma oficial antes de calcular"
        )
    if tax == "PIS_COFINS":
        if competence < PIS_COFINS_EXTINCTION:
            return LegacyTaxPosition(tax, competence, "full", None,
                                     "EC 132/2023, ADCT art. 126", "legacy_tax_in_force")
        return LegacyTaxPosition(tax, competence, "extinct", None,
                                 "EC 132/2023, ADCT art. 126, II",
                                 "pis_cofins_extinct_from_2027_adct_126")
    if competence < ICMS_ISS_REDUCTION_START:
        return LegacyTaxPosition(tax, competence, "full", None,
                                 "EC 132/2023, ADCT art. 128", "legacy_tax_in_force")
    if competence < ICMS_ISS_EXTINCTION:
        return LegacyTaxPosition(
            tax, competence, "reduced", ADCT128_FACTORS[competence.year],
            "EC 132/2023, ADCT art. 128",
            f"{tax.lower()}_adct128_{competence.year}_"
            f"{ADCT128_TENTHS[competence.year]}_10",
        )
    return LegacyTaxPosition(tax, competence, "extinct", None,
                             "EC 132/2023, ADCT art. 129",
                             f"{tax.lower()}_extinct_from_2033_adct_129")


def adct128_tag(year: int) -> str:
    """The one declaration a reviewed rule carries when its ICMS/ISS rate is reduced."""
    tenths = ADCT128_TENTHS.get(year)
    if tenths is None:
        raise FiscalValidationError(
            f"ADCT art. 128 só reduz ICMS/ISS de 2029 a 2032; {year} não tem fator"
        )
    return f"adct128-{year}-{tenths}/10"


def adct128_reduced_rate(law_rate: Decimal, tax: str, competence: date) -> Decimal:
    """Rate for 2029-2032 from the rate fixed in law (never from a reduced rate).

    The result must be exact at 4 decimals; rounding is a legal choice that no
    reviewed source here makes, so an inexact product is refused.
    """
    position = legacy_tax_position(tax, competence)
    if tax == "PIS_COFINS" or position.status != "reduced" or position.factor is None:
        raise FiscalValidationError(
            f"{tax} em {competence.isoformat()} não está na redução do ADCT art. 128 "
            f"(situação: {position.status}); use a alíquota da regra vigente"
        )
    if (not isinstance(law_rate, Decimal) or not law_rate.is_finite()
            or not 0 < law_rate <= 100):
        raise FiscalValidationError("alíquota fixada em lei deve ser Decimal entre 0 e 100")
    reduced = law_rate * position.factor.numerator / position.factor.denominator
    if reduced != reduced.quantize(Decimal("0.0001")):
        raise FiscalValidationError(
            "redução do ADCT art. 128 não é exata em 4 casas; arredondamento exige norma"
        )
    return reduced.quantize(Decimal("0.0001"))
