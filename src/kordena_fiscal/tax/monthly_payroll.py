"""T24: ordinary monthly 2026 payroll. Money in cents, time in minutes."""

from collections import defaultdict
from fractions import Fraction
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Contract, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.payroll import EngagementKind, PayBasis
from kordena_fiscal.tax.attendance import Attendance, Benefits
from kordena_fiscal.tax.quarterly_simulation import percentage, rounded

Amount = Annotated[int, Field(ge=0, le=10**12)]
Minutes = Annotated[int, Field(ge=0, le=44640)]
DayCount = Annotated[int, Field(ge=0, le=31)]
CAP = 847555
EMPLOYEE = (EngagementKind.CLT, EngagementKind.INTERMITTENT, EngagementKind.APPRENTICE)
INDIVIDUAL = (EngagementKind.PARTNER, EngagementKind.INDEPENDENT)


class Terms(ContractModel):
    review: Ref
    cpp_bps: Annotated[int, Field(ge=0, le=10000)]
    rat_bps: Literal[0, 100, 200, 300]
    fap_10000: Annotated[int, Field(ge=5000, le=20000)]
    third_party_bps: Annotated[int, Field(ge=0, le=10000)]


class Pay(ContractModel):
    contract: Ref
    revision: Annotated[int, Field(gt=0)]
    rubric: Ref
    rubric_revision: Annotated[int, Field(gt=0)]
    attendance: Attendance | None = None
    benefits: Benefits | None = None
    fixed: Amount = 0
    hourly_rate: Amount = 0
    regular_minutes: Minutes = 0
    overtime_minutes: Minutes = 0
    overtime_bps: Annotated[int, Field(ge=5000, le=50000)] = 5000
    night_minutes: Minutes = 0
    night_bps: Annotated[int, Field(ge=2000, le=50000)] = 2000
    commission: Amount = 0
    additional: Amount = 0
    risk_base: Amount = 0
    risk_bps: Literal[0, 1000, 2000, 3000, 4000] = 0
    night_overtime_minutes: Minutes = 0
    working_days: DayCount = 0
    rest_days: DayCount = 0

    @model_validator(mode="after")
    def calendar(self) -> Self:
        if self.working_days + self.rest_days > 31:
            raise ValueError("Impossible monthly calendar")
        return self


class Person(ContractModel):
    worker: Ref
    revision: Annotated[int, Field(gt=0)]
    dependents: Annotated[int, Field(ge=0, le=99)]
    prior_social_base: Amount
    other_legal_deductions: Amount = 0


def employee_inss(base: int) -> int:
    if type(base) is not int or base < 0:
        raise ValueError("invalid base")
    previous = total = 0
    for limit, rate in ((162100, 750), (290284, 900), (435427, 1200), (CAP, 1400)):
        total += max(0, min(base, limit) - previous) * rate // 10000
        previous = limit
    return total


def withholding(gross: int, inss: int, person: Person) -> dict[str, int]:
    legal = inss + person.dependents * 18959 + person.other_legal_deductions
    deduction = max(60720, legal)
    base = max(0, gross - deduction)
    rate, offset = next(
        (r, o)
        for threshold, r, o in (
            (466468, 2750, 90873),
            (375105, 2250, 67549),
            (282665, 1500, 39416),
            (242880, 750, 18216),
            (-1, 0, 0),
        )
        if base > threshold
    )
    tax = max(0, percentage(base, rate) - offset)
    discount = (
        31289
        if gross <= 500000
        else (max(0, 97862 - rounded(Fraction(gross * 133145, 1000000))) if gross <= 735000 else 0)
    )
    due = max(0, tax - discount)
    return dict(
        ir_base=base,
        deduction=deduction,
        tax=tax,
        reduction=min(tax, discount),
        irrf=0 if due <= 1000 else due,
    )


def components(p: Pay, contract: Contract, terms: Terms, opening: int = 0) -> dict[str, int]:
    employee = contract.kind in EMPLOYEE
    details: dict[str, int] = {}
    if (p.attendance or p.benefits) and not employee:
        raise ValueError("employment contract required")
    if p.attendance:
        if (
            not p.fixed
            or PayBasis.FIXED not in contract.bases
            or any(
                (
                    p.regular_minutes,
                    p.overtime_minutes,
                    p.hourly_rate,
                    p.night_minutes,
                    p.night_overtime_minutes,
                )
            )
        ):
            raise ValueError("conflicting attendance or non-monthly basis")
        details = p.attendance.events(opening)
        if opening:
            details["bank_opening"] = opening
        overtime = details["overtime_minutes"]
        absence = rounded(Fraction(p.attendance.rate * details["absence_minutes"], 60))
        if absence > p.fixed:
            raise ValueError("absence exceeds base salary")
        details["absence"] = absence
        p = p.model_copy(
            update=dict(
                fixed=p.fixed - absence,
                overtime_minutes=overtime,
                hourly_rate=p.attendance.rate if overtime else 0,
            )
        )
    if p.benefits:
        details.update(vt=p.benefits.vt, vr=p.benefits.vr, va=p.benefits.va)
    if (
        p.contract != contract.code
        or (p.fixed and PayBasis.FIXED not in contract.bases)
        or (p.regular_minutes and PayBasis.HOURLY not in contract.bases)
        or (p.commission and PayBasis.COMMISSION not in contract.bases)
        or bool(p.hourly_rate) != bool(p.regular_minutes or p.overtime_minutes or p.night_minutes)
        or (not employee and (p.overtime_minutes or p.night_minutes or p.rest_days))
        or bool(p.risk_base) != bool(p.risk_bps)
        or (not employee and p.risk_base)
        or p.night_overtime_minutes > min(p.night_minutes, p.overtime_minutes)
        or (p.rest_days and not p.working_days)
    ):
        raise ValueError("inconsistent payroll terms")
    regular = rounded(Fraction(p.hourly_rate * p.regular_minutes, 60))
    extra = rounded(Fraction(p.hourly_rate * p.overtime_minutes * (10000 + p.overtime_bps), 600000))
    night = rounded(Fraction(p.hourly_rate * p.night_minutes * p.night_bps, 600000))
    overlap = rounded(
        Fraction(
            p.hourly_rate * p.night_overtime_minutes * p.night_bps * p.overtime_bps, 6_000_000_000
        )
    )
    risk = percentage(p.risk_base, p.risk_bps)
    variable = regular + extra + night + overlap + p.commission
    dsr = rounded(Fraction(variable * p.rest_days, p.working_days)) if p.rest_days else 0
    gross = p.fixed + p.additional + risk + variable + dsr
    insured = employee or contract.kind in INDIVIDUAL
    fgts_rate = 200 if contract.kind == EngagementKind.APPRENTICE else 800
    return dict(
        **details,
        fixed=p.fixed,
        hourly=regular,
        commission=p.commission,
        overtime=extra,
        night=night,
        night_overtime_premium=overlap,
        risk=risk,
        additional=p.additional,
        dsr=dsr,
        gross=gross,
        fgts=percentage(gross, fgts_rate) if employee else 0,
        cpp=percentage(gross, terms.cpp_bps) if insured else 0,
        rat=rounded(Fraction(gross * terms.rat_bps * terms.fap_10000, 10**8)) if employee else 0,
        third_party=percentage(gross, terms.third_party_bps) if employee else 0,
    )


def calculate(
    terms: Terms,
    pay: list[Pay],
    persons: list[Person],
    contracts: dict[str, Contract],
    *,
    openings: dict[str, int] | None = None,
) -> dict[str, object]:
    if (
        len({p.contract for p in pay}) != len(pay)
        or {p.contract for p in pay} != set(contracts)
        or len({w.worker for w in persons}) != len(persons)
        or {w.worker for w in persons} != {c.worker for c in contracts.values()}
    ):
        raise ValueError("incomplete roster")
    lines = {}
    wages: dict[str, int] = defaultdict(int)
    independent: dict[str, int] = defaultdict(int)
    gross: dict[str, int] = defaultdict(int)
    shares: dict[str, dict[str, int]] = {}
    for p in pay:
        c = contracts[p.contract]
        line = components(p, c, terms, (openings or {}).get(p.contract, 0))
        lines[p.contract] = line
        if p.benefits:
            share = shares.setdefault(c.worker, dict(vt=0, vr=0, va=0))
            for key in share:
                share[key] += line[key]
        gross[c.worker] += line["gross"]
        if c.kind in EMPLOYEE:
            wages[c.worker] += line["gross"]
        elif c.kind in INDIVIDUAL:
            independent[c.worker] += line["gross"]
    workers = {}
    for w in persons:
        key = w.worker
        before = w.prior_social_base
        after = before + wages[key]
        insured = employee_inss(after) - employee_inss(before)
        retained = percentage(min(independent[key], max(0, CAP - after)), 1100)
        inss = insured + retained
        ir = withholding(gross[key], inss, w)
        benefits = shares.get(key, {})
        net = gross[key] - inss - ir["irrf"] - sum(benefits.values())
        if benefits and net < 0:
            raise ValueError("benefits exceed available net pay")
        workers[key] = dict(
            **benefits,
            gross=gross[key],
            employee_inss=insured,
            individual_inss=retained,
            inss=inss,
            net=net,
            **ir,
        )
    totals = {
        k: sum(row[k] for row in lines.values())
        for k in ("gross", "fgts", "cpp", "rat", "third_party")
    }
    for k in ("net", "inss", "irrf"):
        totals[k] = sum(row[k] for row in workers.values())
    if shares:
        totals["benefits"] = sum(sum(share.values()) for share in shares.values())
    totals["employer"] = totals["cpp"] + totals["rat"] + totals["third_party"]
    totals["expense"] = totals["gross"] + totals["fgts"] + totals["employer"]
    totals["qualifying_wages"] = sum(wages.values()) + sum(independent.values())
    return {"lines": lines, "workers": workers, "totals": totals}
