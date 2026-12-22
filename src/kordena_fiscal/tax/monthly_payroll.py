"""T24 + R1-FOLHA: ordinary monthly payroll. Money in cents, time in minutes.

Tables are never embedded here: every INSS/IRRF/FGTS value comes from the
versioned ``PayrollParameters`` selected by competence
(``kordena_fiscal.tax.payroll_parameters``). The application layer always
passes the version explicitly; the default only keeps the certified T24-T33
2026 call sites and tests reproducible.
"""

from collections import defaultdict
from datetime import date
from fractions import Fraction
from typing import Annotated, Any, Literal, Self

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Contract, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.payroll import EngagementKind, PayBasis
from kordena_fiscal.tax.attendance import Attendance, Benefits
from kordena_fiscal.tax.payroll_parameters import PayrollParameters, select
from kordena_fiscal.tax.quarterly_simulation import percentage, rounded
from kordena_fiscal.tax.worker_deductions import (
    Obligations,
    alimony_amounts,
    consigned_amounts,
    family_allowance,
    union_due,
)

Amount = Annotated[int, Field(ge=0, le=10**12)]
Minutes = Annotated[int, Field(ge=0, le=44640)]
DayCount = Annotated[int, Field(ge=0, le=31)]
LEGACY_2026 = select(date(2026, 1, 1))
# Kept for backwards compatibility of imports; never used for a calculation.
CAP = LEGACY_2026.ceiling
EMPLOYEE = (EngagementKind.CLT, EngagementKind.INTERMITTENT, EngagementKind.APPRENTICE)
INDIVIDUAL = (EngagementKind.PARTNER, EngagementKind.INDEPENDENT)


class Terms(ContractModel):
    review: Ref
    cpp_bps: Annotated[int, Field(ge=0, le=10000)]
    rat_bps: Literal[0, 100, 200, 300]
    fap_10000: Annotated[int, Field(ge=5000, le=20000)]
    third_party_bps: Annotated[int, Field(ge=0, le=10000)]
    # R1-FOLHA-054: CPP on contribuintes individuais when it differs from the
    # employees' rate (rural producer on revenue: Lei 8.212 art. 25 replaces only
    # art. 22 I and II). None keeps the certified behaviour and request digests.
    individual_cpp_bps: Annotated[int, Field(ge=0, le=10000)] | None = None

    def cpp_for(self, kind: EngagementKind) -> int:
        if kind in INDIVIDUAL and self.individual_cpp_bps is not None:
            return self.individual_cpp_bps
        return self.cpp_bps


def fgts_due(base: int, rate_bps: int) -> int:
    """R1-FOLHA-053: FGTS truncated after the second decimal (MOS S-1.3, S-5003 item 1.13).

    The FGTS Digital totalizer computes the deposit "mediante o truncamento após a
    segunda casa decimal"; rounding half up would differ by one cent from the
    guide the employer actually pays.
    """
    if type(base) is not int or base < 0 or type(rate_bps) is not int or rate_bps < 0:
        raise ValueError("invalid FGTS base")
    return base * rate_bps // 10000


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


def employee_inss(base: int, params: PayrollParameters = LEGACY_2026) -> int:
    if type(base) is not int or base < 0:
        raise ValueError("invalid base")
    previous = total = 0
    for limit, rate in params.inss_bands:
        total += max(0, min(base, limit) - previous) * rate // 10000
        previous = limit
    return total


def reduction(gross: int, params: PayrollParameters) -> int:
    r = params.reduction
    if r is None:
        return 0
    if gross <= r.full_until:
        return r.full_amount
    if gross <= r.zero_from:
        return max(0, r.constant - rounded(Fraction(gross) * r.factor))
    return 0


def withholding(
    gross: int, inss: int, person: Person, params: PayrollParameters = LEGACY_2026
) -> dict[str, int]:
    legal = inss + person.dependents * params.dependent_deduction + person.other_legal_deductions
    deduction = max(params.simplified_deduction, legal)
    base = max(0, gross - deduction)
    rate, offset = next((r, o) for threshold, r, o in params.irrf_bands if base > threshold)
    tax = max(0, percentage(base, rate) - offset)
    discount = reduction(gross, params)
    due = max(0, tax - discount)
    return dict(
        ir_base=base,
        deduction=deduction,
        tax=tax,
        reduction=min(tax, discount),
        irrf=0 if due <= params.minimum_irrf else due,
    )


def components(
    p: Pay,
    contract: Contract,
    terms: Terms,
    opening: int = 0,
    params: PayrollParameters = LEGACY_2026,
) -> dict[str, int]:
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
    apprentice = contract.kind == EngagementKind.APPRENTICE
    fgts_rate = params.apprentice_fgts_bps if apprentice else params.fgts_bps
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
        fgts=fgts_due(gross, fgts_rate) if employee else 0,
        cpp=percentage(gross, terms.cpp_for(contract.kind)) if insured else 0,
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
    params: PayrollParameters = LEGACY_2026,
    obligations: dict[str, Obligations] | None = None,
    active: dict[str, Fraction] | None = None,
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
        line = components(p, c, terms, (openings or {}).get(p.contract, 0), params)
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
    workers: dict[str, dict[str, Any]] = {}
    for w in persons:
        key = w.worker
        before = w.prior_social_base
        after = before + wages[key]
        insured = employee_inss(after, params) - employee_inss(before, params)
        retained = percentage(
            min(independent[key], max(0, params.ceiling - after)), params.individual_rate_bps
        )
        inss = insured + retained
        ob = (obligations or {}).get(key)
        if ob is None:
            ir = withholding(gross[key], inss, w, params)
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
            continue
        workers[key] = obliged(
            ob,
            w,
            gross[key],
            wages[key],
            inss,
            insured,
            retained,
            shares.get(key, {}),
            params,
            (active or {}).get(key, Fraction(1)),
        )
    totals = {
        k: sum(row[k] for row in lines.values())
        for k in ("gross", "fgts", "cpp", "rat", "third_party")
    }
    for k in ("net", "inss", "irrf"):
        totals[k] = sum(row[k] for row in workers.values())
    if shares:
        totals["benefits"] = sum(sum(share.values()) for share in shares.values())
    extra = {
        k: sum(row.get(k, 0) for row in workers.values())
        for k in ("alimony", "consigned", "union_due", "family_allowance")
    }
    totals.update({k: v for k, v in extra.items() if v})
    if extra["family_allowance"]:
        # Salário-família is reimbursed by offsetting the employer contribution.
        totals["cpp_offset"] = extra["family_allowance"]
    totals["employer"] = totals["cpp"] + totals["rat"] + totals["third_party"]
    totals["expense"] = totals["gross"] + totals["fgts"] + totals["employer"]
    totals["qualifying_wages"] = sum(wages.values()) + sum(independent.values())
    return {"lines": lines, "workers": workers, "totals": totals}


def obliged(
    ob: Obligations,
    w: Person,
    gross: int,
    wages: int,
    inss: int,
    insured: int,
    retained: int,
    benefits: dict[str, int],
    params: PayrollParameters,
    active: Fraction,
) -> dict[str, object]:
    """R1-FOLHA-014/015/016/017: one worker with legal deductions or credits."""
    if (ob.family or ob.consigned) and not wages:
        raise ValueError("salário-família and consignado require an employment contract")

    def irrf_for(pension: int) -> dict[str, int]:
        bumped = w.model_copy(update={"other_legal_deductions": w.other_legal_deductions + pension})
        return withholding(gross, inss, bumped, params)

    pensions, ir = alimony_amounts(ob.alimony, gross, inss, params, irrf_for)
    alimony = sum(pensions)
    available = max(0, gross - inss - ir["irrf"] - alimony)
    taken, shortfall = consigned_amounts(ob.consigned, available, params)
    union = union_due(ob.union, gross)
    family = family_allowance(ob.family, wages, params, active)
    consigned = sum(taken.values())
    net = gross + family - inss - ir["irrf"] - alimony - sum(benefits.values()) - union - consigned
    if net < 0:
        raise ValueError("deductions exceed available net pay")
    row: dict[str, object] = dict(
        **benefits,
        gross=gross,
        employee_inss=insured,
        individual_inss=retained,
        inss=inss,
        net=net,
        **ir,
    )
    if ob.alimony:
        row["alimony"] = alimony
        row["alimony_orders"] = {a.order: v for a, v in zip(ob.alimony, pensions, strict=True)}
    if ob.consigned:
        row["consigned"] = consigned
        row["consigned_contracts"] = taken
        row["consigned_margin_base"] = available
        if shortfall:
            row["consigned_shortfall"] = shortfall
    if ob.union:
        row["union_due"] = union
    if ob.family:
        row["family_allowance"] = family
        row["family_children"] = ob.family.children
    return row
