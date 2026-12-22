"""R1-FOLHA-053/054/055: automatic employer-contribution profile by tax regime.

The monthly close used to receive ``Terms`` (CPP, RAT, FAP, terceiros) typed by
hand. This module resolves them from the employer's regime and the competence,
so the same rule set serves every client without code changes per tenant. Each
rate below cites the official text it was transcribed from; nothing is inferred
by AI and a case the texts do not settle fails closed (``RegimeUnavailable``).

Sources (read on 22/12/2026):

- Lei 8.212/1991, art. 22, I and III (20%), II (RAT 1/2/3%) and §1º (+2,5% for
  banks and similar institutions).
- LC 123/2006: art. 13, VI and §3º (CPP inside the DAS; other federal
  contributions, terceiros included, waived), art. 18 §5º-C (annex IV pays CPP
  "segundo a legislação prevista para os demais contribuintes"), art. 18
  §§5º-J/5º-M (Fator R, 28%), art. 18-C §1º, III (MEI: 3% on the salary of the
  single employee).
- Lei 12.546/2011, art. 9º-A, as written by Lei 14.973/2024 (CPRB transition):
  2025 80% CPRB + 25% of art. 22 I/III; 2026 60% + 50%; 2027 40% + 75%; from
  2028 the payroll contribution is whole again. §1º: no payroll contribution on
  the 13º salary in 2025-2027. Lei 14.973/2024 art. 4º: the option needs a
  commitment to keep, each year, an average headcount of at least 75% of the
  previous year; a breach removes the CPRB from the following year.
- LC 187/2021, art. 4º: certified beneficent entities (CEBAS) are immune to the
  contributions of CF art. 195, I, III and IV and art. 239.
- eSocial S-1.3 (NT 08/2026), Tabela 04 (FPAS/Terceiros): terceiros totals per
  FPAS; FPAS 639 0,00%; FPAS 604 2,7% (rural payroll); FPAS 744 revenue-based
  contribution of the rural producer: PF 1,2% + GILRAT 0,1% + SENAR 0,2%, PJ and
  agroindústria 1,7% + 0,1% + 0,25%.

Money in integer cents, rates in basis points, no floats.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from fractions import Fraction
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.tax.monthly_payroll import Terms
from kordena_fiscal.tax.quarterly_simulation import rounded
from kordena_fiscal.tax.simples_nacional import FACTOR_R_THRESHOLD

Cents = Annotated[int, Field(ge=0, le=10**14)]
Year = Annotated[int, Field(ge=2020, le=2100)]


class RegimeUnavailable(ValueError):
    """The official texts do not settle this profile: nothing is calculated."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Regime(StrEnum):
    SIMPLES = "simples"
    MEI = "mei"
    PRESUMIDO = "presumido"
    REAL = "real"
    CEBAS = "cebas"
    RURAL_PF = "rural_pf"
    RURAL_PJ = "rural_pj"


# --- CPRB transition (Lei 12.546/2011 art. 9º-A, Lei 14.973/2024) -------------

# year -> (share of the CPRB rate, share of the art. 22 I/III payroll rate), bps.
CPRB_TRANSITION = {2025: (8000, 2500), 2026: (6000, 5000), 2027: (4000, 7500)}
FULL_PAYROLL_BPS = 2000
FINANCIAL_ADDITIONAL_BPS = 250
HEADCOUNT_FLOOR = Fraction(75, 100)


def cprb_payroll_bps(year: int) -> int:
    """CPP rate on the payroll of a company that kept the CPRB in ``year``.

    5% (2025), 10% (2026), 15% (2027): the share of art. 9º-A, alínea "b",
    applied to the 20% of Lei 8.212 art. 22, I and III. From 2028 the CPRB no
    longer exists and the payroll contribution is whole; before 2025 the
    substitution was total and is out of the parameter coverage.
    """
    if year >= 2028:
        return FULL_PAYROLL_BPS
    if year not in CPRB_TRANSITION:
        raise RegimeUnavailable("CPRB_YEAR_OUT_OF_SCOPE")
    return FULL_PAYROLL_BPS * CPRB_TRANSITION[year][1] // 10000


def cprb_revenue_bps(sector_bps: int, year: int) -> int:
    """CPRB effectively due on gross revenue: the sector rate times the year share."""
    if year not in CPRB_TRANSITION:
        raise RegimeUnavailable("CPRB_NOT_AVAILABLE")
    return sector_bps * CPRB_TRANSITION[year][0] // 10000


def cprb_revenue_due(revenue: int, sector_bps: int, year: int) -> int:
    """Integration point for the CPRB guide (DCTFWeb): revenue in cents."""
    if type(revenue) is not int or revenue < 0:
        raise ValueError("revenue in non-negative cents")
    return rounded(Fraction(revenue * sector_bps * CPRB_TRANSITION.get(year, (0, 0))[0], 10**8))


class YearAverage(ContractModel):
    year: Year
    # Average number of employees x100 (integer: 12,50 employees -> 1250).
    average_x100: Annotated[int, Field(ge=0, le=10**9)]
    evidence: Ref


class Headcount(ContractModel):
    """Lei 14.973/2024, art. 4º: commitment term and yearly averages."""

    term: Ref
    averages: list[YearAverage] = Field(max_length=10)

    @model_validator(mode="after")
    def _distinct(self) -> Self:
        if len({a.year for a in self.averages}) != len(self.averages):
            raise ValueError("one average per year")
        return self

    def keeps_cprb(self, year: int) -> bool:
        """The CPRB of ``year`` is lost when year-1 fell below 75% of year-2."""
        if year <= 2025:
            return True
        by_year = {a.year: a.average_x100 for a in self.averages}
        if year - 1 not in by_year or year - 2 not in by_year:
            raise RegimeUnavailable("CPRB_HEADCOUNT_EVIDENCE")
        return Fraction(by_year[year - 1]) >= HEADCOUNT_FLOOR * by_year[year - 2]


class Cprb(ContractModel):
    sector_bps: Annotated[int, Field(ge=100, le=450)]
    sector_review: Ref
    headcount: Headcount


# --- FPAS / terceiros (eSocial Tabela 04, S-1.3 NT 08/2026) --------------------

# Default company total ("TOTAL" line) per FPAS, in bps. Codes whose total the
# table splits by agreement or cooperative stay out: they need the company's
# reviewed code (``ThirdParty`` below), never a guess.
FPAS_THIRD_PARTY = {
    "507": 580,
    "515": 580,
    "523": 270,
    "531": 520,
    "540": 520,
    "558": 520,
    "566": 450,
    "574": 450,
    "604": 270,
    "612": 580,
    "620": 250,
    "639": 0,
    "647": 450,
    "680": 520,
    "736": 270,
    "787": 520,
    "795": 770,
    "825": 520,
    "833": 580,
}


class ThirdParty(ContractModel):
    """Reviewed terceiros code (e.g. SESI/SENAI agreement, cooperative)."""

    code: Annotated[str, Field(pattern=r"^[0-9]{4}$")]
    bps: Annotated[int, Field(ge=0, le=1000)]
    review: Ref


class Rat(ContractModel):
    rat_bps: Literal[100, 200, 300]
    fap_10000: Annotated[int, Field(ge=5000, le=20000)]
    review: Ref


class FactorR(ContractModel):
    """LC 123 art. 18 §§5º-J/5º-M: payroll and revenue of the last 12 months."""

    payroll_12m: Cents
    revenue_12m: Annotated[int, Field(gt=0, le=10**14)]
    evidence: Ref


class Certification(ContractModel):
    """CEBAS act (LC 187/2021) with its validity."""

    act: Ref
    valid_from: date
    valid_until: date


class RegimeProfile(ContractModel):
    regime: Regime
    review: Ref
    # Simples Nacional: annex of the payroll activity (factor_r resolves III/V).
    annex: Literal["I", "II", "III", "IV", "V", "factor_r"] | None = None
    factor_r: FactorR | None = None
    fpas: Annotated[str, Field(pattern=r"^[0-9]{3}$")] | None = None
    third_party: ThirdParty | None = None
    rat: Rat | None = None
    financial_institution: bool = False
    cprb: Cprb | None = None
    certification: Certification | None = None
    rural_option: Literal["revenue", "payroll"] | None = None

    @model_validator(mode="after")
    def _shape(self) -> Self:
        simples = self.regime is Regime.SIMPLES
        rural = self.regime in (Regime.RURAL_PF, Regime.RURAL_PJ)
        if simples != (self.annex is not None):
            raise ValueError("annex only and always for the Simples Nacional")
        if (self.annex == "factor_r") != (self.factor_r is not None):
            raise ValueError("factor R facts only for the factor R activity")
        if (self.regime is Regime.CEBAS) != (self.certification is not None):
            raise ValueError("CEBAS certification only and always for CEBAS")
        if rural != (self.rural_option is not None):
            raise ValueError("rural option only and always for the rural producer")
        if self.cprb is not None and self.regime not in (Regime.PRESUMIDO, Regime.REAL):
            raise ValueError("CPRB only for Lucro Presumido or Real")
        if self.financial_institution and self.regime not in (Regime.PRESUMIDO, Regime.REAL):
            raise ValueError("the financial additional only for Lucro Presumido or Real")
        return self


@dataclass(frozen=True)
class Resolution:
    terms: Terms
    annex: str | None
    basis: tuple[str, ...]
    christmas_cpp_exempt: bool


def _rat(profile: RegimeProfile) -> Rat:
    if profile.rat is None:
        raise RegimeUnavailable("RAT_FAP_REQUIRED")
    return profile.rat


def _third_party(profile: RegimeProfile) -> int:
    if profile.third_party is not None:
        return profile.third_party.bps
    if profile.fpas is None or profile.fpas not in FPAS_THIRD_PARTY:
        raise RegimeUnavailable("FPAS_NOT_PINNED")
    return FPAS_THIRD_PARTY[profile.fpas]


def simples_annex(profile: RegimeProfile) -> str:
    if profile.annex != "factor_r":
        assert profile.annex is not None
        return profile.annex
    assert profile.factor_r is not None
    share = Fraction(profile.factor_r.payroll_12m, profile.factor_r.revenue_12m)
    return "III" if share >= FACTOR_R_THRESHOLD else "V"


def resolve(profile: RegimeProfile, competence: date) -> Resolution:
    """Employer contributions for ``competence`` (first day of the month)."""
    year = competence.year
    regime = profile.regime
    basis: tuple[str, ...]
    if regime is Regime.SIMPLES:
        annex = simples_annex(profile)
        if annex == "IV":
            rat = _rat(profile)
            terms = Terms(
                review=profile.review,
                cpp_bps=FULL_PAYROLL_BPS,
                rat_bps=rat.rat_bps,
                fap_10000=rat.fap_10000,
                third_party_bps=0,
            )
            basis = ("LC 123 art. 18 §5º-C (CPP fora do DAS)", "LC 123 art. 13 §3º")
        else:
            terms = Terms(
                review=profile.review, cpp_bps=0, third_party_bps=0, rat_bps=0, fap_10000=10000
            )
            basis = ("LC 123 art. 13 VI (CPP no DAS)", "LC 123 art. 13 §3º")
        return Resolution(terms, annex, basis, False)
    if regime is Regime.MEI:
        terms = Terms(
            review=profile.review, cpp_bps=300, third_party_bps=0, rat_bps=0, fap_10000=10000
        )
        return Resolution(terms, None, ("LC 123 art. 18-C §1º III (3%)",), False)
    if regime is Regime.CEBAS:
        cert = profile.certification
        assert cert is not None
        last = competence.replace(day=28)
        if not cert.valid_from <= competence or cert.valid_until < last:
            raise RegimeUnavailable("CEBAS_NOT_VALID")
        terms = Terms(
            review=profile.review, cpp_bps=0, third_party_bps=0, rat_bps=0, fap_10000=10000
        )
        return Resolution(
            terms, None, ("LC 187/2021 art. 4º", "eSocial Tabela 04 FPAS 639 (0,00%)"), False
        )
    if regime in (Regime.RURAL_PF, Regime.RURAL_PJ):
        if profile.rural_option != "revenue":
            # Lei 8.212 art. 25 §13 allows the payroll option; its terceiros and SENAR
            # on the payroll are not in the pinned table, so it waits for review.
            raise RegimeUnavailable("RURAL_PAYROLL_OPTION_REVIEW")
        terms = Terms(
            review=profile.review,
            cpp_bps=0,
            third_party_bps=FPAS_THIRD_PARTY["604"],
            individual_cpp_bps=FULL_PAYROLL_BPS,
            rat_bps=0, fap_10000=10000,
        )
        basis = (
            "Lei 8.212 art. 25 (substitui art. 22 I e II)",
            "eSocial Tabela 04 FPAS 604 (2,7%)",
            "Lei 8.212 art. 22 III (contribuinte individual)",
        )
        return Resolution(terms, None, basis, False)
    # Lucro Presumido / Lucro Real.
    rat = _rat(profile)
    cpp = FULL_PAYROLL_BPS
    basis = ("Lei 8.212 art. 22 I, II e III",)
    exempt = False
    if profile.cprb is not None and year < 2028:
        if not profile.cprb.headcount.keeps_cprb(year):
            raise RegimeUnavailable("CPRB_LOST_HEADCOUNT")
        cpp = cprb_payroll_bps(year)
        exempt = True
        basis += ("Lei 12.546 art. 9º-A (Lei 14.973/2024)", "Lei 14.973/2024 art. 4º")
    if profile.financial_institution:
        cpp += FINANCIAL_ADDITIONAL_BPS
        basis += ("Lei 8.212 art. 22 §1º (+2,5%)",)
    terms = Terms(
        review=profile.review,
        cpp_bps=cpp,
        rat_bps=rat.rat_bps,
        fap_10000=rat.fap_10000,
        third_party_bps=_third_party(profile),
    )
    return Resolution(terms, None, (*basis, "eSocial Tabela 04 (FPAS)"), exempt)


def christmas_terms(terms: Terms, exempt: bool) -> Terms:
    """Lei 12.546 art. 9º-A §1º: in 2025-2027 the CPRB company pays no CPP on the 13º."""
    if not exempt:
        return terms
    return terms.model_copy(update=dict(cpp_bps=0, individual_cpp_bps=None))


# --- Rural producer on revenue (FPAS 744, eSocial Tabela 04) -------------------

RURAL_REVENUE = {
    Regime.RURAL_PF: dict(previdencia=120, gilrat=10, senar=20),
    Regime.RURAL_PJ: dict(previdencia=170, gilrat=10, senar=25),
}


def rural_revenue_due(revenue: int, regime: Regime) -> dict[str, int]:
    """Contribution on the gross revenue of the rural production (S-1260).

    Each part is applied separately and truncated after the second decimal, as
    the eSocial totalizers do; the producer, the acquirer or the cooperative is
    the one who collects, as Tabela 04 FPAS 744 describes.
    """
    if regime not in RURAL_REVENUE:
        raise RegimeUnavailable("RURAL_REGIME_REQUIRED")
    if type(revenue) is not int or revenue < 0:
        raise ValueError("revenue in non-negative cents")
    parts = {k: revenue * bps // 10000 for k, bps in RURAL_REVENUE[regime].items()}
    return {**parts, "total": sum(parts.values())}
