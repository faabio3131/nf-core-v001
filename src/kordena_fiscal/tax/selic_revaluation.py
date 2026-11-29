"""Pure sandbox planning of a monthly SELIC adjustment, without ledger writes.

T17 authenticates sources in the application layer; T18 owns booked balances.
This planner does not grant eligibility, allocate rounding residues, or authorize
a payment. Its result is not an alternative balance authority.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.credit_ledger import Amount, State, add, subtract
from kordena_fiscal.tax.tax_recovery import federal_interest_from_memory


@dataclass(frozen=True)
class ValuationBasis:
    as_of: date
    amount: Amount
    rate_memory: object


@dataclass(frozen=True)
class ComponentReview:
    reservation_id: str | None
    booked: Amount
    prior_expected_selic_cents: int
    current_expected_selic_cents: int


@dataclass(frozen=True)
class MonthlyAdjustmentPlan:
    """Only a balanced, unblocked plan supplies a proposed adjustment."""

    components: tuple[ComponentReview, ...]
    open_before: Amount
    closed_unchanged: Amount
    prior_expected_open_selic_cents: int
    current_expected_open_selic_cents: int
    prior_partition_difference_cents: int
    current_partition_difference_cents: int
    booked_residual_cents: int
    blockers: tuple[str, ...]
    adjustment_cents: int | None
    proposed_total: Amount | None


def _interest(principal: int, payment: date, basis: ValuationBasis) -> int:
    value = federal_interest_from_memory(principal, payment, basis.as_of, basis.rate_memory)
    if value is None:
        raise FiscalValidationError("monthly revaluation basis unavailable")
    return value


def plan_monthly_adjustment(
    state: State, payment: date, prior: ValuationBasis, current: ValuationBasis,
) -> MonthlyAdjustmentPlan:
    """Derive a candidate from a replayed lot and two authenticated T17 sources.

    Callers must establish the same scope, lot, tax, receipt, anchor and exact
    source version/digest, under the ledger lock. Do not pass caller-supplied
    rate memories. A later writer must persist and replay the exact plan before
    changing any balance. Settlements and invalidations keep booked values.
    """
    state.check()
    if (
        type(payment) is not date
        or type(prior.as_of) is not date or type(current.as_of) is not date
        or current.as_of.replace(day=1) <= prior.as_of.replace(day=1)
    ):
        raise FiscalValidationError("monthly revaluation requires a later valuation month")
    principal = state.original.principal_cents
    if (
        principal <= 0
        or prior.amount.principal_cents != principal
        or current.amount.principal_cents != principal
    ):
        raise FiscalValidationError("monthly revaluation principal changed")
    for basis in (prior, current):
        if _interest(principal, payment, basis) != basis.amount.selic_cents:
            raise FiscalValidationError("monthly revaluation source amount mismatch")

    open_before = add(state.balances["available"], state.balances["reserved"])
    closed = subtract(state.original, open_before)
    prior_open = _interest(open_before.principal_cents, payment, prior)
    current_open = _interest(open_before.principal_cents, payment, current)
    rows: list[tuple[str | None, Amount]] = [(None, state.balances["available"])] + [
        (key, amount) for key, amount in sorted(state.reservations.items()) if amount.total
    ]
    components = tuple(
        ComponentReview(
            key, amount,
            _interest(amount.principal_cents, payment, prior),
            _interest(amount.principal_cents, payment, current),
        )
        for key, amount in rows
    )
    prior_partition = sum(row.prior_expected_selic_cents for row in components) - prior_open
    current_partition = sum(row.current_expected_selic_cents for row in components) - current_open
    residual = open_before.selic_cents - prior_open
    blockers = []
    if open_before.principal_cents == 0:
        blockers.append("no_open_principal")
    if residual or prior_partition or any(
        row.booked.selic_cents != row.prior_expected_selic_cents for row in components
    ):
        blockers.append("prior_residue_requires_disposition")
    if current_partition:
        blockers.append("current_partition_requires_reconciliation")
    # A changed historical closed-month rate is a correction, not an ordinary
    # monthly extension. Do not silently apply it, even if the net delta is zero.
    if not isinstance(prior.rate_memory, list) or not isinstance(current.rate_memory, list):
        raise FiscalValidationError("monthly revaluation basis unavailable")
    old_closed = prior.rate_memory[:-1]
    if current.rate_memory[:len(old_closed)] != old_closed:
        blockers.append("historical_rate_correction_requires_review")

    proposed = None
    delta = None
    if not blockers:
        delta = current_open - open_before.selic_cents
        proposed = add(closed, Amount(
            principal_cents=open_before.principal_cents, selic_cents=current_open,
        ))
        if (
            proposed.principal_cents != principal
            or proposed.selic_cents - state.original.selic_cents != delta
        ):
            raise FiscalValidationError("monthly revaluation conservation mismatch")
    return MonthlyAdjustmentPlan(
        components, open_before, closed, prior_open, current_open, prior_partition,
        current_partition, residual, tuple(blockers), delta, proposed,
    )
