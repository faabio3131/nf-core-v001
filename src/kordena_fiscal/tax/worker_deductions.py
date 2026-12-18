"""R1-FOLHA-014/015/016/017: per-worker legal deductions and credits.

One deterministic engine for what the monthly payroll owes or withholds per
worker beyond INSS and IRRF. Money in integer cents, rates in basis points,
half-up rounding (``quarterly_simulation.rounded``). Nothing here pays,
transmits or contacts anyone.

- Pensão alimentícia judicial (014): fixed, % of gross, % of the minimum wage or
  % of the net (gross - INSS - IRRF). The pension is an IRRF legal deduction
  (Lei 9.250/1995, art. 4º, II), compared with the simplified discount, so the
  net-based mode is solved as the least fixed point of a non-decreasing map.
- Consignado (015): installments deducted within the legal margin of the
  "remuneração disponível" (gross minus compulsory consignations: INSS, IRRF
  and judicial pension) - Lei 10.820/2003, art. 1º §1º and art. 2º VIII,
  wording of Lei 14.431/2022: 35% loans + 5% credit card, 40% in total. What
  exceeds the margin is never deducted and is reported as ``shortfall``.
- Salário-família (016): quota per eligible child for an employee whose monthly
  remuneration does not exceed the limit of the version in force (Portaria
  Interministerial MPS/MF), proportional to the days of the month the
  employment was active (Lei 8.213/1991 arts. 65-70; Decreto 3.048/1999).
  It is not remuneration (no INSS, IRRF or FGTS) and is offset against the
  employer contribution.
- Contribuição assistencial (017): only with a registered collective
  instrument and the worker's authorization or the unexercised right of
  opposition (STF, Tema 935); fixed or % of gross.
"""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.tax.payroll_parameters import PayrollParameters
from kordena_fiscal.tax.quarterly_simulation import percentage, rounded

Amount = Annotated[int, Field(ge=0, le=10**12)]
Bps = Annotated[int, Field(ge=1, le=10000)]


class Alimony(ContractModel):
    order: Ref
    beneficiary: Ref
    mode: Literal["fixed", "gross_percent", "net_percent", "minimum_wage_percent"]
    amount: Amount = 0
    bps: Annotated[int, Field(ge=0, le=10000)] = 0

    @model_validator(mode="after")
    def _shape(self) -> Self:
        if (self.mode == "fixed") != bool(self.amount) or (self.mode != "fixed") != bool(self.bps):
            raise ValueError("alimony needs an amount for fixed mode or a rate otherwise")
        return self


class Consigned(ContractModel):
    contract: Ref
    kind: Literal["loan", "card"]
    installment: Annotated[int, Field(gt=0, le=10**12)]
    lender_notice: Ref


class Family(ContractModel):
    children: Annotated[int, Field(ge=1, le=30)]
    evidence: Ref


class UnionDue(ContractModel):
    agreement: Ref
    basis: Literal["express_authorization", "no_opposition"]
    evidence: Ref
    mode: Literal["fixed", "gross_percent"]
    amount: Amount = 0
    bps: Annotated[int, Field(ge=0, le=10000)] = 0

    @model_validator(mode="after")
    def _shape(self) -> Self:
        if (self.mode == "fixed") != bool(self.amount) or (self.mode != "fixed") != bool(self.bps):
            raise ValueError("union due needs an amount for fixed mode or a rate otherwise")
        return self


class Obligations(ContractModel):
    worker: Ref
    alimony: list[Alimony] = Field(default_factory=list, max_length=5)
    consigned: list[Consigned] = Field(default_factory=list, max_length=10)
    family: Family | None = None
    union: UnionDue | None = None

    @model_validator(mode="after")
    def _distinct(self) -> Self:
        if len({a.order for a in self.alimony}) != len(self.alimony):
            raise ValueError("duplicated alimony order")
        if len({c.contract for c in self.consigned}) != len(self.consigned):
            raise ValueError("duplicated consigned contract")
        if not (self.alimony or self.consigned or self.family or self.union):
            raise ValueError("empty obligations")
        return self


def alimony_amounts(
    items: list[Alimony],
    gross: int,
    inss: int,
    params: PayrollParameters,
    irrf_for: Callable[[int], dict[str, int]],
) -> tuple[list[int], dict[str, int]]:
    """Return each pension amount and the final IRRF record.

    ``irrf_for(total_pension) -> dict`` recomputes IRRF with the pension as a
    legal deduction. The net-based amounts depend on IRRF and IRRF depends on
    the pensions; the map is non-decreasing and bounded by the gross, so the
    iteration from zero reaches the least fixed point.
    """

    def amounts(ir: int) -> list[int]:
        out = []
        for a in items:
            if a.mode == "fixed":
                out.append(a.amount)
            elif a.mode == "gross_percent":
                out.append(percentage(gross, a.bps))
            elif a.mode == "minimum_wage_percent":
                if not params.minimum_wage:
                    raise ValueError("minimum wage not available for this competence")
                out.append(percentage(params.minimum_wage, a.bps))
            else:
                out.append(percentage(max(0, gross - inss - ir), a.bps))
        return out

    record = irrf_for(0)
    values = amounts(record["irrf"])
    for _ in range(64):
        record = irrf_for(sum(values))
        following = amounts(record["irrf"])
        if following == values:
            return values, record
        values = following
    raise ValueError("alimony calculation did not converge")


def family_allowance(
    family: Family | None,
    remuneration: int,
    params: PayrollParameters,
    active: Fraction,
) -> int:
    if family is None:
        return 0
    if not params.family_quota:
        raise ValueError("salário-família parameters not available for this competence")
    if remuneration > params.family_limit:
        return 0
    return rounded(Fraction(family.children * params.family_quota) * active)


def consigned_amounts(
    items: list[Consigned], available: int, params: PayrollParameters
) -> tuple[dict[str, int], dict[str, int]]:
    """Deduct installments in the informed order, never beyond the legal margin."""
    loan_room = percentage(available, params.consigned_loan_bps)
    card_room = percentage(available, params.consigned_card_bps)
    total_room = percentage(available, params.consigned_loan_bps + params.consigned_card_bps)
    taken: dict[str, int] = {}
    shortfall: dict[str, int] = {}
    used_loan = used_card = 0
    for c in items:
        room = (loan_room - used_loan) if c.kind == "loan" else (card_room - used_card)
        room = max(0, min(room, total_room - used_loan - used_card))
        value = min(c.installment, room)
        taken[c.contract] = value
        if value < c.installment:
            shortfall[c.contract] = c.installment - value
        if c.kind == "loan":
            used_loan += value
        else:
            used_card += value
    return taken, shortfall


def union_due(item: UnionDue | None, gross: int) -> int:
    if item is None:
        return 0
    return item.amount if item.mode == "fixed" else percentage(gross, item.bps)
