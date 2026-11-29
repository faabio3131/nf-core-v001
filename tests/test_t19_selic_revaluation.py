"""Pure T19 monthly adjustment planning with authentic-shaped synthetic memories."""

from copy import deepcopy
from datetime import date

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.credit_ledger import ZERO, Amount, Compensation, State
from kordena_fiscal.tax.selic_revaluation import ValuationBasis, plan_monthly_adjustment
from kordena_fiscal.tax.tax_recovery import federal_interest, federal_interest_from_memory

PAYMENT = date(2026, 1, 20)
NOV = date(2026, 11, 24)
DEC = date(2026, 12, 1)


def _bases(principal):
    projected = federal_interest(principal, PAYMENT, NOV)
    assert projected is not None
    amount, memory = projected
    later = [dict(row) for row in memory]
    # Synthetic 100 pb for November: not an official December table.
    later[-1]["kind"] = "selic"
    later.append({"competence": DEC.isoformat(), "basis_points": 100, "kind": "final_month"})
    current = federal_interest_from_memory(principal, PAYMENT, DEC, later)
    assert current is not None
    return (
        ValuationBasis(NOV, Amount(principal_cents=principal, selic_cents=amount), memory),
        ValuationBasis(DEC, Amount(principal_cents=principal, selic_cents=current), later),
    )


def _amount(principal, interest):
    return Amount(principal_cents=principal, selic_cents=interest)


def test_monthly_adjustment_preserves_closed_values_and_each_reservation():
    prior, current = _bases(100000)
    state = State(original=prior.amount)
    state.balances.update({
        "available": _amount(20000, 2190), "reserved": _amount(30000, 3285),
        "restituted": _amount(50000, 5475),
    })
    state.reservations.update({"a": _amount(10000, 1095), "b": _amount(20000, 2190)})
    state.compensations["paid"] = Compensation(
        "closed", _amount(50000, 5475), destination="restituted",
    )
    before = deepcopy(state)
    plan = plan_monthly_adjustment(state, PAYMENT, prior, current)
    assert not plan.blockers
    assert plan.adjustment_cents == 500
    assert plan.closed_unchanged == _amount(50000, 5475)
    assert plan.proposed_total == _amount(100000, 11450)
    assert [(row.reservation_id, row.current_expected_selic_cents) for row in plan.components] == [
        (None, 2390), ("a", 1195), ("b", 2390),
    ]
    assert state == before


def test_terminal_rounding_residue_is_not_disguised_as_monthly_adjustment():
    prior, current = _bases(334)
    state = State(original=prior.amount)
    state.balances.update({"available": _amount(1, 1), "reversed": _amount(333, 36)})
    before = deepcopy(state)
    plan = plan_monthly_adjustment(state, PAYMENT, prior, current)
    assert plan.booked_residual_cents == 1
    assert "prior_residue_requires_disposition" in plan.blockers
    assert plan.adjustment_cents is None
    assert plan.proposed_total is None
    assert state == before


def test_new_partition_difference_is_not_allocated_to_a_reservation():
    prior, current = _bases(13)
    state = State(original=prior.amount)
    state.balances.update({"available": _amount(4, 0), "reserved": _amount(9, 1)})
    state.reservations["a"] = _amount(9, 1)
    plan = plan_monthly_adjustment(state, PAYMENT, prior, current)
    assert plan.prior_partition_difference_cents == 0
    assert plan.current_partition_difference_cents == -1
    assert plan.blockers == ("current_partition_requires_reconciliation",)
    assert plan.adjustment_cents is None


def test_zero_delta_for_small_open_principal():
    prior, current = _bases(1)
    state = State(original=prior.amount)
    state.balances["available"] = prior.amount
    plan = plan_monthly_adjustment(state, PAYMENT, prior, current)
    assert not plan.blockers
    assert plan.adjustment_cents == 0
    assert plan.proposed_total == prior.amount


def test_no_open_principal_does_not_revalue_settled_history():
    prior, current = _bases(100)
    state = State(original=prior.amount)
    state.balances["restituted"] = prior.amount
    state.compensations["paid"] = Compensation("a", prior.amount, destination="restituted")
    plan = plan_monthly_adjustment(state, PAYMENT, prior, current)
    assert plan.open_before == ZERO
    assert plan.closed_unchanged == prior.amount
    assert plan.blockers == ("no_open_principal",)
    assert plan.proposed_total is None


def test_rejects_missing_or_mismatched_source_and_nonforward_month():
    prior, current = _bases(100)
    state = State(original=prior.amount)
    state.balances["available"] = prior.amount
    with pytest.raises(FiscalValidationError, match="basis unavailable"):
        plan_monthly_adjustment(state, PAYMENT, prior, ValuationBasis(DEC, current.amount, None))
    with pytest.raises(FiscalValidationError, match="source amount mismatch"):
        plan_monthly_adjustment(
            state, PAYMENT, prior, ValuationBasis(
                DEC, _amount(100, current.amount.selic_cents + 1), current.rate_memory,
            ),
        )
    with pytest.raises(FiscalValidationError, match="principal changed"):
        plan_monthly_adjustment(
            state, PAYMENT, prior, ValuationBasis(DEC, _amount(101, 0), current.rate_memory),
        )
    with pytest.raises(FiscalValidationError, match="later valuation month"):
        plan_monthly_adjustment(state, PAYMENT, prior, prior)


def test_changed_closed_month_is_not_an_ordinary_extension():
    prior, current = _bases(100)
    memory = [dict(row) for row in current.rate_memory]
    memory[0]["basis_points"] = 1
    value = federal_interest_from_memory(100, PAYMENT, DEC, memory)
    assert value is not None
    state = State(original=prior.amount)
    state.balances["available"] = prior.amount
    plan = plan_monthly_adjustment(
        state, PAYMENT, prior, ValuationBasis(DEC, _amount(100, value), memory),
    )
    assert "historical_rate_correction_requires_review" in plan.blockers
    assert plan.adjustment_cents is None
