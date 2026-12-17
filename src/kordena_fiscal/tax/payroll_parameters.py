"""R1-FOLHA: versioned, sourced payroll parameters selected by competence.

Every monetary payroll table (INSS employee bands and ceiling, IRRF monthly
table, dependant and simplified deductions, the 2026 IRRF reduction of Lei
15.270/2025) lives here as an immutable version with an explicit validity
window and the official source it was transcribed from.

Rules (Master v4.2, bloco R1-FOLHA):
- selection is by competence (first day of the month) and never by "today";
- a competence with no official version fails closed (ParametersUnavailable);
- versions never overlap and are never edited in place: a correction is a new
  version with its own source, so prior closes stay reproducible;
- synthetic versions exist only for tests, are flagged ``synthetic=True`` and
  can never be selected from the official registry.

Money in integer cents, rates in basis points. No AI or inferred value is a
normative source here.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction


class ParametersUnavailable(ValueError):
    """No official payroll parameter version covers the competence."""

    def __init__(self, competence: date) -> None:
        super().__init__(f"PAYROLL_PARAMETERS_UNAVAILABLE:{competence.isoformat()}")
        self.competence = competence


@dataclass(frozen=True)
class Source:
    rule: str
    norm: str
    url: str
    published: str
    retrieved: str
    note: str = ""


@dataclass(frozen=True)
class Reduction:
    """Monthly IRRF reduction (Lei 15.270/2025): full up to ``full_until``,
    linear ``constant - factor * gross`` up to ``zero_from``, zero after."""

    full_until: int
    full_amount: int
    constant: int
    factor: Fraction
    zero_from: int


@dataclass(frozen=True)
class PayrollParameters:
    version: str
    engine_label: str
    valid_from: date
    valid_until: date
    inss_bands: tuple[tuple[int, int], ...]
    irrf_bands: tuple[tuple[int, int, int], ...]
    dependent_deduction: int
    simplified_deduction: int
    reduction: Reduction | None
    sources: tuple[Source, ...]
    minimum_irrf: int = 1000
    individual_rate_bps: int = 1100
    fgts_bps: int = 800
    apprentice_fgts_bps: int = 200
    # R1-FOLHA-014/015/016: zero means "not available" and fails closed where used.
    minimum_wage: int = 0
    family_quota: int = 0
    family_limit: int = 0
    consigned_loan_bps: int = 3500
    consigned_card_bps: int = 500
    synthetic: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ceiling(self) -> int:
        return self.inss_bands[-1][0]

    def covers(self, competence: date) -> bool:
        return self.valid_from <= competence <= self.valid_until

    def describe(self) -> dict[str, object]:
        """Traceability record stored next to every close."""
        return {
            "version": self.version,
            "valid_from": self.valid_from.isoformat(),
            "valid_until": self.valid_until.isoformat(),
            "synthetic": self.synthetic,
            "sources": [
                {"rule": s.rule, "norm": s.norm, "url": s.url, "retrieved": s.retrieved}
                for s in self.sources
            ],
        }


def _check(p: PayrollParameters) -> PayrollParameters:
    if p.valid_from.day != 1 or p.valid_until < p.valid_from:
        raise ValueError(f"invalid validity window {p.version}")
    previous = 0
    for limit, rate in p.inss_bands:
        if limit <= previous or not 0 < rate <= 10000:
            raise ValueError(f"invalid INSS bands {p.version}")
        previous = limit
    thresholds = [t for t, _, _ in p.irrf_bands]
    if thresholds != sorted(thresholds, reverse=True) or thresholds[-1] != -1:
        raise ValueError(f"invalid IRRF bands {p.version}")
    unsourced = not p.sources or any(not s.url.startswith("https://") for s in p.sources)
    if not p.synthetic and unsourced:
        raise ValueError(f"official version without official source {p.version}")
    if p.synthetic and not p.version.startswith("SYNTHETIC-"):
        raise ValueError("synthetic versions must be labelled SYNTHETIC-")
    return p


_RFB_2026 = Source(
    rule="IRRF mensal, dedução por dependente, desconto simplificado e redução 2026",
    norm="Lei 15.191/2025 (tabela) e Lei 15.270/2025 (redução)",
    url="https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026",
    published="2026-01",
    retrieved="2026-12-17",
)
_RFB_2025 = Source(
    rule="IRRF mensal 2025 (jan-abr Lei 14.848/2024; a partir de mai Lei 15.191/2025)",
    norm="Lei 14.848/2024; Lei 15.191/2025",
    url="https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2025",
    published="2025",
    retrieved="2026-12-17",
)
_L15270 = Source(
    rule="Redução mensal do IRRF a partir de janeiro de 2026",
    norm="Lei 15.270/2025",
    url="https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm",
    published="2025-11",
    retrieved="2026-12-17",
)
_INSS_2026 = Source(
    rule="Tabela de contribuição do segurado empregado, doméstico e avulso; teto",
    norm="Portaria Interministerial MPS/MF nº 13, de 09/01/2026",
    url="https://www.gov.br/inss/pt-br/direitos-e-deveres/inscricao-e-contribuicao/tabela-de-contribuicao-mensal/",
    published="2026-01-09",
    retrieved="2026-12-17",
)
_INSS_2025 = Source(
    rule="Tabela de contribuição do segurado empregado, doméstico e avulso; teto 2025",
    norm="Portaria Interministerial MPS/MF nº 6, de 10/01/2025",
    url="https://www.gov.br/inss/pt-br/noticias/confira-como-ficaram-as-aliquotas-de-contribuicao-ao-inss",
    published="2025-01-13",
    retrieved="2026-12-17",
    note=(
        "Página oficial do INSS; o PDF da portaria no DOU não pôde ser baixado do ambiente"
        " (proxy). A página do INSS aponta, por engano, para a portaria de 2023 no link."
    ),
)
_FAMILY_2026 = Source(
    rule="Salário-família (cota e limite de remuneração) e piso do salário de contribuição 2026",
    norm="Portaria Interministerial MPS/MF nº 13, de 09/01/2026, arts. 2º e 4º",
    url="https://agenciagov.ebc.com.br/noticias/202601/beneficios-com-valor-acima-do-salario-minimo-sao-reajustados-em-3-9",
    published="2026-01-12",
    retrieved="2026-12-17",
    note=(
        "Cota R$ 67,54; remuneração até R$ 1.980,38; piso igual ao salário mínimo R$ 1.621,00."
        " Fonte: Agência Gov (EBC); DOU de 12/01/2026."
    ),
)
_FAMILY_2025 = Source(
    rule="Salário-família (cota e limite de remuneração) e piso do salário de contribuição 2025",
    norm="Portaria Interministerial MPS/MF nº 6, de 10/01/2025, arts. 2º e 4º",
    url="https://www.gov.br/previdencia/pt-br/assuntos/rpps/legislacao-dos-rpps/2025/PortariaInterministerialMPSMFn6de10jan2025Revogada.pdf",
    published="2025-01-13",
    retrieved="2026-12-17",
    note="Cota R$ 65,00; remuneração até R$ 1.906,04; piso R$ 1.518,00 (revogada pela nº 13/2026).",
)
_L10820 = Source(
    rule="Margem do consignado: 35% empréstimos + 5% cartão, 40% da remuneração disponível",
    norm="Lei 10.820/2003, art. 1º §1º e art. 2º VIII (redação da Lei 14.431/2022)",
    url="https://www.planalto.gov.br/ccivil_03/leis/2003/l10.820compilado.htm",
    published="2022-08-03",
    retrieved="2026-12-17",
)
_L8212 = Source(
    rule="Contribuição do contribuinte individual (11%) e incidências",
    norm="Lei 8.212/1991",
    url="https://www.planalto.gov.br/ccivil_03/leis/l8212cons.htm",
    published="1991-07-24",
    retrieved="2026-12-17",
)
_L8036 = Source(
    rule="FGTS 8% e 2% para aprendiz",
    norm="Lei 8.036/1990, art. 15",
    url="https://www.planalto.gov.br/ccivil_03/leis/l8036consol.htm",
    published="1990-05-11",
    retrieved="2026-12-17",
)

_INSS_BANDS_2025 = ((151800, 750), (279388, 900), (419083, 1200), (815741, 1400))
_INSS_BANDS_2026 = ((162100, 750), (290284, 900), (435427, 1200), (847555, 1400))
_IRRF_14848 = (
    (466468, 2750, 89600),
    (375105, 2250, 66277),
    (282665, 1500, 38144),
    (225920, 750, 16944),
    (-1, 0, 0),
)
_IRRF_15191 = (
    (466468, 2750, 90873),
    (375105, 2250, 67549),
    (282665, 1500, 39416),
    (242880, 750, 18216),
    (-1, 0, 0),
)

OFFICIAL: tuple[PayrollParameters, ...] = tuple(
    _check(p)
    for p in (
        PayrollParameters(
            version="BR-2025.01",
            engine_label="2025.01",
            valid_from=date(2025, 1, 1),
            valid_until=date(2025, 4, 30),
            inss_bands=_INSS_BANDS_2025,
            irrf_bands=_IRRF_14848,
            dependent_deduction=18959,
            simplified_deduction=56480,
            reduction=None,
            minimum_wage=151800,
            family_quota=6500,
            family_limit=190604,
            sources=(_INSS_2025, _RFB_2025, _L8212, _L8036, _FAMILY_2025, _L10820),
        ),
        PayrollParameters(
            version="BR-2025.05",
            engine_label="2025.05",
            valid_from=date(2025, 5, 1),
            valid_until=date(2025, 12, 31),
            inss_bands=_INSS_BANDS_2025,
            irrf_bands=_IRRF_15191,
            dependent_deduction=18959,
            simplified_deduction=60720,
            reduction=None,
            minimum_wage=151800,
            family_quota=6500,
            family_limit=190604,
            sources=(_INSS_2025, _RFB_2025, _L8212, _L8036, _FAMILY_2025, _L10820),
        ),
        PayrollParameters(
            version="BR-2026.01",
            # Kept as "2026.1" so every close certified in T24-T33 keeps its digest.
            engine_label="2026.1",
            valid_from=date(2026, 1, 1),
            valid_until=date(2026, 12, 31),
            inss_bands=_INSS_BANDS_2026,
            irrf_bands=_IRRF_15191,
            dependent_deduction=18959,
            simplified_deduction=60720,
            reduction=Reduction(
                full_until=500000,
                full_amount=31289,
                constant=97862,
                factor=Fraction(133145, 1000000),
                zero_from=735000,
            ),
            minimum_wage=162100,
            family_quota=6754,
            family_limit=198038,
            sources=(_INSS_2026, _RFB_2026, _L15270, _L8212, _L8036, _FAMILY_2026, _L10820),
        ),
    )
)


def _validate_registry(registry: tuple[PayrollParameters, ...]) -> tuple[PayrollParameters, ...]:
    ordered = sorted(registry, key=lambda p: p.valid_from)
    for before, after in zip(ordered, ordered[1:], strict=False):
        if after.valid_from <= before.valid_until:
            raise ValueError(f"overlapping payroll parameters {before.version}/{after.version}")
    if len({p.version for p in ordered}) != len(ordered):
        raise ValueError("duplicated payroll parameter version")
    return tuple(ordered)


OFFICIAL = _validate_registry(OFFICIAL)


_TEST_REGISTRY: ContextVar[tuple[PayrollParameters, ...] | None] = ContextVar(
    "nfcore_payroll_test_registry", default=None
)


@contextmanager
def synthetic_registry(extra: tuple[PayrollParameters, ...]) -> Iterator[None]:
    """Tests only: add SYNTHETIC versions on top of the official registry.

    Every added version must be ``synthetic=True`` (version ``SYNTHETIC-...``),
    so a synthetic table can never be mistaken for an official one, and the
    combined registry is validated with the same overlap rules.
    """
    if not extra or not all(p.synthetic for p in extra):
        raise ValueError("test registry accepts synthetic versions only")
    combined = _validate_registry(OFFICIAL + tuple(_check(p) for p in extra))
    token = _TEST_REGISTRY.set(combined)
    try:
        yield
    finally:
        _TEST_REGISTRY.reset(token)


def select(
    competence: date, registry: tuple[PayrollParameters, ...] | None = None
) -> PayrollParameters:
    """Return the version valid on ``competence`` or fail closed.

    The official registry never contains synthetic versions; a custom registry
    (tests only) is validated with the same rules.
    """
    if registry is None:
        registry = _TEST_REGISTRY.get() or OFFICIAL
    else:
        registry = _validate_registry(tuple(_check(p) for p in registry))
    month = competence.replace(day=1)
    for p in registry:
        if p.covers(month):
            return p
    raise ParametersUnavailable(month)


def by_version(version: str) -> PayrollParameters:
    """Reproduce a stored close with the exact version it used."""
    for p in _TEST_REGISTRY.get() or OFFICIAL:
        if p.version == version:
            return p
    raise KeyError(version)


def coverage() -> list[dict[str, object]]:
    """Inventory for the Portal and the certification report."""
    return [p.describe() for p in OFFICIAL]


assert not any(p.synthetic for p in OFFICIAL)
