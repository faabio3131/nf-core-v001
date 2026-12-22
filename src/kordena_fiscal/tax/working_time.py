"""R1-FOLHA-056: EC 141/2026 working time and eSocial S-1.3 NT 08/2026 tpJornada.

EC 141/2026 (DOU 16/10/2026, edição extra), read on 22/12/2026 in the Planalto:
- art. 1º: normal work up to 8 hours a day and 40 a week; two days of paid
  weekly rest (DSR), one of them preferably on Sunday;
- art. 6º: progressive reduction: two months after publication the weekly limit
  is 42 hours (16/12/2026) and one year later 40 hours (16/12/2027);
- art. 10: the new inciso XV (two DSR) applies two months after publication;
- art. 8º: graduates paid at least 2,5 times the RGPS ceiling are outside the
  duration and control rules (eSocial {tpRegJor} = 3, Portaria 2041/2026 art. 18);
- art. 4º: contracts already at 40 hours or less keep their hours;
- art. 2º: no salary reduction, minimum wages included.

MOS S-1.3 (cons. NO 13/2026), S-2200 items 10.4 and 10.10: the {tpJornada}
codes 13 to 19 apply to admissions from 16/12/2026 (optionally from
01/12/2026); earlier admissions keep codes 2, 3, 4, 5, 6, 7 and 9.
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

FORTY_TWO_FROM = date(2026, 12, 16)
FORTY_FROM = date(2027, 12, 16)
TWO_REST_DAYS_FROM = date(2026, 12, 16)
NEW_CODES_OPTIONAL_FROM = date(2026, 12, 1)
LEGACY_CODES = frozenset({"2", "3", "4", "5", "6", "7", "9"})
NEW_CODES = frozenset({"2", "7", "9", "13", "14", "15", "16", "17", "18", "19"})
EXEMPT_CEILING_FACTOR = Fraction(5, 2)


def weekly_limit_minutes(day: date) -> int:
    """Constitutional weekly limit on ``day`` in minutes (44h, 42h, 40h)."""
    hours = 40 if day >= FORTY_FROM else 42 if day >= FORTY_TWO_FROM else 44
    return hours * 60


def rest_days(day: date) -> int:
    """Paid weekly rest days required on ``day`` (EC 141/2026 art. 1º and 10)."""
    return 2 if day >= TWO_REST_DAYS_FROM else 1


def monthly_divisor(day: date) -> int:
    """Hours of the month used to derive the hourly rate: weekly limit x 5."""
    return weekly_limit_minutes(day) * 5 // 60


def journey_codes(admission: date) -> frozenset[str]:
    """{tpJornada} codes accepted for an admission date (MOS S-2200 10.4/10.10)."""
    if admission >= FORTY_TWO_FROM:
        return NEW_CODES
    if admission >= NEW_CODES_OPTIONAL_FROM:
        return NEW_CODES | LEGACY_CODES
    return LEGACY_CODES


def exempt_from_control(graduate: bool, remuneration: int, rgps_ceiling: int) -> bool:
    """EC 141/2026 art. 8º: graduate earning at least 2,5x the RGPS ceiling."""
    if remuneration < 0 or rgps_ceiling <= 0:
        raise ValueError("cents required")
    return graduate and Fraction(remuneration) >= EXEMPT_CEILING_FACTOR * rgps_ceiling


def check_schedule(
    day: date,
    weekly_minutes: int,
    rest: int,
    code: str,
    admission: date,
    *,
    exempt: bool = False,
    collective_agreement: bool = False,
) -> list[str]:
    """Problems of a contractual schedule on ``day``; empty when it complies.

    A collective agreement may distribute the weekly hours over longer days
    (art. 7º) but never above the weekly limit; regimes with their own law (12x36,
    turnos ininterruptos) are reported by code and keep the weekly check.
    """
    problems = []
    if code not in journey_codes(admission):
        problems.append("TPJORNADA_INVALID_FOR_ADMISSION")
    if exempt:
        return problems
    if weekly_minutes > weekly_limit_minutes(day):
        problems.append("WEEKLY_LIMIT_EC141")
    if rest < rest_days(day) and code not in ("2", "7", "19"):
        problems.append("TWO_WEEKLY_REST_DAYS_EC141")
    if code == "19" and not collective_agreement:
        problems.append("COMPENSATORY_REGIME_REQUIRES_AGREEMENT")
    return problems
