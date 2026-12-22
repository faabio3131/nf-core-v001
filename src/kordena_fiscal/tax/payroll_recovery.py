"""T32. Reviewed employer-only differences, exact cents and historical valuation.

R1-FOLHA-053: the CPRB target follows the exact Lei 14.973/2024 schedule
(5% / 10% / 15% of payroll in 2025 / 2026 / 2027, none from 2028) and the
art. 4º headcount commitment (>= 75% of the previous year's average).

R1-FOLHA-011: any competence covered by the versioned payroll parameters
(BR-2025.x, BR-2026.x) is reviewable; SELIC comes from the pinned Sicalc
tables and an uncovered valuation stays ``selic_unavailable``.
"""

import hashlib
import json
from calendar import monthrange
from datetime import date
from fractions import Fraction
from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from kordena_fiscal.tax.historical_audit import Cents, Day, Digest, Id, Strict, closed_months
from kordena_fiscal.tax.monthly_payroll import EMPLOYEE, INDIVIDUAL
from kordena_fiscal.tax.payroll_parameters import ParametersUnavailable, select
from kordena_fiscal.tax.payroll_regimes import Headcount, RegimeUnavailable, cprb_payroll_bps
from kordena_fiscal.tax.quarterly_simulation import percentage, rounded
from kordena_fiscal.tax.tax_recovery import (
    DECEMBER_VERSION,
    TABLE_VERSION,
    federal_interest,
    selic_reference,
)


class Exclusion(Strict):
    contract: Id
    rubric: Id
    amount: Annotated[int, Field(gt=0, le=10**12)]
    evidence: Id


class Payment(Strict):
    receipt: Id
    cnpj: str
    competence: Day
    paid_on: Day
    employer_cents: Cents
    proof_sha256: Digest

    @model_validator(mode="after")
    def verify(self) -> "Payment":
        normalized = json.dumps(
            self.model_dump(exclude={"proof_sha256"}), sort_keys=True, separators=(",", ":")
        ).encode()
        if hashlib.sha256(normalized).hexdigest() != self.proof_sha256:
            raise ValueError("normalized receipt digest mismatch")
        return self


class Policy(Strict):
    effective_from: Day
    effective_to: Day
    rat_bps: Literal[100, 200, 300]
    fap_10000: Annotated[int, Field(ge=5000, le=20000)]
    fap_review: Id
    legal_review: Id
    # Explicit attestation of the full substitution profile and separate CPRB settlement.
    cprb_review: Id | None = None
    # R1-FOLHA-053: Lei 14.973/2024 art. 4º commitment term and yearly averages;
    # required with ``cprb_review``.
    headcount: Headcount | None = None
    exclusions: list[Exclusion] = Field(max_length=2000)

    @model_validator(mode="after")
    def _cprb(self) -> "Policy":
        if self.headcount is not None and self.cprb_review is None:
            raise ValueError("headcount evidence only with the CPRB review")
        return self


class Audit(Strict):
    competence: Day
    valuation: Day
    policy: Policy
    payment: Payment | None = None


def evaluate(
    audit: Audit,
    issuer: str,
    month: dict[str, Any],
    obligation: dict[str, Any],
    kinds: dict[str, str],
    today: date,
) -> dict[str, Any]:
    period = date.fromisoformat(audit.competence)
    end = date.fromisoformat(audit.valuation)
    closed_months(period, end)
    if audit.competence != period.isoformat() or audit.valuation != end.isoformat():
        raise ValueError("canonical dates required")
    rule = audit.policy
    last_day = period.replace(day=monthrange(period.year, period.month)[1])
    try:
        select(period)
    except ParametersUnavailable as error:
        raise ValueError("review scope or dates") from error
    if (
        period.year < 2025
        or end > today
        or date.fromisoformat(rule.effective_from) > period
        or date.fromisoformat(rule.effective_to) < last_day
        or obligation["cnpj"] != issuer
        or obligation["competence"] != audit.competence
        or month["request"]["competence"] != audit.competence
    ):
        raise ValueError("review scope or dates")
    terms = month["request"]["terms"]
    target = terms["cpp_bps"]
    if rule.cprb_review:
        # R1-FOLHA-053: Lei 12.546 art. 9º-A (Lei 14.973/2024): 5% in 2025, 10% in
        # 2026, 15% in 2027; from 2028 there is no CPRB to review.
        if period.year >= 2028:
            raise ValueError("CPRB_ENDED")
        if rule.headcount is None:
            raise ValueError("CPRB_HEADCOUNT_EVIDENCE")
        try:
            if not rule.headcount.keeps_cprb(period.year):
                raise ValueError("CPRB_LOST_HEADCOUNT")
            target = cprb_payroll_bps(period.year)
        except RegimeUnavailable as error:
            raise ValueError(error.code) from error
        if terms["cpp_bps"] not in (target, 2000):
            raise ValueError("unsupported partial substitution")
    exclusions = {item.contract: item for item in rule.exclusions}
    if len(exclusions) != len(rule.exclusions):
        raise ValueError("duplicate exclusion")
    cpp = rat = excluded = 0
    for pay in month["request"]["pay"]:
        code = pay["contract"]
        line = month["result"]["lines"][code]
        employee = kinds[code] in EMPLOYEE
        insured = employee or kinds[code] in INDIVIDUAL
        item = exclusions.pop(code, None)
        removal = 0
        if item:
            if not insured or item.rubric != pay["rubric"] or item.amount > line["additional"]:
                raise ValueError("unmatched indemnity")
            removal = item.amount
        excluded += removal
        base = line["gross"] - removal
        if insured:
            cpp += percentage(base, target)
        if employee:
            rat += rounded(Fraction(base * rule.rat_bps * rule.fap_10000, 10**8))
    if exclusions:
        raise ValueError("unknown contract")
    original = month["result"]["totals"]
    booked = obligation["payroll"]
    original_due = booked["cpp"] + booked["rat"]
    # Keep extraordinary events at their reconciled values. No unreviewed tax base.
    extra = original_due - original["cpp"] - original["rat"]
    if extra < 0:
        raise ValueError("negative extraordinary component requires manual review")
    due = cpp + rat + extra
    result: dict[str, Any] = dict(
        original_cents=original_due,
        original_cpp_bps=terms["cpp_bps"],
        original_rat_bps=terms["rat_bps"],
        original_fap_10000=terms["fap_10000"],
        corrected_cents=due,
        excluded_cents=excluded,
        cpp_delta=original["cpp"] - cpp,
        rat_delta=original["rat"] - rat,
        extraordinary_unchanged=extra,
        cpp_bps=target,
        rat_bps=rule.rat_bps,
        fap_10000=rule.fap_10000,
        tax="inss",
        status="payment_missing",
        principal_cents=0,
        adjustment_cents=None,
        estimated_cents=None,
        as_of=audit.valuation,
        simulation_only=True,
        credit_recognized=False,
    )
    payment = audit.payment
    if not payment:
        return result
    paid_on = date.fromisoformat(payment.paid_on)
    if (
        payment.cnpj != issuer
        or payment.competence != audit.competence
        or not last_day <= paid_on <= end
        or payment.employer_cents > original_due
        or paid_on.isoformat() != payment.paid_on
    ):
        raise ValueError("unreconciled payment")
    principal = max(0, payment.employer_cents - due)
    result.update(principal_cents=principal, status="no_excess", paid_cents=payment.employer_cents)
    if not principal:
        return result
    # 2026 keeps the certified December table. Earlier competences use the
    # December table first and the November table (from Oct/2021) otherwise.
    versions = (DECEMBER_VERSION,) if period.year == 2026 else (DECEMBER_VERSION, TABLE_VERSION)
    valuation = version = None
    for version in versions:
        valuation = federal_interest(principal, paid_on, end, version=version)
        if valuation is not None:
            break
    if valuation is None:
        return dict(result, status="selic_unavailable")
    interest, memory = valuation
    return dict(
        result,
        status="potential",
        adjustment_cents=interest,
        estimated_cents=principal + interest,
        rate_memory=memory,
        selic=selic_reference(version=version),
    )
