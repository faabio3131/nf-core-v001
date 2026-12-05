"""Pure sandbox planning of a monthly SELIC adjustment, without ledger writes.

T17 authenticates sources in the application layer; T18 owns booked balances.
This planner does not grant eligibility, allocate rounding residues, or authorize
a payment. Its result is not an alternative balance authority.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from datetime import date
from typing import Any

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.credit_ledger import ZERO, Amount, Command, State, add, subtract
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


def _explains_restored_gap(
    state: State, row: ComponentReview, payment: date, prior: ValuationBasis,
    reopened: Mapping[str, ValuationBasis] | None,
) -> bool:
    """Prove each restored slice and the remaining previously valued reserve.

    Keys are exact settlement IDs, not reservation IDs. Never infer an
    allocation of cents across mixed historical/current-basis components.
    """
    if row.reservation_id is None or reopened is None:
        return False
    settlements = state.restored_reservations.get(row.reservation_id, ())
    if not settlements:
        return False
    restored = ZERO
    expected_restored = 0
    prior_month = prior.as_of.replace(day=1)
    for settlement in settlements:
        basis = reopened.get(settlement)
        amount = state.compensations[settlement].amount
        if (
            basis is None or basis.as_of.replace(day=1) > prior_month
            or basis.amount.principal_cents != state.original.principal_cents
            or _interest(basis.amount.principal_cents, payment, basis) != basis.amount.selic_cents
            or _interest(amount.principal_cents, payment, basis) != amount.selic_cents
            or not isinstance(basis.rate_memory, list)
            or not isinstance(prior.rate_memory, list)
        ):
            return False
        if basis.as_of.replace(day=1) == prior_month:
            if basis.amount != prior.amount or basis.rate_memory != prior.rate_memory:
                return False
        else:
            old_closed = basis.rate_memory[:-1]
            if prior.rate_memory[:len(old_closed)] != old_closed:
                return False
        restored = add(restored, amount)
        expected_restored += _interest(amount.principal_cents, payment, prior)
    remainder = subtract(row.booked, restored)
    expected_remainder = _interest(remainder.principal_cents, payment, prior)
    return (
        remainder.selic_cents == expected_remainder
        and expected_remainder + expected_restored == row.prior_expected_selic_cents
        and restored.selic_cents - expected_restored
        == row.booked.selic_cents - row.prior_expected_selic_cents
    )


def plan_monthly_adjustment(
    state: State, payment: date, prior: ValuationBasis, current: ValuationBasis,
    *, reopened: Mapping[str, ValuationBasis] | None = None,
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
        or current.as_of.replace(day=1) < prior.as_of.replace(day=1)
    ):
        raise FiscalValidationError("monthly revaluation requires a later valuation month")
    same_month = current.as_of.replace(day=1) == prior.as_of.replace(day=1)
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
    # Exact reversed settlement slices may coexist with an already valued
    # remainder. A gap is admissible only if their historical sources and
    # both partitions reconcile, without moving a cent between components.
    explained = 0
    unexplained = False
    for row in components:
        gap = row.booked.selic_cents - row.prior_expected_selic_cents
        if not gap:
            continue
        if _explains_restored_gap(state, row, payment, prior, reopened):
            explained += gap
        else:
            unexplained = True
    if residual != explained or prior_partition or unexplained:
        blockers.append("prior_residue_requires_disposition")
    if same_month and (
        not explained or prior.amount != current.amount or prior.rate_memory != current.rate_memory
    ):
        raise FiscalValidationError("monthly revaluation requires a later valuation month")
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


def _require_special_command(state: State, command: Command, cents: int) -> None:
    if (
        not state.seen or command.expected_version != len(state.seen)
        or command.request_id in state.seen or command.reservation_id is not None
        or command.compensation_id is not None or command.amount.principal_cents != 0
        or command.amount.selic_cents != cents
    ):
        raise FiscalValidationError("invalid reviewed SELIC movement")


def apply_monthly_adjustment(
    state: State, command: Command, payment: date,
    prior: ValuationBasis, current: ValuationBasis,
    *, reopened: Mapping[str, ValuationBasis] | None = None,
) -> list[dict[str, Any]]:
    """Replay the exact deterministic lot-wide adjustment, or change nothing.

    The writer and reader must independently authenticate both sources. Origin
    is the valuation counterparty, never an extra spendable balance. Reservation
    IDs on component postings make each amount reconstructible from history.
    """
    if command.movement != "selic_revalued":
        raise FiscalValidationError("invalid monthly revaluation movement")
    result = plan_monthly_adjustment(state, payment, prior, current, reopened=reopened)
    if result.blockers or result.adjustment_cents is None or result.proposed_total is None:
        raise FiscalValidationError("monthly revaluation blocked: " + ", ".join(result.blockers))
    _require_special_command(state, command, abs(result.adjustment_cents))
    next_state = deepcopy(state)
    postings: list[dict[str, Any]] = []
    for row in result.components:
        delta = row.current_expected_selic_cents - row.booked.selic_cents
        revised = Amount(
            principal_cents=row.booked.principal_cents,
            selic_cents=row.current_expected_selic_cents,
        )
        account = "available" if row.reservation_id is None else "reserved"
        if row.reservation_id is not None:
            next_state.reservations[row.reservation_id] = revised
        change = Amount(principal_cents=0, selic_cents=abs(delta))
        if delta:
            if account == "available":
                next_state.balances["available"] = revised
            else:
                next_state.balances["reserved"] = (
                    add(next_state.balances["reserved"], change) if delta > 0
                    else subtract(next_state.balances["reserved"], change)
                )
            postings.extend([
                {
                    "account": account, "side": "debit" if delta > 0 else "credit",
                    "reservation_id": row.reservation_id, **change.model_dump(),
                },
                {"account": "origin", "side": "credit" if delta > 0 else "debit",
                 **change.model_dump()},
            ])
    next_state.original = result.proposed_total
    next_state.revalued = True
    next_state.seen.add(command.request_id)
    next_state.restored_reservations.clear()
    next_state.check()
    state.original = next_state.original
    state.balances = next_state.balances
    state.reservations = next_state.reservations
    state.revalued = True
    state.seen = next_state.seen
    state.restored_reservations = next_state.restored_reservations
    return postings


def terminal_residue_amount(state: State, payment: date, basis: ValuationBasis) -> Amount:
    """Only an authenticated positive excess on a terminally partitioned lot.

    No principal is disposed. A deficit is never filled. Open reservations
    and unexplained or unauthenticated values cannot be written off.
    """
    state.check()
    available = state.balances["available"]
    if (
        basis.amount.principal_cents != state.original.principal_cents
        or _interest(basis.amount.principal_cents, payment, basis) != basis.amount.selic_cents
        or state.balances["reserved"].total
        or available.principal_cents >= state.original.principal_cents
    ):
        raise FiscalValidationError("terminal SELIC residue is not proven")
    excess = available.selic_cents - _interest(available.principal_cents, payment, basis)
    if excess <= 0:
        raise FiscalValidationError("no positive terminal SELIC residue")
    return Amount(principal_cents=0, selic_cents=excess)


def apply_terminal_residue(
    state: State, command: Command, payment: date, basis: ValuationBasis,
) -> list[dict[str, Any]]:
    """Explicit sandbox disposition; retain total and principal, never recognize credit."""
    if command.movement != "selic_residue_disposed":
        raise FiscalValidationError("invalid SELIC residue movement")
    amount = terminal_residue_amount(state, payment, basis)
    _require_special_command(state, command, amount.selic_cents)
    after_available = subtract(state.balances["available"], amount)
    after_reversed = add(state.balances["reversed"], amount)
    state.balances["available"] = after_available
    state.balances["reversed"] = after_reversed
    state.seen.add(command.request_id)
    state.check()
    return [
        {"account": "reversed", "side": "debit", **amount.model_dump()},
        {"account": "available", "side": "credit", **amount.model_dump()},
    ]
