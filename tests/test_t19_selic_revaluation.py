"""Pure T19 monthly adjustment planning with authentic-shaped synthetic memories."""

from copy import deepcopy
from datetime import date

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.credit_ledger import ZERO, Amount, Command, Compensation, State, transition
from kordena_fiscal.tax.selic_revaluation import (
    ValuationBasis,
    apply_monthly_adjustment,
    apply_terminal_residue,
    plan_monthly_adjustment,
)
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


def _special(movement, cents):
    return Command.model_validate({
        "competence": "2026-01-01", "finding_id": "a" * 64, "tax": "pis",
        "recovery_version": 2, "recovery_digest": "b" * 64,
        "expected_version": 1, "request_id": "adjusted", "movement": movement,
        "amount": {"principal_cents": 0, "selic_cents": cents},
        "review_reference": "reviewed",
    })


def test_apply_adjustment_changes_only_open_components_and_exact_postings():
    prior, current = _bases(100000)
    state = State(original=prior.amount, seen={"identified"})
    state.balances.update({
        "available": _amount(20000, 2190), "reserved": _amount(30000, 3285),
        "restituted": _amount(50000, 5475),
    })
    state.reservations.update({"a": _amount(10000, 1095), "b": _amount(20000, 2190)})
    state.compensations["paid"] = Compensation(
        "closed", _amount(50000, 5475), destination="restituted",
    )
    before = deepcopy(state)
    with pytest.raises(FiscalValidationError, match="invalid reviewed SELIC movement"):
        apply_monthly_adjustment(state, _special("selic_revalued", 501), PAYMENT, prior, current)
    assert state == before
    postings = apply_monthly_adjustment(
        state, _special("selic_revalued", 500), PAYMENT, prior, current,
    )
    assert state.revalued
    assert state.original == _amount(100000, 11450)
    assert state.balances["available"] == _amount(20000, 2390)
    assert state.reservations == {"a": _amount(10000, 1195), "b": _amount(20000, 2390)}
    assert state.compensations == before.compensations
    assert state.balances["restituted"] == before.balances["restituted"]
    for side in ("debit", "credit"):
        assert sum(row["selic_cents"] for row in postings if row["side"] == side) == 500
    assert all(row["principal_cents"] == 0 for row in postings)
    state.check()


def test_apply_zero_delta_advances_authenticated_basis_without_minting_cents():
    prior, current = _bases(1)
    state = State(original=prior.amount, seen={"identified"})
    state.balances["available"] = prior.amount
    assert apply_monthly_adjustment(
        state, _special("selic_revalued", 0), PAYMENT, prior, current,
    ) == []
    assert state.revalued
    assert state.original == prior.amount
    assert state.seen == {"identified", "adjusted"}


def test_explicit_residual_disposition_preserves_principal_and_cannot_repeat():
    prior, _ = _bases(334)
    state = State(original=prior.amount, seen={"identified"})
    state.balances.update({"available": _amount(1, 1), "reversed": _amount(333, 36)})
    before = deepcopy(state)
    with pytest.raises(FiscalValidationError, match="invalid reviewed SELIC movement"):
        apply_terminal_residue(state, _special("selic_residue_disposed", 2), PAYMENT, prior)
    assert state == before
    postings = apply_terminal_residue(
        state, _special("selic_residue_disposed", 1), PAYMENT, prior,
    )
    assert postings == [
        {"account": "reversed", "side": "debit", "principal_cents": 0, "selic_cents": 1},
        {"account": "available", "side": "credit", "principal_cents": 0, "selic_cents": 1},
    ]
    assert state.balances["available"] == _amount(1, 0)
    assert state.balances["reversed"] == _amount(333, 37)
    assert state.original == before.original
    with pytest.raises(FiscalValidationError, match="no positive terminal SELIC residue"):
        apply_terminal_residue(state, _special("selic_residue_disposed", 1), PAYMENT, prior)


def test_restored_old_settlement_needs_exact_provenance_for_same_month_reconciliation():
    old, current = _bases(100000)
    state = State(original=_amount(100000, 11450), seen={"identified"})
    state.balances.update({
        "available": _amount(50000, 5975), "reserved": _amount(50000, 5475),
    })
    state.reservations["restored"] = _amount(50000, 5475)
    state.compensations["paid"] = Compensation(
        "restored", _amount(50000, 5475), reversed=True, destination="restituted",
    )
    state.settlement_sources["paid"] = (1, "a" * 64)
    state.restored_reservations["restored"] = ("paid",)
    before = deepcopy(state)
    with pytest.raises(FiscalValidationError, match="later valuation month"):
        plan_monthly_adjustment(state, PAYMENT, current, current)
    assert state == before
    plan = plan_monthly_adjustment(
        state, PAYMENT, current, current, reopened={"paid": old},
    )
    assert not plan.blockers
    assert plan.adjustment_cents == 500
    apply_monthly_adjustment(
        state, _special("selic_revalued", 500), PAYMENT, current, current,
        reopened={"paid": old},
    )
    assert state.reservations["restored"] == _amount(50000, 5975)
    assert state.original == current.amount
    assert state.compensations == before.compensations
    assert not state.restored_reservations
    with pytest.raises(FiscalValidationError, match="later valuation month"):
        plan_monthly_adjustment(
            state, PAYMENT, current, current, reopened={"paid": old},
        )


def test_mixed_restorations_reconcile_only_exact_historical_slices():
    old, current = _bases(100000)
    state = State(original=_amount(100000, 11450), seen={"identified"})
    state.balances["reserved"] = _amount(50000, 5975)
    state.balances["compensated"] = _amount(50000, 5475)
    state.reservations["mixed"] = _amount(50000, 5975)
    state.compensations.update({
        "first": Compensation("mixed", _amount(20000, 2190)),
        "second": Compensation("mixed", _amount(30000, 3285)),
    })
    state.settlement_sources.update({"first": (1, "a" * 64), "second": (1, "a" * 64)})
    for settlement in ("first", "second"):
        command = _special("compensation_reversed", 0).model_dump()
        command.update({
            "expected_version": len(state.seen), "request_id": f"reverse-{settlement}",
            "compensation_id": settlement,
            "amount": state.compensations[settlement].amount.model_dump(),
        })
        transition(state, Command.model_validate(command))
    assert state.restored_reservations == {"mixed": ("first", "second")}
    assert state.reservations["mixed"] == _amount(100000, 11450)
    before = deepcopy(state)
    with pytest.raises(FiscalValidationError, match="later valuation month"):
        plan_monthly_adjustment(state, PAYMENT, current, current, reopened={"first": old})
    assert state == before
    bases = {"first": old, "second": old}
    command = _special("selic_revalued", 500).model_copy(
        update={"expected_version": len(state.seen)},
    )
    apply_monthly_adjustment(state, command, PAYMENT, current, current, reopened=bases)
    assert state.reservations["mixed"] == current.amount
    assert state.original == current.amount
    assert state.compensations == before.compensations
    assert not state.restored_reservations


def test_partial_consumption_of_restored_reserve_drops_ambiguous_attribution():
    old, current = _bases(100000)
    state = State(original=_amount(100000, 11450), seen={"identified"})
    state.balances["reserved"] = state.original
    state.reservations["mixed"] = state.original
    state.compensations["paid"] = Compensation("mixed", _amount(50000, 5475), reversed=True)
    state.settlement_sources["paid"] = (1, "a" * 64)
    state.restored_reservations["mixed"] = ("paid",)
    release = _special("released", 0).model_dump()
    release.update({
        "request_id": "partial-release", "reservation_id": "mixed",
        "amount": _amount(10000, 1195).model_dump(),
    })
    transition(state, Command.model_validate(release))
    assert not state.restored_reservations
    before = deepcopy(state)
    with pytest.raises(FiscalValidationError, match="later valuation month"):
        plan_monthly_adjustment(state, PAYMENT, current, current, reopened={"paid": old})
    assert state == before


def test_restoration_from_payment_month_with_empty_rate_memory():
    payment = date(2026, 2, 20)
    old = ValuationBasis(date(2026, 2, 25), _amount(200, 0), [])
    day = date(2026, 4, 1)
    projected = federal_interest(200, payment, day)
    assert projected is not None
    interest, memory = projected
    current = ValuationBasis(day, _amount(200, interest), memory)
    slice_interest = federal_interest_from_memory(100, payment, day, memory)
    assert slice_interest is not None and slice_interest * 2 == interest
    state = State(original=_amount(200, slice_interest), seen={"identified"})
    state.balances["reserved"] = state.original
    state.reservations["mixed"] = state.original
    state.compensations["old"] = Compensation("mixed", _amount(100, 0), reversed=True)
    state.settlement_sources["old"] = (1, "a" * 64)
    state.restored_reservations["mixed"] = ("old",)
    before = deepcopy(state)
    result = plan_monthly_adjustment(state, payment, current, current, reopened={"old": old})
    assert not result.blockers and result.adjustment_cents == slice_interest
    assert state == before
    apply_monthly_adjustment(
        state, _special("selic_revalued", slice_interest), payment, current, current,
        reopened={"old": old},
    )
    assert state.original == current.amount
    assert state.reservations["mixed"] == current.amount
    assert state.compensations == before.compensations
    assert not state.restored_reservations
