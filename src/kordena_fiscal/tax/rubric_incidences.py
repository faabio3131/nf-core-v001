"""R1-FOLHA-033/047/048: governed eSocial S-1010 incidences for the leave and dobra natures.

One matrix, read by the S-1010 projection, so a reviewed rubric of these natures
cannot carry an incidence the official documents rule out. Every entry names its
source; an entry is added only from an official document, never from inference.

Sources (read at origin unless noted):
- Tabela 03 (Natureza das Rubricas), leiautes S-1.3 consolidated up to NT 08/2026,
  gov.br/esocial "Tabelas" (owner's copy of 17/12/2026): natures 4050-4053,
  9928-9931 and 1024, with their start dates.
- eSocial S-1.3 XSD (tipos.xsd, SHA-256 5629b708...fd8d), codIncCP documentation:
  21/22 salário-maternidade paid by the employer; 23/24 salário-paternidade paid by
  the employer; 25/26 salário-maternidade paid by the INSS; 27/28 salário-paternidade
  paid by the INSS; 00 not a base. codIncFGTS 11 monthly, 12 13º, 00 not a base.
- Tabela 21 (codIncIRRF): 9 not income, 11 monthly, 12 13º, 13 vacation.
- MOS S-1.3 consolidated up to NO 13/2026 (owner's copy of 18/12/2026, SHA-256
  24cb3d82...7a0f), S-1010 items 7.1 and 7.2: salário-maternidade paid by the INSS
  uses codIncCP 25 (monthly) or 26 (13º); motivo 20 (adoption) uses codIncIRRF 9
  and codIncFGTS 11 on the monthly remuneration.
- Parecer SEI 4140/2026/MF (PGFN), item 90: own rubric for salário-paternidade with
  the segurado's base kept and the employer's excluded from 01/01/2027.
- SD Cosit nº 1/2009 (DOU 06/01/2009): the vacation dobra is income for IRRF.
"""

from datetime import date
from typing import NamedTuple


class Incidence(NamedTuple):
    start: date
    social_security: frozenset[str]
    income_tax: frozenset[str]
    fgts: frozenset[str]
    source: str


def _rule(start: date, cp: str, ir: str, fgts: str, source: str) -> Incidence:
    return Incidence(start, frozenset({cp}), frozenset({ir}), frozenset({fgts}), source)


EMPLOYER_PATERNITY = date(2026, 12, 1)  # Tabela 03: natures 4052/4053/9928/9929

MATRIX: dict[str, Incidence] = {
    "4050": _rule(date(2014, 1, 1), "21", "11", "11", "Tabela 03; XSD codIncCP 21"),
    "4051": _rule(date(2014, 1, 1), "22", "12", "12", "Tabela 03; XSD codIncCP 22"),
    "4052": _rule(EMPLOYER_PATERNITY, "23", "11", "11", "Tabela 03; XSD 23; Parecer 4140 it. 90"),
    "4053": _rule(EMPLOYER_PATERNITY, "24", "12", "12", "Tabela 03; XSD 24; Parecer 4140 it. 90"),
    "9928": _rule(EMPLOYER_PATERNITY, "27", "9", "11", "Tabela 03; XSD codIncCP 27"),
    "9929": _rule(EMPLOYER_PATERNITY, "28", "9", "12", "Tabela 03; XSD codIncCP 28"),
    "9930": _rule(date(2014, 1, 1), "25", "9", "11", "Tabela 03; MOS S-1010 itens 7.1 e 7.2"),
    # 13º of the adoption benefit: codIncCP 26 is in MOS item 7.1; the item 7.2 table
    # covers the monthly remuneration, so FGTS 12 follows the XSD (13º base).
    "9931": _rule(date(2014, 1, 1), "26", "9", "12", "Tabela 03; MOS S-1010 item 7.1; XSD"),
    "1024": _rule(date(2014, 1, 1), "00", "13", "00", "Tabela 03; SD Cosit 1/2009"),
}


def check(nature: str, start: date, cp: str, ir: str, fgts: str) -> bool:
    """True when the nature is not governed here, or the incidences fit its entry."""
    rule = MATRIX.get(nature)
    if rule is None:
        return True
    return (
        start >= rule.start
        and cp in rule.social_security
        and ir in rule.income_tax
        and fgts in rule.fgts
    )
