"""Monthly accruals in cents. Release balances at their original cost centers."""

from calendar import monthrange
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import Field

from kordena_fiscal.application.payroll import Contract, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.tax.monthly_payroll import EMPLOYEE, Amount, Terms
from kordena_fiscal.tax.payroll_events import ensure, entitlement, ratio
from kordena_fiscal.tax.quarterly_simulation import percentage

Row = dict[str, Any]
Kind = Literal["vacation", "bonus"]
CATEGORIES = ("vacation", "bonus")
FIELDS = ("principal", "third", "fgts", "cpp", "rat", "third_party")


class Assignment(ContractModel):
    contract: Ref
    centers: dict[Ref, Annotated[int, Field(gt=0, le=10000)]] = Field(min_length=1, max_length=50)
    absences: Annotated[int, Field(ge=0, le=366)] = 0
    excluded_bonus: bool = False
    excluded_vacation: bool = False


class Opening(ContractModel):
    contract: Ref
    center: Ref
    kind: Kind
    principal: Amount
    third: Amount
    fgts: Amount
    cpp: Amount
    rat: Amount
    third_party: Amount


def split(value: int, weights: dict[str, int]) -> dict[str, int]:
    """Largest remainder with stable center-code tie breaking."""
    total = sum(weights.values())
    ensure(total > 0 and min(weights.values()) >= 0 and value >= 0)
    result = {k: value * w // total for k, w in weights.items()}
    order = sorted(weights, key=lambda k: (-(value * weights[k] % total), k))
    for k in order[: value - sum(result.values())]:
        result[k] += 1
    return result


def provision(base: int, third: int, terms: Terms, rate: int) -> dict[str, int]:
    gross = base + third
    return dict(
        principal=base,
        third=third,
        fgts=percentage(gross, rate),
        cpp=percentage(gross, terms.cpp_bps),
        rat=ratio(gross, terms.rat_bps * terms.fap_10000, 10**8),
        third_party=percentage(gross, terms.third_party_bps),
    )


def accrue(
    month: date,
    contract: Contract,
    assignment: Assignment,
    gross: int,
    terms: Terms,
    bonus_terms: Terms | None = None,
) -> Row:
    end = month.replace(day=monthrange(month.year, month.month)[1])
    days = (min(end, contract.end or end) - max(month, contract.start)).days + 1
    # R1-FOLHA-035: an intermittent employee receives the proportional vacation,
    # its third and 13º at the end of each service period (CLT art. 452-A, §6º),
    # so nothing is left to provision for that contract.
    eligible = (
        contract.kind in EMPLOYEE and contract.kind != EngagementKind.INTERMITTENT and days >= 15
    )
    annual = ratio(gross, 1, 12) if eligible and not assignment.excluded_bonus else 0
    leave = (
        ratio(gross, entitlement(assignment.absences), 360)
        if eligible and not assignment.excluded_vacation
        else 0
    )
    rate = 200 if contract.kind == EngagementKind.APPRENTICE else 800
    return dict(
        vacation=provision(leave, ratio(leave, 1, 3), terms, rate),
        # R1-FOLHA-053: CPRB 2025-2027 has no CPP on the 13º (Lei 12.546 art. 9º-A §1º).
        bonus=provision(annual, 0, bonus_terms or terms, rate),
    )


def allocate(amounts: dict[str, int], weights: dict[str, int]) -> Row:
    result: Row = {k: {} for k in weights}
    for name, amount in amounts.items():
        for k, v in split(amount, weights).items():
            result[k][name] = v
    return result


def movement(opening: Row, add: Row, settled: int, clear: bool) -> Row:
    centers = sorted(set(opening) | set(add))
    available = {
        c: {k: opening.get(c, {}).get(k, 0) + add.get(c, {}).get(k, 0) for k in FIELDS}
        for c in centers
    }
    principal = sum(v["principal"] for v in available.values())
    released: Row = {c: {} for c in centers}
    for key in FIELDS:
        weights = {c: available[c][key] for c in centers}
        total = sum(weights.values())
        amount = (
            total if clear else ratio(total, min(settled, principal), principal) if principal else 0
        )
        for c, n in (split(amount, weights) if total else weights).items():
            released[c][key] = n
    closing = {c: {k: available[c][k] - released[c][k] for k in FIELDS} for c in centers}
    return dict(opening=opening, accrual=add, reversal=released, closing=closing)


# Receipts that settle no provision: the 13º advance; leave statements whose pay
# runs through the monthly close (illness precedent, extended to R1-FOLHA-012);
# convocation parcels taxed in the monthly close (R1-FOLHA-013, Portaria MTP
# 671/2021 art. 38); intermittent rest and intern recess carry no credit.
UNSETTLED = (
    "first", "illness", "accident", "maternity", "miscarriage", "paternity", "unpaid",
    "convocation", "intermittent_vacation", "recess",
    # R1-FOLHA-042: a cession boundary carries no amount.
    "cession", "cession_end",
    # R1-FOLHA-033/048: leaves paid by the Previdência or reimbursed, like maternity;
    # R1-FOLHA-043: a reinstatement records amounts without settling them;
    # R1-FOLHA-034: the intermittent accrues nothing (parcels paid per convocation).
    "adoption", "paternity_inss", "paternity_equivalent", "reinstatement",
    "intermittent_termination",
    # R1-FOLHA-058/059: pregnancy and auxílio-acidente records carry no amount.
    "pregnancy", "accident_allowance",
)
TERMINATIONS = (
    "dismissal", "resignation", "cause", "agreement", "expiry",
    # R1-FOLHA-022: early end of the apprenticeship (CLT art. 433, I and III).
    "apprentice_performance", "apprentice_school",
)


def settlement(
    events: list[Row], terms: Terms, rate: int = 800, bonus_terms: Terms | None = None
) -> Row:
    # R1-FOLHA-009: realized FGTS follows the contract (apprentice 2%), like accrue().
    vacation = bonus = actual = 0
    final = paid = False
    for receipt in events:
        kind = receipt["facts"]["event"]["kind"]
        credits = receipt["result"]["credits"]
        if kind in ("individual", "collective"):
            leave = credits["Férias"] + credits["Abono pecuniário"]
            vacation += leave
            taxable = credits["Férias"] + credits["Terço de férias"] + credits["Licença remunerada"]
            actual += (
                sum(credits.values()) + sum(provision(taxable, 0, terms, rate).values()) - taxable
            )
        elif kind in UNSETTLED:
            continue
        elif kind == "second":
            paid = True
            bonus += credits["13º salário"]
        elif kind in TERMINATIONS:
            final = True
            vacation += credits["65 Férias proporcionais"] + credits["66 Férias adquiridas e dobra"]
            actual += (
                credits["65 Férias proporcionais"]
                + credits["66 Férias adquiridas e dobra"]
                + credits["68 Terço constitucional"]
            )
            bonus += credits.get("13º salário", 0) + credits.get("13º projetado no ano seguinte", 0)
        else:
            raise ValueError("Unknown payroll event for provisions")
    actual += sum(provision(bonus, 0, bonus_terms or terms, rate).values())
    return dict(vacation=vacation, bonus=bonus, expense=actual, termination=final, paid=paid)
