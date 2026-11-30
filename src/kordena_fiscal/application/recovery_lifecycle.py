"""T19 case service, using T18 as its sole monetary authority.

All provider outcomes are explicit sandbox events. No network, fiscal
transmission, bank settlement or recognition of a real tax credit occurs here.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from psycopg.errors import LockNotAvailable

from kordena_fiscal.application.credit_ledger import (
    ReviewedMovement,
    _capacity_budget,
    _guard_existing_lots,
    _historical_source,
    _ledger_limits,
    _ledger_reader,
    _post_movement,
    _reconcile_verified,
    _replay,
    _require_unwind_capacity,
    _require_write_capacity,
    _restored_bases_for_store,
    _same_booked_basis,
    _valuation_basis,
    _verified_source,
    _verify_managed_scope,
    journal_id,
    verify_recovery_bundle,
)
from kordena_fiscal.application.recovery_integrity import (
    ReviewedEvent as ReviewedEvent,
)
from kordena_fiscal.application.recovery_integrity import (
    VerifiedRecoveryScope,
    _ledger_command,
    _scope,
    _validate_amount,
    _validate_payment,
    applied_lot_projection,
    case_history,
    effective_case_terms,
    payment_projection,
    require_payment_review,
    revaluation_projection,
)
from kordena_fiscal.application.recovery_integrity import (
    case_key as case_key,
)
from kordena_fiscal.application.unused_credits import VerifiedCreditUnit, verify_credit_unit
from kordena_fiscal.cognitive.historical_audit_api import historical_issuer_context
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.persistence.recovery_authority_schema import (
    RECOVERY_AUTHORITY_BODY,
    RECOVERY_AUTHORITY_CHECK_SQL,
    RECOVERY_AUTHORITY_CONFLICT,
    RECOVERY_AUTHORITY_READ_SQL,
    RECOVERY_AUTHORITY_TABLES,
)
from kordena_fiscal.security.human_identity import (
    AuthenticatedHuman,
    HumanIdentityService,
    PortalPermission,
    PortalRole,
)
from kordena_fiscal.tax.credit_ledger import (
    MAX_EVENTS,
    MAX_LOTS,
    MAX_SCAN_EVENTS,
    Amount,
    Command,
    State,
)
from kordena_fiscal.tax.historical_audit import IssuerContext, closed_months
from kordena_fiscal.tax.recovery_lifecycle import (
    MAX_CASE_EVENTS,
    MAX_CASE_MOVEMENTS,
    MAX_CASE_SCAN_EVENTS,
    MAX_CASES,
    SCHEMA_V2,
    SCHEMA_V3,
    Event,
    Status,
    alert,
    managed_request_identity,
    plan,
)
from kordena_fiscal.tax.selic_residual import require_selic_reservation, selic_reconciliation
from kordena_fiscal.tax.selic_revaluation import plan_monthly_adjustment, terminal_residue_amount

LOCAL = ZoneInfo("America/Sao_Paulo")
TABLE = "fm_economy_snapshots"


def _reviewed(scope: tuple[str, ...], issuer: Cnpj, command: Command) -> ReviewedMovement:
    data = json.dumps({
        "scope": list(scope),
        "issuer_cnpj": issuer.value,
        "simulation_only": True,
        "command": command.model_dump(),
    }, sort_keys=True).encode()
    return ReviewedMovement.model_validate({
        "command": command.model_dump(),
        "review": {
            "sha256": hashlib.sha256(data).hexdigest(),
            "data_b64": base64.b64encode(data).decode(),
        },
    })


def _case_history(
    store: EconomyStore, issuer: Cnpj, key: str,
) -> tuple[list[dict[str, Any]], Status | None, str | None]:
    return case_history(store, issuer, key, _ledger_reader(), max_case_events=MAX_CASE_EVENTS)


def _verified_scope(store: EconomyStore, issuer: Cnpj) -> VerifiedRecoveryScope:
    _scope(store)
    return _verify_managed_scope(
        store, issuer, max_cases=MAX_CASES, max_case_events=MAX_CASE_EVENTS,
        max_case_scan_events=MAX_CASE_SCAN_EVENTS, max_lots=MAX_LOTS,
        max_events=MAX_EVENTS, max_scan_events=MAX_SCAN_EVENTS,
    )


def _validate_current(
    store: EconomyStore, issuer: Cnpj, period: date, event: Event,
    context: IssuerContext, day: date, history: list[dict[str, Any]],
    state: State, effective: Event,
) -> None:
    if event.source_version is None or event.source_digest is None:
        raise FiscalValidationError("current recovery source required")
    initial = Command.model_validate(history[0]["content"]["reviewed"]["command"])
    bound = Command.model_validate(initial.model_dump() | {
        "recovery_version": event.source_version, "recovery_digest": event.source_digest,
    })
    source, bundle = _verified_source(store, issuer, period, bound, context, day)
    original = _historical_source(store, issuer, period, initial)
    if state.revalued:
        last = Command.model_validate(history[-1]["content"]["reviewed"]["command"])
        booked = _historical_source(store, issuer, period, last)
        matches = _same_booked_basis(booked, source)
    else:
        matches = source.amount == original.amount
    if not matches or source.fiscal_identity != original.fiscal_identity:
        raise FiscalValidationError("case source valuation or fiscal identity changed")
    _validate_amount(source.modality, source.anchor, effective.terms, day)
    _guard_existing_lots(store, issuer, period, bound, source, bundle)


def _apply(
    store: EconomyStore, issuer: Cnpj, reviewed: ReviewedEvent,
    context: IssuerContext, day: date, unit: VerifiedCreditUnit, actor_id: str,
    active_profile: dict[str, Any],
) -> dict[str, Any]:
    scope = _scope(store)
    unit.require(scope, issuer)
    reviewed.verify(scope, issuer)
    event, terms = reviewed.event, reviewed.event.terms
    period = date.fromisoformat(terms.competence)
    closed_months(period, day)
    key = case_key(issuer, terms)
    store.lock_accounting_issuance()
    with store.atomic_recovery_case():
        # Validate the full issuer scope before either an idempotent response or
        # a mutation; the same lock covers the subsequent atomic case posting.
        verified = _verified_scope(store, issuer)
        prior_case = verified.case_histories.get(key)
        # A missing scoped index entry must still be checked by exact identity;
        # a malformed row with a foreign issuer must not be treated as absent.
        rows, status, settlement = (
            prior_case if prior_case is not None else _case_history(store, issuer, key)
        )
        for row in rows:
            old = row["content"]["reviewed"]
            if old["event"]["request_id"] == event.request_id:
                if old != reviewed.model_dump() or row["content"]["actor_id"] != actor_id:
                    raise FiscalValidationError("case request identity conflict")
                return {
                    "version": row["version"], "digest": row["digest"], "replay": True,
                    "status": row["content"]["status"], "current_status": status,
                    "current_version": len(rows), "simulation_only": True,
                }
        if len(rows) != event.expected_version or len(rows) >= MAX_CASE_EVENTS:
            raise FiscalValidationError("case optimistic version conflict")
        if rows:
            initial = ReviewedEvent.model_validate(rows[0]["content"]["reviewed"]).event
            if initial.terms != terms or day < date.fromisoformat(rows[-1]["content"]["as_of"]):
                raise FiscalValidationError("case terms or temporal order changed")
        next_status, movements = plan(status, event)
        if event.due_on is not None and date.fromisoformat(event.due_on) < day:
            raise FiscalValidationError("new follow-up date is in the past")
        existing = verified.cases
        # Preserve reportability at the boundary of the append-only sandbox.
        # Check the prospective state under the same lock, before any posting.
        if not rows and len(existing) >= MAX_CASES:
            raise FiscalValidationError("recovery case count exceeds bound")
        if sum(len(other) for other, _ in existing) >= MAX_CASE_SCAN_EVENTS:
            raise FiscalValidationError("recovery case scan exceeds event bound")
        for other, other_status in existing:
            previous = ReviewedEvent.model_validate(other[0]["content"]["reviewed"]).event
            for row in other:
                old_event = row["content"]["reviewed"]["event"]
                if old_event["evidence_reference"] == event.evidence_reference:
                    raise FiscalValidationError("case provider evidence already used")
            if previous.terms.case_id != terms.case_id and event.action == "request":
                if (
                    previous.terms.target_reference == terms.target_reference
                    and other_status not in {"cancelled", "released", "invalidated"}
                ):
                    raise FiscalValidationError("case target already in use")
        lot = journal_id(issuer, terms.finding_id)
        prior_journal = verified.journals.get((lot, period.isoformat()))
        state, journal = (
            prior_journal if prior_journal is not None else _replay(store, issuer, period, lot)
        )
        if not journal:
            raise FiscalValidationError("identified T18 lot required")
        first = Command.model_validate(journal[0]["content"]["reviewed"]["command"])
        if first.tax != terms.tax:
            raise FiscalValidationError("case tax differs from journal")
        # Do not transfer pre-existing standalone T18 reservations into a T19 case.
        if event.action == "request" and (
            any(
                a.total for k, a in state.reservations.items()
                if managed_request_identity(k) is None
            )
            or any(
                not v.reversed and managed_request_identity(k) is None
                for k, v in state.compensations.items()
            )
        ):
            raise FiscalValidationError("standalone T18 encumbrance requires reconciliation")
        monetary_schema = (
            state.revalued or event.action in {"apply_revaluation", "dispose_residue"}
            or any(
                row["content"]["reviewed"]["command"]["movement"] == "selic_residue_disposed"
                for row in journal
            )
            or any(row["content"]["schema_version"] == SCHEMA_V3 for row in rows)
        )
        cursor = {"version": journal[-1]["version"], "digest": journal[-1]["digest"]}
        effective = effective_case_terms(event, journal, settlement) if monetary_schema else terms
        effective_event = event.model_copy(update={"terms": effective})
        revaluation = None
        payment_basis = None
        special_amount = None
        if event.action in {"request", "transmit", "release"}:
            _validate_current(store, issuer, period, event, context, day, journal,
                              state, effective_event)
        if event.action in {"review_revaluation", "apply_revaluation"}:
            bound = Command.model_validate(first.model_dump() | {
                "recovery_version": event.source_version,
                "recovery_digest": event.source_digest,
            })
            current, _ = _verified_source(store, issuer, period, bound, context, day)
            origin = _historical_source(store, issuer, period, first)
            if event.action == "review_revaluation":
                revaluation = revaluation_projection(origin, current, effective, day)
            else:
                last = Command.model_validate(journal[-1]["content"]["reviewed"]["command"])
                prior = _historical_source(store, issuer, period, last)
                adjustment = plan_monthly_adjustment(
                    state, date.fromisoformat(prior.anchor),
                    _valuation_basis(prior), _valuation_basis(current),
                    reopened=_restored_bases_for_store(
                        store, issuer, period, state, bound, prior,
                    ),
                )
                if adjustment.blockers or adjustment.adjustment_cents is None:
                    raise FiscalValidationError(
                        "monthly revaluation blocked: " + ", ".join(adjustment.blockers)
                    )
                special_amount = Amount(
                    principal_cents=0, selic_cents=abs(adjustment.adjustment_cents),
                )
        if event.action == "dispose_residue":
            last = Command.model_validate(journal[-1]["content"]["reviewed"]["command"])
            prior = _historical_source(store, issuer, period, last)
            special_amount = terminal_residue_amount(
                state, date.fromisoformat(prior.anchor), _valuation_basis(prior),
            )
        if event.action == "request" and terms.tax in {"pis", "cofins"}:
            # T17 still determines each requested amount. Never consume the last
            # principal while silently leaving SELIC, or invent a balancing cent.
            require_selic_reservation(state.balances["available"], terms.amount)
        if event.action == "pay":
            # A deferment is not a payment; recompute the fixed lot at simulated
            # settlement date. Changed valuation must not be silently realized.
            origin = _historical_source(store, issuer, period, first)
            current_value = _validate_payment(origin.modality, origin.anchor, effective, day)
            bound = first
            source_cursor = 0
            for row in reversed(rows):
                content = row["content"]
                prior_event = ReviewedEvent.model_validate(content["reviewed"]).event
                if prior_event.source_version is not None:
                    bound = Command.model_validate(first.model_dump() | {
                        "recovery_version": prior_event.source_version,
                        "recovery_digest": prior_event.source_digest,
                    })
                    if content["schema_version"] == SCHEMA_V3:
                        source_cursor = content["ledger_cursor"]["version"]
                        if prior_event.action == "apply_revaluation":
                            source_cursor = content["ledger_links"][-1]["version"]
                    break
            require_payment_review(journal, source_cursor)
            source = _historical_source(store, issuer, period, bound)
            payment_basis = payment_projection(
                source, effective, day, (bound.recovery_version, bound.recovery_digest),
            )
            if current_value[1] != source.rate_memory:
                raise FiscalValidationError("restitution settlement requires revaluation")
        if movements:
            # Retain the existing monetary/provenance reconciliation guard.
            _reconcile_verified(store, issuer, verified)
            _require_write_capacity(
                verified, key=journal_id(issuer, terms.finding_id), period=period,
                movements=len(movements), max_lots=MAX_LOTS, max_events=MAX_EVENTS,
                max_scan_events=MAX_SCAN_EVENTS,
            )
        # Reserve every exit path before the first monetary append. This
        # includes case-only events and obligations in other lots/competences.
        _, event_bound, scan_bound = _ledger_limits(
            max_lots=MAX_LOTS, max_events=MAX_EVENTS, max_scan_events=MAX_SCAN_EVENTS,
        )
        before_budget = _capacity_budget(verified, issuer)
        after_budget = _capacity_budget(
            verified, issuer,
            journal_change=((lot, period.isoformat()), None, len(journal) + len(movements)),
            case_change=(key, (lot, period.isoformat()), next_status, terms.kind, len(rows) + 1),
        )
        _require_unwind_capacity(
            before_budget, after_budget, event_bound=event_bound, scan_bound=scan_bound,
            case_event_bound=MAX_CASE_EVENTS, case_scan_bound=MAX_CASE_SCAN_EVENTS,
            unwind=event.action in {
                "cancel", "deny", "reverse", "release", "invalidate", "withdraw_granted",
            },
        )
        links = []
        for index, movement in enumerate(movements, 1):
            last_row = journal[-1]
            previous_command = Command.model_validate(last_row["content"]["reviewed"]["command"])
            command = _ledger_command(
                event, previous_command, last_row["version"], index, movement, settlement,
                effective=effective, special_amount=special_amount,
            )
            result = _post_movement(
                store, issuer, _reviewed(scope, issuer, command), context=context,
                as_of=day, unit=unit, managed=True,
            )
            if result["replay"]:
                raise FiscalValidationError("case posting already exists without matching event")
            links.append({"version": result["version"], "digest": result["digest"]})
            _, journal = _replay(store, issuer, period, journal_id(issuer, terms.finding_id))
        if event.action == "apply_revaluation":
            revaluation = applied_lot_projection(terms, journal[:-1], journal[-1], day)
        version = len(rows) + 1
        digest = store.append_snapshot(
            record_id=key, version=version, competence=period, issuer=issuer,
            content={
                "schema_version": SCHEMA_V3 if monetary_schema else SCHEMA_V2,
                **({"ledger_cursor": cursor} if monetary_schema else {}),
                "previous_digest": rows[-1]["digest"] if rows else None,
                "scope": list(scope), "issuer_cnpj": issuer.value, "as_of": day.isoformat(),
                "reviewed": reviewed.model_dump(), "status": next_status,
                "payment_basis": payment_basis, "revaluation": revaluation,
                "actor_id": actor_id, "actor_role": "accountant",
                "profile_context": {"historical": context.model_dump(), "active": active_profile},
                "ledger_links": links, "simulation_only": True,
                "credit_recognized": False, "realized_cents": None,
            },
        )
        _verified_scope(store, issuer)
        return {
            "version": version, "digest": digest, "replay": False,
            "status": next_status, "current_status": next_status,
            "current_version": version, "simulation_only": True,
        }


def _capacity_summary(verified: VerifiedRecoveryScope, issuer: Cnpj) -> dict[str, Any]:
    """Read-only headroom under the exact same limits as the append guards.

    A warning is not permission to post and never enlarges an immutable bound.
    The smallest remaining history is reported conservatively: some other
    lots/cases may still have room even when this one is saturated.
    """
    lots, events, scan = _ledger_limits(
        max_lots=MAX_LOTS, max_events=MAX_EVENTS, max_scan_events=MAX_SCAN_EVENTS,
    )
    journal_sizes = [len(rows) for _, rows in verified.journals.values()]
    case_sizes = [len(rows) for rows, _ in verified.cases]
    remaining = {
        "new_lots": lots - len(journal_sizes),
        "ledger_scope_events": scan - sum(journal_sizes),
        "least_lot_events": events - max(journal_sizes, default=0),
        "new_cases": MAX_CASES - len(case_sizes),
        "case_scope_events": MAX_CASE_SCAN_EVENTS - sum(case_sizes),
        "least_case_events": MAX_CASE_EVENTS - max(case_sizes, default=0),
    }
    required = {
        "new_lots": 1, "ledger_scope_events": MAX_CASE_MOVEMENTS,
        "least_lot_events": MAX_CASE_MOVEMENTS, "new_cases": 1,
        "case_scope_events": 1, "least_case_events": 1,
    }
    alerts = [
        {
            "resource": name, "remaining": value, "required_for_plan": required[name],
            "severity": "saturated" if value == 0 else "insufficient_headroom",
        }
        for name, value in remaining.items() if value < required[name]
    ]
    used, reserved = _capacity_budget(verified, issuer)
    limits = {
        "ledger": events, "ledger_scope": scan,
        "case": MAX_CASE_EVENTS, "case_scope": MAX_CASE_SCAN_EVENTS,
    }
    deficits = [
        {"resource": axis, "remaining": limits[axis] - count,
         "required_for_plan": reserved[(axis, key)], "severity": "unwind_reserve_deficit"}
        for (axis, key), count in used.items()
        if count + reserved[(axis, key)] > limits[axis]
    ]
    return {
        "remaining": remaining, "alerts": alerts + deficits,
        "reserved_for_unwind": {
            "ledger_scope_events": reserved[("ledger_scope", "")],
            "case_scope_events": reserved[("case_scope", "")],
        },
        "admission_remaining": {
            "ledger_scope_events": scan - used[("ledger_scope", "")]
            - reserved[("ledger_scope", "")],
            "case_scope_events": MAX_CASE_SCAN_EVENTS - used[("case_scope", "")]
            - reserved[("case_scope", "")],
        },
        "max_managed_postings_per_event": MAX_CASE_MOVEMENTS,
        "hard_limits_enforced": True,
        "unwind_may_be_blocked": bool(deficits),
        "simulation_only": True,
    }


def _portal_mapping(value: dict[str, Any]) -> dict[str, Any]:
    """Project an object without losing exact monetary amounts."""
    return {
        key: str(item) if key.endswith("_cents") and type(item) is int
        else _portal_amounts(item)
        for key, item in value.items()
    }


def _portal_amounts(value: Any) -> Any:
    """Exact cent strings for browser consumers; no JavaScript rounding."""
    if isinstance(value, dict):
        return _portal_mapping(value)
    if isinstance(value, list):
        return [_portal_amounts(item) for item in value]
    return value


def _portal_report(
    verified: VerifiedRecoveryScope, result: dict[str, Any], period: date,
) -> dict[str, Any]:
    competence = period.isoformat()
    lots = []
    for (_, month), (state, rows) in sorted(verified.journals.items()):
        if month != competence:
            continue
        first = Command.model_validate(rows[0]["content"]["reviewed"]["command"])
        lots.append({
            "finding_id": first.finding_id, "tax": first.tax,
            "balances": state.projection(),
            "events": [{
                "version": row["version"], "digest": row["digest"],
                "movement": row["content"]["reviewed"]["command"]["movement"],
                "amount": row["content"]["reviewed"]["command"]["amount"],
            } for row in rows],
        })
    cases = [{
        "case_id": case["terms"]["case_id"], "finding_id": case["terms"]["finding_id"],
        "kind": case["terms"]["kind"], "status": case["status"],
        "version": case["version"], "digest": case["digest"], "alert": case["alert"],
        "events": [{
            "version": row["version"], "digest": row["digest"],
            "action": row["content"]["reviewed"]["event"]["action"],
        } for row in case["events"]],
    } for case in result["cases"] if case["terms"]["competence"] == competence]
    return _portal_mapping({
        "competence": competence, "by_tax": result["ledger"]["by_competence"].get(competence, {}),
        "lots": lots, "cases": cases, "capacity": result.get("capacity"),
        "selic_reconciliation": [
            row for row in result["selic_reconciliation"] if row["competence"] == competence
        ],
        "simulation_only": True, "credit_recognized": False, "realized_cents": None,
    })


def report(
    store: EconomyStore, issuer: Cnpj, today: date, *, include_capacity: bool = False,
    portal_period: date | None = None,
) -> dict[str, Any]:
    """Case and ledger reconciliation, with explicit overdue/follow-up alerts."""
    _scope(store)
    store.lock_accounting_issuance()
    verified = _verified_scope(store, issuer)
    result = _report_verified(store, issuer, today, verified)
    if include_capacity:
        result["capacity"] = _capacity_summary(verified, issuer)
    if portal_period is not None:
        return _portal_report(verified, result, portal_period)
    return result


def _report_verified(
    store: EconomyStore, issuer: Cnpj, today: date, verified: VerifiedRecoveryScope,
) -> dict[str, Any]:
    """Project the full proof from this locked transaction, before any mutation."""
    cases = []
    for rows, status in verified.cases:
        last = ReviewedEvent.model_validate(rows[-1]["content"]["reviewed"]).event
        state, _ = verified.journals[
            journal_id(issuer, last.terms.finding_id), last.terms.competence
        ]
        effective_amount = state.reservations.get(
            f"t19-{last.terms.case_id}-1-1", Amount(principal_cents=0, selic_cents=0),
        )
        latest_settlement = next((
            item.amount for key, item in reversed(list(state.compensations.items()))
            if key.startswith(f"t19-{last.terms.case_id}-") and not item.reversed
        ), None)
        cases.append({
            "terms": last.terms.model_dump(), "status": status, "version": len(rows),
            **({
                "effective_reserved_amount": effective_amount.model_dump(),
                "effective_settled_amount": (
                    latest_settlement.model_dump() if latest_settlement is not None else None
                ),
            } if state.revalued else {}),
            "digest": rows[-1]["digest"], "alert": alert(status, last.due_on, today),
            "events": rows,
        })
    # This diagnostic is derived from the verified T18 balance and its immutable
    # original T17 valuation basis, not today's rate or a second credit ledger.
    # Include standalone federal lots too; a difference need not be rounding alone.
    residuals = []
    for (_, competence), (state, journal) in sorted(verified.journals.items()):
        first = Command.model_validate(journal[0]["content"]["reviewed"]["command"])
        if first.tax not in {"pis", "cofins"}:
            continue
        basis_command = (
            Command.model_validate(journal[-1]["content"]["reviewed"]["command"])
            if state.revalued or any(
                row["content"]["reviewed"]["command"]["movement"] == "selic_residue_disposed"
                for row in journal
            ) else first
        )
        origin = _historical_source(store, issuer, date.fromisoformat(competence), basis_command)
        if origin.modality != "federal_undue_payment":
            continue
        residuals.append({
            "finding_id": first.finding_id, "tax": first.tax, "competence": competence,
            "source_version": basis_command.recovery_version,
            "source_digest": basis_command.recovery_digest,
            "payment_date": origin.anchor, "valuation_date": origin.as_of,
            "has_managed_movements": any(
                managed_request_identity(request) is not None for request in state.seen
            ),
            **selic_reconciliation(
                state.balances["available"], origin.amount, date.fromisoformat(origin.anchor),
                date.fromisoformat(origin.as_of), origin.rate_memory,
            ),
        })
    return {
        "cases": cases, "ledger": _reconcile_verified(store, issuer, verified),
        "selic_reconciliation": residuals,
        "simulation_only": True, "credit_recognized": False, "realized_cents": None,
    }


@contextmanager
def _canonical_guard(db: PostgresFiscalDatabase, tenant_id: str) -> Iterator[None]:
    """Hold the canonical tenant barrier until the economy commit.

    ROW EXCLUSIVE is compatible with ordinary DML in other tenants, but
    prevents table/trigger DDL and truncation. All row writers, including
    insertion and deletion, are covered by the v26 ALWAYS triggers.
    Missing/disabled/drifted guards fail closed.
    """
    with db.connection() as guard:
        try:
            guard.execute(
                "LOCK TABLE fm_control_plane_units, fm_control_plane_fiscal_profiles, "
                "fm_configuration_commands IN ROW EXCLUSIVE MODE NOWAIT"
            )
            barrier = guard.execute(
                RECOVERY_AUTHORITY_CHECK_SQL,
                (list(RECOVERY_AUTHORITY_TABLES), RECOVERY_AUTHORITY_BODY),
            ).fetchone()
            if barrier != (len(RECOVERY_AUTHORITY_TABLES), 1):
                raise FiscalValidationError("canonical credit authority barrier unavailable")
            acquired = guard.execute(RECOVERY_AUTHORITY_READ_SQL, (tenant_id,)).fetchone()
            if acquired != (True,):
                raise FiscalValidationError(RECOVERY_AUTHORITY_CONFLICT)
        except LockNotAvailable as exc:
            raise FiscalValidationError(RECOVERY_AUTHORITY_CONFLICT) from exc
        yield


class RecoveryCaseService:
    """Trusted server boundary. Clients cannot supply issuer, role or profile proofs.

    Identity, step-up verifier and clock are injected by the server composition,
    not by request JSON. Tests use synthetic sessions and a deterministic clock.
    """

    def __init__(
        self, db: PostgresFiscalDatabase, identity: HumanIdentityService,
        step_up: Callable[[str, datetime], bool],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.db, self.identity, self.step_up, self.clock = db, identity, step_up, clock

    def _authority(
        self, token: str, csrf: str, unit_id: str, *, write: bool, now: datetime,
    ) -> AuthenticatedHuman:
        human = self.identity.authenticate_session(session_token=token, now=now)
        self.identity.assert_csrf(human, csrf)
        human.assert_permission(PortalPermission.AUDIT_READ, unit_id=unit_id)
        if write and (
            human.account.role is not PortalRole.ACCOUNTANT
            or human.account.unit_ids is None or unit_id not in human.account.unit_ids
            or not self.step_up(human.session_id, now)
        ):
            raise FiscalValidationError("designated accountant and recent MFA required")
        return human

    def execute(
        self, token: str, csrf: str, unit_id: str, reviewed: ReviewedEvent,
    ) -> dict[str, Any]:
        now = self.clock()
        human = self._authority(token, csrf, unit_id, write=True, now=now)
        scope = ExecutionScope(
            human.tenant_id, unit_id, FiscalEnvironment.HOMOLOGATION, "t19-case", "fm-nfcore",
        )
        period = date.fromisoformat(reviewed.event.terms.competence)
        host_namespace = scope.host_namespace
        if host_namespace is None:
            raise FiscalValidationError("canonical host namespace required")
        with _canonical_guard(self.db, scope.tenant_id):
            issuer, context = historical_issuer_context(self.db, scope, period)
            with self.db() as uow:
                unit = uow.control_plane.get_unit(scope.tenant_id, scope.unit_id)
                active = uow.control_plane.resolve_profile(
                    host_namespace=host_namespace, tenant_id=scope.tenant_id,
                    unit_id=scope.unit_id, environment=scope.environment, instant=now,
                )
            if (
                unit is None or scope.environment not in unit.enabled_environments
                or active is None or active.cnpj != issuer
                or active.scope.identity_material != scope.identity_material
            ):
                raise FiscalValidationError("active canonical credit unit required")
            proof = verify_credit_unit(self.db, scope, issuer)
            with self.db.economy(scope) as store:
                current = self._authority(token, csrf, unit_id, write=True, now=self.clock())
                if current.account != human.account or current.session_id != human.session_id:
                    raise FiscalValidationError("accounting authority changed")
                return _apply(
                    store, issuer, reviewed, context, now.astimezone(LOCAL).date(),
                    proof, human.account.account_id,
                    {"profile_id": active.profile_id, "version": active.version},
                )

    def read(
        self, token: str, csrf: str, unit_id: str, historical_period: date,
        *, include_capacity: bool = False, portal: bool = False,
    ) -> dict[str, Any]:
        now = self.clock()
        human = self._authority(token, csrf, unit_id, write=False, now=now)
        scope = ExecutionScope(
            human.tenant_id, unit_id, FiscalEnvironment.HOMOLOGATION, "t19-read", "fm-nfcore",
        )
        with _canonical_guard(self.db, scope.tenant_id):
            issuer, context = historical_issuer_context(self.db, scope, historical_period)
            with self.db() as uow:
                unit = uow.control_plane.get_unit(scope.tenant_id, scope.unit_id)
            if unit is None:
                raise FiscalValidationError("registered historical credit unit required")
            verify_credit_unit(self.db, scope, issuer)
            with self.db.economy(scope) as store:
                current = self._authority(token, csrf, unit_id, write=False, now=self.clock())
                if current.account != human.account or current.session_id != human.session_id:
                    raise FiscalValidationError("accounting authority changed")
                # Read historical evidence even if environment is disabled today;
                # the same scoped permissions and historical identity still apply.
                today = now.astimezone(LOCAL).date()
                result = report(
                    store, issuer, today, include_capacity=include_capacity,
                    portal_period=historical_period if portal else None,
                )
                if portal:
                    source = store.record(
                        TABLE, f"tax-recovery-{issuer.value}-{historical_period.isoformat()}",
                    )
                    result["findings"] = []
                    result["findings_status"] = "unavailable"
                    if source is not None:
                        # A stale current source must not invalidate verified historical
                        # balances or be interpreted as a zero-valued finding.
                        try:
                            bundle = verify_recovery_bundle(
                                store, issuer, historical_period, source["version"],
                                source["digest"], context, today,
                            )
                        except FiscalValidationError:
                            result["findings_status"] = "review_required"
                        else:
                            result["findings_status"] = "reviewed"
                            result["findings"] = _portal_amounts([
                                {key: row.get(key) for key in (
                                    "finding_id", "tax", "status", "reason", "modality",
                                    "principal_cents", "adjustment_cents", "estimated_cents",
                                )} for row in bundle.findings
                            ])
                return result
