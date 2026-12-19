"""T18 immutable, scoped journal with replay and T17 provenance.

A journal version is one atomic double-entry document in the T01 snapshot
authority. The older T01 movement primitive is not a second balance authority.
Only homologation simulations are supported; T19 owns actual lifecycle events.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from kordena_fiscal.application.historical_audit import MAX_INPUT_BYTES, TABLE
from kordena_fiscal.application.recovery_integrity import (
    LedgerReader,
    VerifiedRecoveryScope,
    verify_scope,
)
from kordena_fiscal.application.tax_recovery import (
    PAGE_SCHEMA,
    SOURCE_SCHEMA,
    _children,
    _payments,
    _verified_t16,
)
from kordena_fiscal.application.unused_credits import VerifiedCreditUnit
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.tax.credit_ledger import (
    MAX_EVENTS,
    MAX_LOTS,
    MAX_SCAN_EVENTS,
    SCHEMA,
    Amount,
    Command,
    State,
    transition,
)
from kordena_fiscal.tax.historical_audit import IssuerContext, Strict, closed_months
from kordena_fiscal.tax.recovery_lifecycle import (
    MAX_CASE_EVENTS,
    MAX_CASE_SCAN_EVENTS,
    MAX_CASES,
    Status,
    managed_request_identity,
    validate_managed_command,
)
from kordena_fiscal.tax.selic_revaluation import (
    ValuationBasis,
    apply_monthly_adjustment,
    apply_terminal_residue,
)
from kordena_fiscal.tax.tax_recovery import (
    SCHEMA as RECOVERY_SCHEMA,
)
from kordena_fiscal.tax.tax_recovery import (
    RecoveryBatch,
    estimate,
    invoice_dates,
    selic_reference,
)
from kordena_fiscal.tax.unused_credits import Batch, Evidence, _unique_fields


class ReviewedMovement(Strict):
    command: Command
    review: Evidence

    def verify(self, scope: tuple[str, ...], issuer: Cnpj) -> None:
        expected = {
            "scope": list(scope),
            "issuer_cnpj": issuer.value,
            "simulation_only": True,
            "command": self.command.model_dump(),
        }
        raw = self.review.contents()
        if len(raw) > 16384:
            raise FiscalValidationError("ledger movement evidence exceeds 16 KiB")
        try:
            observed = json.loads(raw, object_pairs_hook=_unique_fields)
        except (ValueError, UnicodeError) as exc:
            raise FiscalValidationError("invalid ledger review JSON") from exc
        if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise FiscalValidationError("ledger reviewed movement differs from original evidence")


def journal_id(issuer: Cnpj, finding_id: str) -> str:
    # T16 identity is already SHA256(recipient/access key/item/tax). No version
    # or date of assessment in the lot key: a new T17 estimate cannot duplicate it.
    return f"credit-ledger-{issuer.value}-{finding_id}"


def _require_scope(store: EconomyStore) -> tuple[str, ...]:
    scope = store.scope_identity
    if scope[-1] != "homologation":
        raise FiscalValidationError("ledger requires non-production homologation scope")
    return scope


def _source_key(issuer: Cnpj, period: date) -> str:
    return f"tax-recovery-{issuer.value}-{period.isoformat()}"


@dataclass(frozen=True)
class SourceLot:
    amount: Amount
    as_of: str
    modality: str
    anchor: str
    receipt_id: str | None
    payment_sha256: str | None
    rate_memory: object = field(default=None, repr=False, compare=False, hash=False)

    @property
    def fiscal_identity(self) -> tuple[str, str, str | None, str | None]:
        return self.modality, self.anchor, self.receipt_id, self.payment_sha256


def _candidate(
    issuer: Cnpj, finding: dict[str, Any], tax: str, as_of: str
) -> SourceLot:
    expected_id = hashlib.sha256(
        f"{issuer.value}/{finding['access_key']}/{finding['item']}/{finding['tax']}".encode()
    ).hexdigest()
    if (
        finding["status"] != "potential"
        or finding["credit_recognized"] is not False
        or finding["tax"] != tax
        or expected_id != finding["finding_id"]
    ):
        raise FiscalValidationError("T17 finding not eligible for simulated ledger")
    amount = Amount(
        principal_cents=finding["principal_cents"], selic_cents=finding["adjustment_cents"]
    )
    if amount.total != finding["estimated_cents"] or amount.principal_cents <= 0:
        raise FiscalValidationError("T17 amount mismatch")
    modality = finding["modality"]
    receipt = finding.get("receipt_id")
    payment = finding.get("payment")
    if modality == "federal_undue_payment":
        if (
            tax not in {"pis", "cofins"}
            or not isinstance(receipt, str)
            or not receipt
            or not isinstance(payment, dict)
            or payment["receipt_id"] != receipt
            or not isinstance(payment["sha256"], str)
        ):
            raise FiscalValidationError("federal ledger receipt provenance missing")
        payment_sha = payment["sha256"]
    elif modality == "icms_bookkeeping":
        if tax != "icms" or receipt is not None or amount.selic_cents != 0:
            raise FiscalValidationError("invalid bookkeeping ledger provenance")
        payment_sha = None
    else:
        raise FiscalValidationError("unsupported ledger modality")
    return SourceLot(
        amount, as_of, modality, finding["anchor"], receipt, payment_sha,
        finding.get("rate_memory"),
    )


@dataclass(frozen=True, slots=True)
class VerifiedRecoveryBundle:
    """Recomputed source shared by the journal and the accounting dossier."""

    index: dict[str, Any]
    facts: RecoveryBatch
    batch: Batch
    t16_index: dict[str, Any]
    t16_findings: list[dict[str, Any]]
    findings: list[dict[str, Any]]


def verify_recovery_bundle(
    store: EconomyStore,
    issuer: Cnpj,
    period: date,
    version: int,
    digest: str,
    context: IssuerContext,
    as_of: date,
) -> VerifiedRecoveryBundle:
    """Recompute the exact current T17/T16/T15 source, never trust stored totals."""
    row = store.record(TABLE, _source_key(issuer, period))
    if (
        row is None
        or row["version"] != version
        or row["digest"] != digest
        or row["issuer_cnpj"] != issuer.value
        or row["competence"] != period.isoformat()
    ):
        raise FiscalValidationError("current scoped T17 snapshot required")
    index = row["content"]
    if (
        index["schema_version"] != RECOVERY_SCHEMA
        or index["recipient"] != issuer.value
        or index["competence"] != period.isoformat()
        or index["as_of"] != as_of.isoformat()
        or index["issuer_context"] != context.model_dump()
        or index["selic"] != selic_reference()
        or index["advisory_only"] is not True
        or index["credit_recognized"] is not False
        or index["realized_cents"] is not None
    ):
        raise FiscalValidationError("T17 context or cutoff changed; refresh source")
    raw = b"".join(
        base64.b64decode(part["data_b64"], validate=True)
        for part in _children(store, row, "source", SOURCE_SCHEMA)
    )
    if len(raw) > MAX_INPUT_BYTES or hashlib.sha256(raw).hexdigest() != index["input_sha256"]:
        raise FiscalValidationError("T17 source digest mismatch")
    facts = RecoveryBatch.model_validate_json(raw)
    if (
        facts.competence != period.isoformat()
        or facts.t16_version != index["t16_version"]
        or facts.t16_digest != index["t16_digest"]
    ):
        raise FiscalValidationError("T17 source binding mismatch")
    batch, findings, t16 = _verified_t16(store, issuer, period, facts, context, as_of)
    if index["historical_digest"] != t16["historical_digest"]:
        raise FiscalValidationError("T17 historical digest mismatch")
    payments = _payments(store, issuer, period, context, as_of, t16)
    computed = estimate(facts, issuer, context, as_of, findings, invoice_dates(batch), payments)
    stored = [
        finding
        for page in _children(store, row, "page", PAGE_SCHEMA)
        for finding in page["findings"]
    ]
    if computed != stored or len(stored) != index["finding_count"]:
        raise FiscalValidationError("T17 findings recomputation mismatch")
    totals: dict[str, dict[str, int]] = {}
    counts: dict[str, int] = {}
    for finding in computed:
        status = finding["status"]
        counts[status] = counts.get(status, 0) + 1
        if status == "potential":
            total = totals.setdefault(finding["tax"], {})
            for name in ("principal_cents", "adjustment_cents", "estimated_cents"):
                total[name] = total.get(name, 0) + finding[name]
    if totals != index["partial_totals_cents"] or counts != index["status_counts"]:
        raise FiscalValidationError("T17 index totals mismatch")
    return VerifiedRecoveryBundle(row, facts, batch, t16, findings, computed)


def _verified_source(
    store: EconomyStore,
    issuer: Cnpj,
    period: date,
    command: Command,
    context: IssuerContext,
    as_of: date,
) -> tuple[SourceLot, VerifiedRecoveryBundle]:
    if command.competence != period.isoformat():
        raise FiscalValidationError("T17 source binding mismatch")
    bundle = verify_recovery_bundle(
        store, issuer, period, command.recovery_version, command.recovery_digest, context, as_of,
    )
    matches = [item for item in bundle.findings if item["finding_id"] == command.finding_id]
    if len(matches) != 1:
        raise FiscalValidationError("T17 finding missing or ambiguous")
    return _candidate(issuer, matches[0], command.tax, as_of.isoformat()), bundle


def _lot_binding(command: Command) -> tuple[str, str, str]:
    return command.competence, command.finding_id, command.tax


def _source_binding(command: Command) -> tuple[int, str]:
    return command.recovery_version, command.recovery_digest


def _historical_source(
    store: EconomyStore, issuer: Cnpj, period: date, command: Command
) -> SourceLot:
    """Verify an exact immutable T17 source for historical replay, not new eligibility."""
    if command.tax == "inss":
        from kordena_fiscal.application.payroll_recovery import historical_lot

        return historical_lot(store, issuer, period, command)
    row = store.record(TABLE, _source_key(issuer, period), command.recovery_version)
    if (
        row is None
        or row["digest"] != command.recovery_digest
        or row["issuer_cnpj"] != issuer.value
        or row["competence"] != period.isoformat()
        or row["content"]["schema_version"] != RECOVERY_SCHEMA
        or row["content"]["advisory_only"] is not True
        or row["content"]["credit_recognized"] is not False
        or row["content"]["realized_cents"] is not None
    ):
        raise FiscalValidationError("original ledger source missing or changed")
    matches = [
        item
        for page in _children(store, row, "page", PAGE_SCHEMA)
        for item in page["findings"]
        if item["finding_id"] == command.finding_id
    ]
    if len(matches) != 1:
        raise FiscalValidationError("historical ledger finding missing or ambiguous")
    return _candidate(issuer, matches[0], command.tax, row["content"]["as_of"])


def _valuation_basis(source: SourceLot) -> ValuationBasis:
    if source.modality != "federal_undue_payment":
        raise FiscalValidationError("SELIC movement requires federal undue payment")
    return ValuationBasis(date.fromisoformat(source.as_of), source.amount, source.rate_memory)


def _restored_bases(
    state: State, prior: SourceLot, lookup: Callable[[tuple[int, str]], SourceLot],
) -> dict[str, ValuationBasis]:
    result = {}
    for settlements in state.restored_reservations.values():
        for settlement in settlements:
            binding = state.settlement_sources[settlement]
            source = lookup(binding)
            if source.fiscal_identity != prior.fiscal_identity:
                raise FiscalValidationError("restored reservation fiscal identity changed")
            result[settlement] = _valuation_basis(source)
    return result


def _restored_bases_for_store(
    store: EconomyStore, issuer: Cnpj, period: date, state: State,
    command: Command, prior: SourceLot,
) -> dict[str, ValuationBasis]:
    def lookup(binding: tuple[int, str]) -> SourceLot:
        return _historical_source(store, issuer, period, command.model_copy(update={
            "recovery_version": binding[0], "recovery_digest": binding[1],
        }))
    return _restored_bases(state, prior, lookup)


def _apply_valuation(
    state: State, command: Command, prior: SourceLot, current: SourceLot,
    *, reopened: Mapping[str, ValuationBasis] | None = None,
) -> list[dict[str, Any]]:
    if prior.fiscal_identity != current.fiscal_identity:
        raise FiscalValidationError("ledger fiscal identity cannot change")
    if command.movement == "selic_revalued":
        return apply_monthly_adjustment(
            state, command, date.fromisoformat(prior.anchor),
            _valuation_basis(prior), _valuation_basis(current), reopened=reopened,
        )
    return apply_terminal_residue(
        state, command, date.fromisoformat(prior.anchor), _valuation_basis(prior),
    )


def _same_booked_basis(prior: SourceLot, current: SourceLot) -> bool:
    return (
        prior.amount == current.amount and prior.fiscal_identity == current.fiscal_identity
        and prior.rate_memory == current.rate_memory
        and prior.as_of[:7] == current.as_of[:7]
    )


def _replay(
    store: EconomyStore, issuer: Cnpj, period: date, key: str
) -> tuple[State, list[dict[str, Any]]]:
    scope = _require_scope(store)
    rows = store.credit_journal_rows(key, limit=MAX_EVENTS + 1)
    if len(rows) > MAX_EVENTS:
        raise FiscalValidationError("ledger history exceeds supported bound")
    state = State()
    previous: str | None = None
    binding: tuple[str, str, str] | None = None
    previous_source: tuple[int, str] | None = None
    verified_sources: dict[tuple[int, str], SourceLot] = {}
    first_source: SourceLot | None = None
    last_date: date | None = None
    for version, row in enumerate(rows, 1):
        content = row["content"]
        reviewed = ReviewedMovement.model_validate(content["reviewed"])
        command = reviewed.command
        reviewed.verify(scope, issuer)
        validate_managed_command(command)
        event_date = date.fromisoformat(content["as_of"])
        if (
            row["version"] != version
            or row["record_id"] != key
            or row["issuer_cnpj"] != issuer.value
            or row["competence"] != period.isoformat()
            or journal_id(issuer, command.finding_id) != key
            or command.competence != period.isoformat()
            or content["schema_version"] != SCHEMA
            or content["event_version"] != version
            or content["previous_digest"] != previous
            or content["scope"] != list(scope)
            or content["issuer_cnpj"] != issuer.value
            or content["simulation_only"] is not True
            or content["credit_recognized"] is not False
            or content["realized_cents"] is not None
            or (binding is not None and _lot_binding(command) != binding)
            or (last_date is not None and event_date < last_date)
        ):
            raise FiscalValidationError("ledger history integrity mismatch")
        closed_months(period, event_date)
        if binding is None:
            binding = _lot_binding(command)
        source = _source_binding(command)
        if command.movement in {"identified", "reserved", "compensated", "selic_revalued"}:
            if source not in verified_sources:
                verified_sources[source] = _historical_source(store, issuer, period, command)
            verified = verified_sources[source]
            expected = command.amount if command.movement == "identified" else state.original
            prior_basis = verified_sources.get(previous_source) if previous_source else None
            amount_valid = (
                command.movement == "selic_revalued"
                or (
                    state.revalued and prior_basis is not None
                    and _same_booked_basis(prior_basis, verified)
                )
                or (not state.revalued and verified.amount == expected)
            )
            if not amount_valid or verified.as_of != event_date.isoformat():
                raise FiscalValidationError(
                    "historical ledger amount or cutoff differs from source"
                )
            if first_source is None:
                first_source = verified
            elif verified.fiscal_identity != first_source.fiscal_identity:
                raise FiscalValidationError("ledger fiscal identity cannot change")
        elif previous_source != source:
            raise FiscalValidationError("unwinding movement must retain last source binding")
        if command.movement in {"selic_revalued", "selic_residue_disposed"}:
            if previous_source is None or previous_source not in verified_sources:
                raise FiscalValidationError("prior SELIC valuation basis missing")
            prior = verified_sources[previous_source]
            reopened = (
                _restored_bases(state, prior, verified_sources.__getitem__)
                if command.movement == "selic_revalued" else None
            )
            postings = _apply_valuation(
                state, command, prior, verified_sources[source], reopened=reopened,
            )
        else:
            postings = transition(state, command)
        if postings != content["postings"] or state.projection() != content["balances"]:
            raise FiscalValidationError("ledger postings or balance projection mismatch")
        previous = row["digest"]
        last_date = event_date
        previous_source = source
    return state, rows


def _ledger_reader() -> LedgerReader:
    return LedgerReader(_replay, _historical_source, journal_id)


def _ledger_limits(
    *, max_lots: int | None = None, max_events: int | None = None,
    max_scan_events: int | None = None,
) -> tuple[int, int, int]:
    """Effective T18 ceilings; callers may narrow but never enlarge them."""
    return (
        MAX_LOTS if max_lots is None else min(MAX_LOTS, max_lots),
        MAX_EVENTS if max_events is None else min(MAX_EVENTS, max_events),
        MAX_SCAN_EVENTS if max_scan_events is None else min(MAX_SCAN_EVENTS, max_scan_events),
    )


def _verify_managed_scope(
    store: EconomyStore, issuer: Cnpj, *, max_cases: int = MAX_CASES,
    max_case_events: int = MAX_CASE_EVENTS, max_case_scan_events: int = MAX_CASE_SCAN_EVENTS,
    max_lots: int | None = None, max_events: int | None = None,
    max_scan_events: int | None = None,
) -> VerifiedRecoveryScope:
    _require_scope(store)
    store.lock_accounting_issuance()
    lot_bound, event_bound, scan_bound = _ledger_limits(
        max_lots=max_lots, max_events=max_events, max_scan_events=max_scan_events,
    )
    return verify_scope(
        store, issuer, _ledger_reader(), max_cases=max_cases, max_case_events=max_case_events,
        max_case_scan_events=max_case_scan_events,
        max_lots=lot_bound, max_events=event_bound, max_scan_events=scan_bound,
    )



def _require_write_capacity(
    verified: VerifiedRecoveryScope, *, key: str, period: date, movements: int,
    max_lots: int | None = None, max_events: int | None = None,
    max_scan_events: int | None = None,
) -> None:
    """Preserve reportability before a new append, under the accounting lock.

    Use only the transaction-local verified journal map, across competences.
    A replay consumes no capacity and must return before this check. A T19
    event reserves capacity for its entire posting plan, not partial writes.
    """
    if type(movements) is not int or movements < 1:
        raise FiscalValidationError("invalid prospective ledger movement count")
    lot_bound, event_bound, scan_bound = _ledger_limits(
        max_lots=max_lots, max_events=max_events, max_scan_events=max_scan_events,
    )
    journal = verified.journals.get((key, period.isoformat()))
    prior = len(journal[1]) if journal is not None else 0
    if len(verified.journals) + int(journal is None) > lot_bound:
        raise FiscalValidationError("prospective ledger lot bound exceeded")
    if prior + movements > event_bound:
        raise FiscalValidationError("prospective ledger history exceeds event bound")
    total = sum(len(rows) for _, rows in verified.journals.values())
    if total + movements > scan_bound:
        raise FiscalValidationError("prospective case reconciliation event bound exceeded")


LotKey = tuple[str, str]
CaseChange = tuple[str, LotKey, Status, str, int]
JournalChange = tuple[LotKey, State | None, int]
CapacityBudget = dict[tuple[str, str], int]


def _case_exit_slots(status: Status, kind: str) -> tuple[int, int]:
    """Case events and ledger postings for a complete permitted unwind.

    A new commitment must fund the longest immediate cancellation or
    reversal/invalidation path. Optional future reviews/revaluations are
    new events, not an entitlement to consume the emergency headroom.
    """
    if status == "requested":
        return 1, 1  # cancel
    if status == "transmitted":
        return 2, 3 if kind == "compensation" else 2  # deny, invalidate
    if status == "granted":
        return 2, 2  # deny, invalidate (withdraw_granted needs less)
    if status in {"homologated", "paid"}:
        return 2, 3  # reverse, invalidate
    if status in {"denied", "reversed"}:
        return 1, 2  # invalidate (release needs less)
    return 0, 0


def _standalone_exit_slots(state: State) -> int:
    """One exact reversal per settlement, one full release per reservation,
    then one cancellation of all remaining unencumbered value.
    """
    live = [item for item in state.compensations.values() if not item.reversed]
    reservations = {key for key, amount in state.reservations.items() if amount.total}
    reservations.update(item.reservation for item in live)
    return len(live) + len(reservations) + int(state.original != state.balances["reversed"])


def _capacity_budget(
    verified: VerifiedRecoveryScope, issuer: Cnpj, *,
    journal_change: JournalChange | None = None,
    case_change: CaseChange | None = None,
) -> tuple[CapacityBudget, CapacityBudget]:
    """Used and reserved slots from verified immutable histories, never persisted balances."""
    cases: dict[str, tuple[LotKey, Status, str, int]] = {}
    for key, (rows, status, _) in verified.case_histories.items():
        terms = rows[0]["content"]["reviewed"]["event"]["terms"]
        lot = (journal_id(issuer, terms["finding_id"]), terms["competence"])
        cases[key] = lot, status, terms["kind"], len(rows)
    if case_change is not None:
        key, lot, status, kind, count = case_change
        cases[key] = lot, status, kind, count
    case_reserves: dict[LotKey, int] = {}
    used: CapacityBudget = {}
    reserved: CapacityBudget = {}
    for key, (lot, status, kind, count) in cases.items():
        case_slots, ledger_slots = _case_exit_slots(status, kind)
        used[("case", key)] = count
        reserved[("case", key)] = case_slots
        case_reserves[lot] = case_reserves.get(lot, 0) + ledger_slots
    journals = {key: (state, len(rows)) for key, (state, rows) in verified.journals.items()}
    if journal_change is not None:
        lot, changed_state, count = journal_change
        if changed_state is None:
            changed_state = journals[lot][0]
        journals[lot] = changed_state, count
    for lot, (state, count) in journals.items():
        budget_key = ("ledger", lot[0])
        used[budget_key] = count
        reserved[budget_key] = (
            case_reserves[lot] if lot in case_reserves else _standalone_exit_slots(state)
        )
    for resource in ("case", "ledger"):
        used[(resource + "_scope", "")] = sum(
            value for (axis, _), value in used.items() if axis == resource
        )
        reserved[(resource + "_scope", "")] = sum(
            value for (axis, _), value in reserved.items() if axis == resource
        )
    return used, reserved


def _require_unwind_capacity(
    before: tuple[CapacityBudget, CapacityBudget],
    after: tuple[CapacityBudget, CapacityBudget],
    *,
    event_bound: int,
    scan_bound: int,
    case_event_bound: int,
    case_scan_bound: int,
    unwind: bool,
) -> None:
    """New admissions cannot spend another exposure's exit slots.

    A legacy history can already be overcommitted. Never enlarge a deficit;
    permit only unwinding that does not worsen it and still fits the hard
    append limits. No retroactive reservation or rewriting of history.
    """
    limits = {
        "ledger": (event_bound, "ledger history exceeds event bound"),
        "ledger_scope": (scan_bound, "case reconciliation event bound"),
        "case": (case_event_bound, "case history exceeds event bound"),
        "case_scope": (case_scan_bound, "recovery case scan exceeds event bound"),
    }
    old_used, old_reserved = before
    new_used, new_reserved = after
    for key, count in new_used.items():
        limit, error = limits[key[0]]
        excess = count + new_reserved.get(key, 0) - limit
        old_excess = max(0, old_used.get(key, 0) + old_reserved.get(key, 0) - limit)
        if excess > 0 and (not unwind or excess > old_excess):
            raise FiscalValidationError("prospective " + error + " (unwind reserve)")


def _guard_closed_federal_lot(
    issuer: Cnpj, initial: Command, original: SourceLot,
    candidate: dict[str, Any] | None, bundle: VerifiedRecoveryBundle, as_of: str,
) -> None:
    """Keep settled cents historical without authorizing receipt reallocation."""
    if candidate is not None and candidate["status"] == "potential":
        updated = _candidate(issuer, candidate, initial.tax, as_of)
        if (
            updated.amount.principal_cents != original.amount.principal_cents
            or updated.fiscal_identity != original.fiscal_identity
        ):
            raise FiscalValidationError("closed ledger lot changed principal or fiscal identity")
        return

    # A closed finding need not still be eligible. Any reviewed replacement
    # claim must preserve its exact original identity and principal.
    claim = next((
        reviewed.claim for reviewed in bundle.facts.claims
        if reviewed.claim.finding_id == initial.finding_id
    ), None)
    if claim is not None:
        correction = claim.federal_correction
        if (
            claim.tax != initial.tax
            or claim.principal_cents != original.amount.principal_cents
            or claim.modality != original.modality
            or claim.anchor != original.anchor or claim.receipt_id != original.receipt_id
            or correction is None or correction.payment_sha256 != original.payment_sha256
        ):
            raise FiscalValidationError("closed ledger lot changed principal or fiscal identity")
    # Do not silently free a receipt allocation merely because the old
    # finding disappeared or became ineligible. Require proof if it overlaps.
    for item in bundle.findings:
        if item["status"] != "potential" or item["tax"] != initial.tax:
            continue
        payment = item.get("payment") or {}
        if (
            item.get("receipt_id") != original.receipt_id
            and payment.get("sha256") != original.payment_sha256
        ):
            continue
        old_payment = (candidate or {}).get("payment") or {}
        if (
            claim is None or old_payment.get("receipt_id") != original.receipt_id
            or old_payment.get("sha256") != original.payment_sha256
        ):
            raise FiscalValidationError("closed ledger receipt allocation requires reconciliation")


def _guard_existing_lots(
    store: EconomyStore,
    issuer: Cnpj,
    period: date,
    command: Command,
    current: SourceLot,
    bundle: VerifiedRecoveryBundle,
) -> None:
    """Prevent reallocation of a booked lot and reuse of a federal payment."""
    candidates = {item["finding_id"]: item for item in bundle.findings}
    ids = store.credit_journal_ids(
        issuer, None if current.receipt_id is not None else period, limit=MAX_LOTS + 1
    )
    if len(ids) > MAX_LOTS:
        raise FiscalValidationError("ledger overlap check exceeds supported lot bound")
    scanned = 0
    for key, competence in ids:
        if key == journal_id(issuer, command.finding_id):
            continue
        first = store.record(TABLE, key, 1)
        if first is None:
            raise FiscalValidationError("ledger lot first event missing")
        initial = Command.model_validate(first["content"]["reviewed"]["command"])
        other_period = date.fromisoformat(competence)
        # Cross-competence receipt identity is independent of tax. PIS and
        # Cofins may share one receipt only within a single competence.
        if other_period == period and initial.tax != command.tax:
            continue
        if other_period != period and (
            current.receipt_id is None or initial.tax not in {"pis", "cofins", "inss"}
        ):
            continue
        state, rows = _replay(store, issuer, other_period, key)
        scanned += len(rows)
        if scanned > MAX_SCAN_EVENTS:
            raise FiscalValidationError("ledger overlap check exceeds event bound")
        if state.balances["reversed"] == state.original:
            continue
        original = _historical_source(store, issuer, other_period, initial)
        if other_period != period:
            if current.receipt_id is not None and original.receipt_id is not None and (
                current.receipt_id == original.receipt_id
                or current.payment_sha256 == original.payment_sha256
            ):
                raise FiscalValidationError("federal receipt already attributed to another period")
            continue
        candidate = candidates.get(initial.finding_id)
        if (
            original.modality == "federal_undue_payment"
            and not state.balances["available"].total
            and not state.balances["reserved"].total
        ):
            _guard_closed_federal_lot(
                issuer, initial, original, candidate, bundle, current.as_of,
            )
            continue
        # An open lot still needs the exact current valuation and fiscal identity.
        if candidate is None or candidate["status"] != "potential":
            raise FiscalValidationError("active ledger lot absent from current T17")
        updated = _candidate(issuer, candidate, command.tax, current.as_of)
        last = Command.model_validate(rows[-1]["content"]["reviewed"]["command"])
        booked = _historical_source(store, issuer, other_period, last) if state.revalued else None
        amount_changed = (
            not _same_booked_basis(booked, updated) if booked else updated.amount != state.original
        )
        if amount_changed or updated.fiscal_identity != original.fiscal_identity:
            raise FiscalValidationError("active ledger lot changed in current T17")


def post_movement(
    store: EconomyStore,
    issuer: Cnpj,
    reviewed: ReviewedMovement,
    *,
    context: IssuerContext,
    as_of: date,
    unit: VerifiedCreditUnit,
) -> dict[str, Any]:
    """T18 entrypoint; T19-managed lots cannot be mutated outside their case."""
    return _post_movement(store, issuer, reviewed, context=context, as_of=as_of, unit=unit)


def _post_movement(
    store: EconomyStore,
    issuer: Cnpj,
    reviewed: ReviewedMovement,
    *,
    context: IssuerContext,
    as_of: date,
    unit: VerifiedCreditUnit,
    managed: bool = False,
    payroll: bool = False,
) -> dict[str, Any]:
    """Internal shared journal writer. T19 calls only inside its atomic service."""
    scope = _require_scope(store)
    if not isinstance(unit, VerifiedCreditUnit):
        raise FiscalValidationError("verified credit recipient unit required")
    unit.require(scope, issuer)
    reviewed.verify(scope, issuer)
    command = reviewed.command
    if (command.tax == "inss") != payroll or (
        payroll and (managed or command.movement not in {"identified", "reversed"})
    ):
        raise FiscalValidationError("payroll lot requires dedicated review")
    period = date.fromisoformat(command.competence)
    closed_months(period, as_of)
    key = journal_id(issuer, command.finding_id)
    # Same scoped lock as T13/T14/T15/T16/T17 snapshot mutations. No race
    # between checking the current source and publishing a journal version.
    store.lock_state_review_import(key, key)
    # No public T18 write (including a replay) may conceal a broken T19 link.
    # T19 has already validated and budgeted its complete plan under this lock.
    verified = None if managed else _verify_managed_scope(store, issuer)
    state, history = _replay(store, issuer, period, key)
    is_managed = validate_managed_command(command) is not None
    if managed != is_managed or (not managed and (
        command.movement in {"restituted", "restitution_reversed"}
        or any(managed_request_identity(request) is not None for request in state.seen)
        or any(
            ref is not None and managed_request_identity(ref) is not None
            for ref in (command.reservation_id, command.compensation_id)
        )
    )):
        raise FiscalValidationError("T19 managed ledger requires lifecycle service")
    for row in history:
        prior = row["content"]["reviewed"]
        if prior["command"]["request_id"] == command.request_id:
            if prior != reviewed.model_dump():
                raise FiscalValidationError("ledger request id conflict")
            return {
                "version": row["version"], "digest": row["digest"], "replay": True,
                "balances": row["content"]["balances"], "simulation_only": True,
                "current_version": len(history), "current_balances": state.projection(),
            }
    if len(history) != command.expected_version or len(history) >= MAX_EVENTS:
        raise FiscalValidationError("ledger optimistic version conflict")
    before_budget = None
    if verified is not None:
        _require_write_capacity(verified, key=key, period=period, movements=1)
        before_budget = _capacity_budget(verified, issuer)
    if history:
        last = Command.model_validate(history[-1]["content"]["reviewed"]["command"])
        if _lot_binding(last) != _lot_binding(command):
            raise FiscalValidationError("ledger lot identity cannot change")
        if (
            command.movement not in {"identified", "reserved", "compensated", "selic_revalued"}
            and _source_binding(last) != _source_binding(command)
        ):
            raise FiscalValidationError("unwinding movement must retain last source binding")
        if as_of < date.fromisoformat(history[-1]["content"]["as_of"]):
            raise FiscalValidationError("ledger event date moved backwards")
    prior_source: SourceLot | None = None
    current: SourceLot | None
    if history:
        last = Command.model_validate(history[-1]["content"]["reviewed"]["command"])
        prior_source = _historical_source(store, issuer, period, last)
    if payroll and command.movement == "identified":
        current = _historical_source(store, issuer, period, command)
        if current.amount != command.amount or current.as_of != as_of.isoformat():
            raise FiscalValidationError("payroll source differs from movement")
    elif command.movement in {"identified", "reserved", "compensated", "selic_revalued"}:
        current, bundle = _verified_source(store, issuer, period, command, context, as_of)
        expected = command.amount if command.movement == "identified" else state.original
        amount_valid = (
            command.movement == "selic_revalued"
            or (
                state.revalued and prior_source is not None
                and _same_booked_basis(prior_source, current)
            )
            or (not state.revalued and current.amount == expected)
        )
        if not amount_valid:
            raise FiscalValidationError("ledger identification differs from current T17 amount")
        if history:
            first = Command.model_validate(history[0]["content"]["reviewed"]["command"])
            original = _historical_source(store, issuer, period, first)
            if original.fiscal_identity != current.fiscal_identity:
                raise FiscalValidationError("ledger fiscal identity cannot change")
        if command.movement != "selic_revalued":
            _guard_existing_lots(store, issuer, period, command, current, bundle)
        else:
            if verified is not None:
                _reconcile_verified(store, issuer, verified)
    else:
        current = prior_source
    if command.movement in {"selic_revalued", "selic_residue_disposed"}:
        if prior_source is None or current is None:
            raise FiscalValidationError("prior SELIC valuation basis missing")
        restored = (
            _restored_bases_for_store(store, issuer, period, state, command, prior_source)
            if command.movement == "selic_revalued" else None
        )
        postings = _apply_valuation(state, command, prior_source, current, reopened=restored)
    else:
        postings = transition(state, command)
    version = len(history) + 1
    if verified is not None and before_budget is not None:
        after_budget = _capacity_budget(
            verified, issuer, journal_change=((key, period.isoformat()), state, version),
        )
        _, event_bound, scan_bound = _ledger_limits()
        _require_unwind_capacity(
            before_budget, after_budget, event_bound=event_bound, scan_bound=scan_bound,
            case_event_bound=MAX_CASE_EVENTS, case_scan_bound=MAX_CASE_SCAN_EVENTS,
            unwind=command.movement in {
                "released", "reversed", "compensation_reversed", "restitution_reversed",
            },
        )
    projection = state.projection()
    digest = store.append_snapshot(
        record_id=key,
        version=version,
        competence=period,
        issuer=issuer,
        content={
            "schema_version": SCHEMA,
            "event_version": version,
            "previous_digest": history[-1]["digest"] if history else None,
            "scope": list(scope),
            "issuer_cnpj": issuer.value,
            "as_of": as_of.isoformat(),
            "reviewed": reviewed.model_dump(),
            "postings": postings,
            "balances": projection,
            "simulation_only": True,
            "credit_recognized": False,
            "realized_cents": None,
        },
    )
    return {
        "version": version, "digest": digest, "replay": False,
        "balances": projection, "simulation_only": True,
        "current_version": version, "current_balances": projection,
    }


def reconcile(
    store: EconomyStore, issuer: Cnpj, period: date | None = None
) -> dict[str, Any]:
    """Reconcile every recorded lot by tax/competence, with no silent truncation."""
    _require_scope(store)
    if period is not None and (type(period) is not date or period.day != 1):
        raise FiscalValidationError("invalid ledger reporting competence")
    verified = _verify_managed_scope(store, issuer)
    return _reconcile_verified(store, issuer, verified, period)


def _reconcile_verified(
    store: EconomyStore, issuer: Cnpj, verified: VerifiedRecoveryScope,
    period: date | None = None,
) -> dict[str, Any]:
    """Aggregate the already verified, locked transaction-local journal replay."""
    ids = [key for key in verified.journals if period is None or key[1] == period.isoformat()]
    totals: dict[str, dict[str, dict[str, int]]] = {}
    periods: dict[str, dict[str, dict[str, dict[str, int]]]] = {}
    entries = 0
    receipt_periods: dict[tuple[str, str], str] = {}

    def accumulate(
        target: dict[str, dict[str, dict[str, int]]],
        tax: str,
        projection: dict[str, Any],
    ) -> None:
        bucket = target.setdefault(tax, {})
        for name in (
            "identified", "available", "reserved", "compensated", "reversed", "restituted"
        ):
            if name == "restituted" and name not in projection:
                continue
            account = bucket.setdefault(name, {})
            for component in ("principal_cents", "selic_cents"):
                account[component] = account.get(component, 0) + projection[name][component]
                if account[component] > 2**63 - 1:
                    raise FiscalValidationError("ledger aggregate exceeds bigint range")

    for key, competence in ids:
        state, rows = verified.journals[key, competence]
        initial = Command.model_validate(rows[0]["content"]["reviewed"]["command"])
        tax = initial.tax
        if state.balances["reversed"] != state.original and tax in {"pis", "cofins", "inss"}:
            source = _historical_source(store, issuer, date.fromisoformat(competence), initial)
            for kind, value in (
                ("receipt", source.receipt_id), ("payment", source.payment_sha256)
            ):
                if value is None:
                    raise FiscalValidationError("federal ledger receipt provenance missing")
                bound = receipt_periods.setdefault((kind, value), competence)
                if bound != competence:
                    raise FiscalValidationError(
                        "federal receipt already attributed to another period"
                    )
        projection = state.projection()
        accumulate(totals, tax, projection)
        accumulate(periods.setdefault(competence, {}), tax, projection)
        entries += len(rows)
        if entries > MAX_SCAN_EVENTS:
            raise FiscalValidationError("ledger report exceeds supported event bound")
    return {
        "by_tax": totals,
        "by_competence": periods,
        "lot_count": len(ids),
        "event_count": entries,
        "simulation_only": True,
        "historical_balances_not_current_entitlement": True,
        "credit_recognized": False,
        "realized_cents": None,
    }


def history(
    store: EconomyStore, issuer: Cnpj, period: date, finding_id: str
) -> dict[str, Any]:
    """Return the complete verified journal, not a best-effort list of movements."""
    _require_scope(store)
    verified = _verify_managed_scope(store, issuer)
    return _history_verified(issuer, period, finding_id, verified)


def _history_verified(
    issuer: Cnpj, period: date, finding_id: str, verified: VerifiedRecoveryScope,
) -> dict[str, Any]:
    """Project one journal from the transaction-local full-scope verification."""
    key = journal_id(issuer, finding_id)
    journal = verified.journals.get((key, period.isoformat()))
    if journal is None:
        raise FiscalValidationError("ledger lot missing")
    state, rows = journal
    return {
        "record_id": key,
        "events": rows,
        "balances": state.projection(),
        "simulation_only": True,
        "historical_balances_not_current_entitlement": True,
    }
