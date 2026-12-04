"""One scoped T18/T19 integrity authority over the immutable journals and cases.

The ledger supplies its existing replay and T17 source verifier as dependencies.
This module never imports the application ledger or lifecycle service, writes data,
or recalculates a monetary balance. No verified scope survives its transaction.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol

from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.tax.credit_ledger import Amount, Command, Movement, State, add, subtract
from kordena_fiscal.tax.historical_audit import Strict, closed_months
from kordena_fiscal.tax.recovery_lifecycle import (
    MAX_CASE_EVENTS,
    MAX_CASE_SCAN_EVENTS,
    MAX_CASES,
    SCHEMA,
    SCHEMA_V2,
    SCHEMA_V3,
    Event,
    Status,
    Terms,
    managed_request_id,
    managed_request_identity,
    plan,
)
from kordena_fiscal.tax.tax_recovery import (
    federal_interest,
    federal_interest_from_memory,
    legacy_t19_v1_interest,
)
from kordena_fiscal.tax.unused_credits import Evidence, _unique_fields


class HistoricalSource(Protocol):
    @property
    def amount(self) -> Amount: ...
    @property
    def as_of(self) -> str: ...
    @property
    def modality(self) -> str: ...
    @property
    def anchor(self) -> str: ...
    @property
    def rate_memory(self) -> object: ...
    @property
    def fiscal_identity(self) -> tuple[str, str, str | None, str | None]: ...


Journal = tuple[State, list[dict[str, Any]]]


@dataclass(frozen=True)
class LedgerReader:
    replay: Callable[[EconomyStore, Cnpj, date, str], Journal]
    historical_source: Callable[[EconomyStore, Cnpj, date, Command], HistoricalSource]
    journal_id: Callable[[Cnpj, str], str]


@dataclass(frozen=True)
class VerifiedRecoveryScope:
    """Transaction-local replay results, never an independent balance authority."""

    cases: list[tuple[list[dict[str, Any]], Status]]
    journals: dict[tuple[str, str], Journal]
    case_histories: dict[str, tuple[list[dict[str, Any]], Status, str | None]] = field(
        default_factory=dict,
    )


class ReviewedEvent(Strict):
    event: Event
    evidence: Evidence

    def verify(self, scope: tuple[str, ...], issuer: Cnpj) -> None:
        raw = self.evidence.contents()
        if len(raw) > 16384:
            raise FiscalValidationError("case evidence exceeds 16 KiB")
        try:
            observed = json.loads(raw, object_pairs_hook=_unique_fields)
        except (UnicodeError, ValueError) as exc:
            raise FiscalValidationError("invalid case evidence") from exc
        expected = {
            "scope": list(scope),
            "issuer_cnpj": issuer.value,
            "simulation_only": True,
            "event": self.event.model_dump(),
        }
        if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise FiscalValidationError("case evidence differs from reviewed event")


def case_key(issuer: Cnpj, terms: Terms) -> str:
    return f"recovery-case-{issuer.value}-{terms.case_id}"


def _request(terms: Terms, version: int, index: int) -> str:
    return managed_request_id(terms.case_id, version, index)


def _scope(store: EconomyStore) -> tuple[str, ...]:
    scope = store.scope_identity
    if scope[0] != "fm-nfcore" or scope[-1] != "homologation":
        raise FiscalValidationError("recovery lifecycle requires canonical homologation")
    return scope


def _reservation_at(terms: Terms, journal: list[dict[str, Any]]) -> Amount:
    """Read an individual reservation from the independently replayed journal."""
    reservation = _request(terms, 1, 1)
    amount = Amount(principal_cents=0, selic_cents=0)
    for row in journal:
        command = Command.model_validate(row["content"]["reviewed"]["command"])
        if command.request_id == reservation:
            amount = command.amount
        elif command.reservation_id == reservation and command.movement in {
            "released", "compensated", "restituted",
        }:
            amount = subtract(amount, command.amount)
        elif command.movement in {"compensation_reversed", "restitution_reversed"}:
            if command.compensation_id is not None and (
                managed_request_identity(command.request_id) is not None
                and command.request_id.startswith(f"t19-{terms.case_id}-")
            ):
                amount = add(amount, command.amount)
        elif command.movement == "selic_revalued":
            for posting in row["content"]["postings"]:
                if posting.get("reservation_id") == reservation:
                    change = Amount(
                        principal_cents=posting["principal_cents"],
                        selic_cents=posting["selic_cents"],
                    )
                    amount = add(amount, change) if posting["side"] == "debit" else (
                        subtract(amount, change)
                    )
    return amount


def effective_case_terms(
    event: Event, journal: list[dict[str, Any]], settlement: str | None,
) -> Terms:
    """Preserve original terms; reverse the exact historical settlement."""
    terms = event.terms
    if event.action == "request":
        return terms
    if event.action == "reverse" or (event.action == "deny" and terms.kind == "compensation"):
        for row in journal:
            command = Command.model_validate(row["content"]["reviewed"]["command"])
            if command.request_id == settlement:
                return terms.model_copy(update={"amount": command.amount})
        raise FiscalValidationError("case settlement missing")
    amount = _reservation_at(terms, journal)
    if not amount.principal_cents:
        # No open reservation: terminal dispositions and nonmonetary history
        # retain the original case terms, not a fictitious new principal.
        return terms
    if amount.principal_cents != terms.amount.principal_cents:
        raise FiscalValidationError("case effective principal changed")
    return terms.model_copy(update={"amount": amount})


def _ledger_command(
    event: Event,
    previous: Command,
    version: int,
    index: int,
    movement: Movement,
    settlement: str | None,
    *, effective: Terms | None = None, special_amount: Amount | None = None,
) -> Command:
    terms = effective if effective is not None else event.terms
    source = movement in {"reserved", "compensated", "selic_revalued"}
    amount = special_amount if special_amount is not None else terms.amount
    if (special_amount is not None) != (
        movement in {"selic_revalued", "selic_residue_disposed"}
    ):
        raise FiscalValidationError("special case posting requires verified amount")
    return Command.model_validate({
        "competence": terms.competence,
        "finding_id": terms.finding_id,
        "tax": terms.tax,
        "amount": amount.model_dump(),
        "request_id": _request(terms, event.expected_version + 1, index),
        "expected_version": version,
        "review_reference": event.opinion_reference,
        "movement": movement,
        "recovery_version": event.source_version if source else previous.recovery_version,
        "recovery_digest": event.source_digest if source else previous.recovery_digest,
        "reservation_id": _request(terms, 1, 1) if movement in {
            "released", "compensated", "restituted",
        } else None,
        "compensation_id": settlement if movement in {
            "compensation_reversed", "restitution_reversed",
        } else None,
    })


def require_payment_review(journal: list[dict[str, Any]], source_cursor: int) -> None:
    """The case's reviewed source must cover the last effective lot adjustment."""
    last_adjustment = max((
        row["version"] for row in journal
        if row["content"]["reviewed"]["command"]["movement"] == "selic_revalued"
    ), default=0)
    if source_cursor < last_adjustment:
        raise FiscalValidationError("restitution settlement requires revaluation review")


def case_history(
    store: EconomyStore, issuer: Cnpj, key: str, reader: LedgerReader,
    *, max_case_events: int = MAX_CASE_EVENTS,
) -> tuple[list[dict[str, Any]], Status | None, str | None]:
    """Validate the event chain against exact, independently replayed ledger versions."""
    scope = _scope(store)
    rows = store.recovery_case_rows(key, limit=max_case_events + 1)
    if len(rows) > max_case_events:
        raise FiscalValidationError("case history exceeds supported bound")
    if not rows:
        return [], None, None
    try:
        first = ReviewedEvent.model_validate(rows[0]["content"]["reviewed"]).event
        terms = first.terms
        period = date.fromisoformat(terms.competence)
        lot = reader.journal_id(issuer, terms.finding_id)
        _, journal = reader.replay(store, issuer, period, lot)
        if not journal:
            raise FiscalValidationError("case ledger missing")
        by_version = {row["version"]: row for row in journal}
        initial = Command.model_validate(journal[0]["content"]["reviewed"]["command"])
        origin = reader.historical_source(store, issuer, period, initial)
        status: Status | None = None
        settlement: str | None = None
        previous_digest: str | None = None
        last_day: date | None = None
        seen: set[str] = set()
        seen_evidence: set[str] = set()
        linked: set[str] = set()
        last_ledger_version = 0
        latest_source = origin
        latest_binding = initial.recovery_version, initial.recovery_digest
        source_cursor = 0
        last_schema = 1
        last_cursor = 0
        for version, row in enumerate(rows, 1):
            content = row["content"]
            reviewed = ReviewedEvent.model_validate(content["reviewed"])
            reviewed.verify(scope, issuer)
            event = reviewed.event
            day = date.fromisoformat(content["as_of"])
            closed_months(period, day)
            schema = content["schema_version"]
            schemas = {SCHEMA: 1, SCHEMA_V2: 2, SCHEMA_V3: 3}
            schema_number = schemas.get(schema, 0)
            if schema_number < last_schema:
                raise FiscalValidationError("invalid recovery case schema sequence")
            last_schema = schema_number
            effective = terms
            cursor_version = 0
            if schema == SCHEMA_V3:
                cursor = content["ledger_cursor"]
                cursor_version = cursor["version"]
                if (
                    type(cursor_version) is not int
                    or cursor_version < max(1, last_cursor, last_ledger_version)
                    or cursor_version not in by_version
                    or cursor != {
                        "version": cursor_version, "digest": by_version[cursor_version]["digest"],
                    }
                    or date.fromisoformat(
                        by_version[cursor_version]["content"]["as_of"],
                    ) > day
                ):
                    raise FiscalValidationError("invalid case ledger cursor")
                effective = effective_case_terms(event, journal[:cursor_version], settlement)
                last_cursor = cursor_version
            elif (
                "ledger_cursor" in content
                or event.action in {"apply_revaluation", "dispose_residue"}
            ):
                raise FiscalValidationError("unexpected legacy case valuation evidence")
            if schema == SCHEMA:
                if (
                    event.action in {"withdraw_granted", "review_revaluation"}
                    or "payment_basis" in content or "revaluation" in content
                ):
                    raise FiscalValidationError("unexpected v1 case valuation evidence")
            else:
                if (
                    "payment_basis" not in content or "revaluation" not in content
                    or (event.action != "pay" and content["payment_basis"] is not None)
                    or (
                        event.action not in {"review_revaluation", "apply_revaluation"}
                        and content["revaluation"] is not None
                    )
                ):
                    raise FiscalValidationError("invalid v2 case valuation evidence")
            expected_status, movements = plan(status, event)
            if (
                row["record_id"] != key or case_key(issuer, terms) != key
                or row["version"] != version or event.expected_version != version - 1
                or row["issuer_cnpj"] != issuer.value or row["competence"] != terms.competence
                or event.terms != terms or event.request_id in seen
                or event.evidence_reference in seen_evidence
                or content["previous_digest"] != previous_digest
                or content["scope"] != list(scope) or content["issuer_cnpj"] != issuer.value
                or content["status"] != expected_status
                or content["simulation_only"] is not True
                or content["credit_recognized"] is not False
                or content["realized_cents"] is not None
                or content["actor_role"] != "accountant"
                or not isinstance(content["actor_id"], str) or not content["actor_id"]
                or not isinstance(content["profile_context"], dict)
                or (last_day is not None and day < last_day)
                or len(content["ledger_links"]) != len(movements)
            ):
                raise FiscalValidationError("recovery case history integrity mismatch")
            if event.source_version is not None:
                source_command = Command.model_validate(initial.model_dump() | {
                    "recovery_version": event.source_version,
                    "recovery_digest": event.source_digest,
                })
                source = reader.historical_source(store, issuer, period, source_command)
                if (
                    source.fiscal_identity != origin.fiscal_identity
                    or source.as_of != day.isoformat()
                ):
                    raise FiscalValidationError("historical case source or cutoff changed")
                if event.action == "apply_revaluation":
                    if (
                        source.modality != "federal_undue_payment"
                        or source.amount.principal_cents != origin.amount.principal_cents
                    ):
                        raise FiscalValidationError("historical revaluation source changed")
                elif event.action == "review_revaluation":
                    expected = revaluation_projection(origin, source, effective, day)
                    if json.dumps(content["revaluation"], sort_keys=True) != json.dumps(
                        expected, sort_keys=True,
                    ):
                        raise FiscalValidationError("historical revaluation evidence mismatch")
                else:
                    if schema == SCHEMA_V3:
                        booked_command = Command.model_validate(
                            by_version[cursor_version]["content"]["reviewed"]["command"],
                        )
                        booked = reader.historical_source(store, issuer, period, booked_command)
                        if (
                            source.amount != booked.amount
                            or source.rate_memory != booked.rate_memory
                            or source.as_of[:7] != booked.as_of[:7]
                        ):
                            raise FiscalValidationError("historical case booked valuation changed")
                    elif source.amount != origin.amount:
                        raise FiscalValidationError("historical case source or cutoff changed")
                    _validate_historical_amount(source, effective, day)
                latest_source = source
                latest_binding = source_command.recovery_version, source_command.recovery_digest
                if schema == SCHEMA_V3:
                    source_cursor = cursor_version
            if event.action == "pay":
                if schema == SCHEMA_V3:
                    require_payment_review(journal[:cursor_version], source_cursor)
                if schema in {SCHEMA_V2, SCHEMA_V3}:
                    basis = payment_projection(latest_source, effective, day, latest_binding)
                    if json.dumps(content["payment_basis"], sort_keys=True) != json.dumps(
                        basis, sort_keys=True,
                    ):
                        raise FiscalValidationError("historical payment basis mismatch")
                else:
                    _validate_legacy_payment(latest_source, terms, day)
            for index, (movement, link) in enumerate(
                zip(movements, content["ledger_links"], strict=True), 1
            ):
                ledger_version = link["version"]
                if type(ledger_version) is not int:
                    raise FiscalValidationError("invalid case ledger link version")
                actual = by_version.get(ledger_version)
                prior = by_version.get(ledger_version - 1)
                if actual is None or prior is None or ledger_version <= last_ledger_version:
                    raise FiscalValidationError("case ledger version missing or out of order")
                previous = Command.model_validate(prior["content"]["reviewed"]["command"])
                if schema == SCHEMA_V3 and ledger_version != cursor_version + index:
                    raise FiscalValidationError("case posting differs from ledger cursor")
                if schema != SCHEMA_V3 and any(
                    prior_row["content"]["reviewed"]["command"]["movement"] in {
                        "selic_revalued", "selic_residue_disposed",
                    }
                    for prior_row in journal[:ledger_version - 1]
                ):
                    raise FiscalValidationError("legacy case cannot post after SELIC adjustment")
                special = (
                    Command.model_validate(actual["content"]["reviewed"]["command"]).amount
                    if movement in {"selic_revalued", "selic_residue_disposed"} else None
                )
                command = _ledger_command(
                    event, previous, ledger_version - 1, index, movement, settlement,
                    effective=effective, special_amount=special,
                )
                if (
                    link != {"version": ledger_version, "digest": actual["digest"]}
                    or command.model_dump() != actual["content"]["reviewed"]["command"]
                    or actual["content"]["as_of"] != day.isoformat()
                ):
                    raise FiscalValidationError("case ledger posting mismatch")
                if movement == "selic_revalued":
                    source_cursor = ledger_version
                    expected = applied_lot_projection(terms, journal[:cursor_version], actual, day)
                    if json.dumps(content["revaluation"], sort_keys=True) != json.dumps(
                        expected, sort_keys=True,
                    ):
                        raise FiscalValidationError("historical revaluation evidence mismatch")
                linked.add(command.request_id)
                last_ledger_version = ledger_version
                if movement in {"compensated", "restituted"}:
                    settlement = command.request_id
            seen.add(event.request_id)
            seen_evidence.add(event.evidence_reference)
            status = expected_status
            previous_digest = row["digest"]
            last_day = day
        actual_ids: set[str] = set()
        for posting in journal:
            request_id = posting["content"]["reviewed"]["command"]["request_id"]
            identity = managed_request_identity(request_id)
            if identity is not None and identity[0] == terms.case_id:
                actual_ids.add(request_id)
        if actual_ids != linked:
            raise FiscalValidationError("orphan case ledger movement")
        return rows, status, settlement
    except FiscalValidationError:
        # Domain validation errors already describe the failed invariant.
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise FiscalValidationError("invalid recovery case history") from exc


def _validate_amount(modality: str, anchor: str, terms: Terms, day: date) -> None:
    if modality == "federal_undue_payment" and terms.tax in {"pis", "cofins"}:
        projected = federal_interest(terms.amount.principal_cents, date.fromisoformat(anchor), day)
        if projected is None or terms.amount.selic_cents != projected[0]:
            raise FiscalValidationError("case principal and SELIC differ from T17 valuation")
    elif not (
        modality == "icms_bookkeeping" and terms.tax == "icms"
        and terms.kind == "compensation" and terms.route == "administrative"
        and terms.amount.selic_cents == 0
    ):
        raise FiscalValidationError("unsupported recovery modality, kind or route")


def _memory_interest(source: HistoricalSource, principal: int, day: date) -> int:
    anchor = date.fromisoformat(source.anchor)
    source_day = date.fromisoformat(source.as_of)
    if source_day.replace(day=1) != day.replace(day=1):
        raise FiscalValidationError("restitution settlement requires revaluation")
    original = federal_interest_from_memory(
        source.amount.principal_cents, anchor, source_day, source.rate_memory,
    )
    result = federal_interest_from_memory(principal, anchor, day, source.rate_memory)
    if original is None or original != source.amount.selic_cents or result is None:
        raise FiscalValidationError("historical SELIC basis unavailable or inconsistent")
    return result


def _validate_historical_amount(source: HistoricalSource, terms: Terms, day: date) -> None:
    if source.modality == "federal_undue_payment" and terms.tax in {"pis", "cofins"}:
        if _memory_interest(source, terms.amount.principal_cents, day) != terms.amount.selic_cents:
            raise FiscalValidationError("case principal and SELIC differ from T17 valuation")
    else:
        _validate_amount(source.modality, source.anchor, terms, day)


def revaluation_projection(
    origin: HistoricalSource, source: HistoricalSource, terms: Terms, day: date,
) -> dict[str, Any]:
    """Authenticated monthly review, not a monetary adjustment or settlement."""
    if (
        source.fiscal_identity != origin.fiscal_identity
        or source.amount.principal_cents != origin.amount.principal_cents
        or source.as_of != day.isoformat()
        or terms.kind != "restitution" or terms.tax not in {"pis", "cofins"}
        or source.modality != "federal_undue_payment"
    ):
        raise FiscalValidationError("revaluation source identity or principal changed")
    expected = _memory_interest(source, terms.amount.principal_cents, day)
    return {
        "as_of": day.isoformat(),
        "reserved_principal_cents": terms.amount.principal_cents,
        "reserved_selic_cents": terms.amount.selic_cents,
        "reviewed_selic_cents": expected,
        "signed_difference_cents": expected - terms.amount.selic_cents,
        "settlement_blocked": expected != terms.amount.selic_cents,
        "simulation_only": True,
    }


def applied_lot_projection(
    terms: Terms, before: list[dict[str, Any]], posting: dict[str, Any], day: date,
) -> dict[str, Any]:
    """Describe only changes actually replayed, even for a terminal case.

    The case may sponsor a review of remaining available value without an
    open reservation of its own. Its historical payment must stay unchanged.
    """
    prior = before[-1]["content"]["balances"]["identified"]
    current = posting["content"]["balances"]["identified"]
    reserve_before = _reservation_at(terms, before)
    reserve_after = _reservation_at(terms, [*before, posting])
    return {
        "as_of": day.isoformat(),
        "applied": True,
        "lot_adjustment_cents": current["selic_cents"] - prior["selic_cents"],
        "reserved_principal_cents": reserve_before.principal_cents,
        "reserved_selic_cents": reserve_before.selic_cents,
        "reviewed_selic_cents": reserve_after.selic_cents,
        "effective_selic_cents": reserve_after.selic_cents,
        "signed_difference_cents": reserve_after.selic_cents - reserve_before.selic_cents,
        "settlement_blocked": False if reserve_after.principal_cents else None,
        "simulation_only": True,
    }


def _validate_payment(
    modality: str, anchor: str, terms: Terms, day: date,
) -> tuple[int, list[dict[str, Any]]]:
    """Only a supported federal undue payment can reach simulated restitution."""
    if (
        modality != "federal_undue_payment" or terms.tax not in {"pis", "cofins"}
        or terms.kind != "restitution"
    ):
        raise FiscalValidationError("restitution requires supported federal undue payment")
    valuation = federal_interest(terms.amount.principal_cents, date.fromisoformat(anchor), day)
    if valuation is None or valuation[0] != terms.amount.selic_cents:
        raise FiscalValidationError("restitution settlement requires revaluation")
    return valuation


def payment_projection(
    source: HistoricalSource, terms: Terms, day: date, binding: tuple[int, str],
) -> dict[str, Any]:
    """Bind a v2 payment to the last verified T17 memory for its month."""
    if (
        source.modality != "federal_undue_payment" or terms.tax not in {"pis", "cofins"}
        or terms.kind != "restitution"
    ):
        raise FiscalValidationError("restitution requires supported federal undue payment")
    value = _memory_interest(source, terms.amount.principal_cents, day)
    if value != terms.amount.selic_cents:
        raise FiscalValidationError("restitution settlement requires revaluation")
    return {
        "source_version": binding[0], "source_digest": binding[1],
        "payment_date": day.isoformat(), "anchor": source.anchor,
        "principal_cents": terms.amount.principal_cents,
        "selic_cents": value, "rate_memory": source.rate_memory,
    }


def _validate_legacy_payment(source: HistoricalSource, terms: Terms, day: date) -> None:
    if (
        source.modality != "federal_undue_payment" or terms.tax not in {"pis", "cofins"}
        or terms.kind != "restitution"
    ):
        raise FiscalValidationError("restitution requires supported federal undue payment")
    source_day = date.fromisoformat(source.as_of)
    anchor = date.fromisoformat(source.anchor)
    if source_day.replace(day=1) == day.replace(day=1):
        value = _memory_interest(source, terms.amount.principal_cents, day)
    else:
        # v1 did not persist payment memory. Only the published v1 basis
        # is eligible; its prior T17 memory and amount must match exactly.
        prior = legacy_t19_v1_interest(source.amount.principal_cents, anchor, source_day)
        if prior is None or prior != (source.amount.selic_cents, source.rate_memory):
            raise FiscalValidationError("legacy historical payment basis unavailable")
        projected = legacy_t19_v1_interest(terms.amount.principal_cents, anchor, day)
        if projected is None:
            raise FiscalValidationError("legacy historical payment basis unavailable")
        value = projected[0]
    if value != terms.amount.selic_cents:
        raise FiscalValidationError("historical restitution settlement differs from basis")


def verify_scope(
    store: EconomyStore, issuer: Cnpj, reader: LedgerReader, *,
    max_lots: int, max_events: int, max_scan_events: int,
    max_cases: int = MAX_CASES, max_case_events: int = MAX_CASE_EVENTS,
    max_case_scan_events: int = MAX_CASE_SCAN_EVENTS,
) -> VerifiedRecoveryScope:
    """Verify the exact bijection over all competences in the locked issuer scope.

    The caller holds the existing accounting issuance lock. A local replay map
    avoids re-reading the same journal for every case. A missing case, link, lot,
    version or digest, including a valid-hash orphan, aborts the whole operation.
    Never call this between a managed posting and its case event publication.
    """
    ids = store.credit_journal_ids(issuer, None, limit=max_lots + 1)
    if len(ids) > max_lots:
        raise FiscalValidationError("case reconciliation lot bound exceeded")
    journals: dict[tuple[str, str], Journal] = {}
    actual: dict[str, tuple[str, str, int, str]] = {}
    scanned = 0
    for key, period in ids:
        state, rows = reader.replay(store, issuer, date.fromisoformat(period), key)
        if not rows:
            raise FiscalValidationError("ledger lot missing")
        scanned += len(rows)
        if scanned > max_scan_events or len(rows) > max_events:
            raise FiscalValidationError("case reconciliation event bound exceeded")
        journals[key, period] = state, rows
        for row in rows:
            request = row["content"]["reviewed"]["command"]["request_id"]
            if managed_request_identity(request) is not None:
                if request in actual:
                    raise FiscalValidationError("orphan recovery case ledger: duplicate movement")
                actual[request] = (key, period, row["version"], row["digest"])

    def replay_verified(
        source_store: EconomyStore, source_issuer: Cnpj, period: date, key: str,
    ) -> Journal:
        if source_store is not store or source_issuer != issuer:
            raise FiscalValidationError("case ledger scope mismatch")
        journal = journals.get((key, period.isoformat()))
        if journal is None:
            raise FiscalValidationError("case ledger missing")
        return journal

    verified_reader = LedgerReader(replay_verified, reader.historical_source, reader.journal_id)
    cases: list[tuple[list[dict[str, Any]], Status]] = []
    case_histories: dict[str, tuple[list[dict[str, Any]], Status, str | None]] = {}
    expected: dict[str, tuple[str, str, int, str]] = {}
    case_ids = store.recovery_case_ids(issuer, limit=max_cases + 1)
    if len(case_ids) > max_cases:
        raise FiscalValidationError("recovery case count exceeds bound")
    events = 0
    for key, period in case_ids:
        rows, status, settlement = case_history(
            store, issuer, key, verified_reader, max_case_events=max_case_events,
        )
        if not rows or status is None:
            raise FiscalValidationError("case history missing")
        if key in case_histories or rows[0]["competence"] != period:
            raise FiscalValidationError("case history identity mismatch")
        case_histories[key] = (rows, status, settlement)
        events += len(rows)
        if events > max_case_scan_events:
            raise FiscalValidationError("recovery case scan exceeds event bound")
        last = ReviewedEvent.model_validate(rows[-1]["content"]["reviewed"]).event
        lot = reader.journal_id(issuer, last.terms.finding_id)
        for row in rows:
            for index, link in enumerate(row["content"]["ledger_links"], 1):
                request = managed_request_id(last.terms.case_id, row["version"], index)
                if request in expected:
                    raise FiscalValidationError("duplicate recovery case ledger link")
                expected[request] = (lot, period, link["version"], link["digest"])
        cases.append((rows, status))
    if any(expected.get(request) != binding for request, binding in actual.items()):
        raise FiscalValidationError("orphan recovery case ledger")
    if expected.keys() != actual.keys():
        raise FiscalValidationError("missing recovery case ledger link")
    return VerifiedRecoveryScope(cases, journals, case_histories)
