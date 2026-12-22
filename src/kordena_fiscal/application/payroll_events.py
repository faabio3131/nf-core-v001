"""Transactional preview and issue of unsigned HR documents for the internal Portal."""

from datetime import date
from typing import Annotated, Any

from psycopg.types.json import Jsonb
from pydantic import Field

from kordena_fiscal.application.monthly_payroll import digest
from kordena_fiscal.application.payroll import Command, Conflict, Contract, Label, Ref, Worker
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.monthly_payroll import fgts_due
from kordena_fiscal.tax.payroll_events import (
    FORFEITURE_DAYS,
    ONE,
    Absence,
    AccidentAllowance,
    CessionEnd,
    CessionStart,
    Christmas,
    Convocation,
    Day,
    Event,
    IntermittentTermination,
    Leave,
    Pregnancy,
    Recess,
    Reintegration,
    Rest,
    Termination,
    Vacation,
    absence,
    accident_allowance,
    average_policy,
    benefit_months,
    cession,
    cession_periods,
    christmas,
    compact_facts,
    convocation,
    ensure,
    fund_rate,
    inss_days,
    intermittent_termination,
    leave,
    months_after,
    overlap,
    pregnancy,
    recess,
    reintegration,
    rest,
    shifted,
    termination,
    vacation,
)
from kordena_fiscal.tax.payroll_parameters import select


class Identification(ContractModel):
    employer: Label
    cnpj: Annotated[str, Field(pattern=r"^[0-9A-Z]{14}$")]
    address: Label
    employee_address: Label
    cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")]
    ctps: Label
    birth: Day
    mother: Label
    pis: Ref
    cnae: Ref
    location: Label


class Issue(ContractModel):
    key: Ref
    identity: Identification
    facts: Event


class Batch(ContractModel):
    events: list[Issue] = Field(min_length=1, max_length=100)


def interval(e: Leave | Vacation | Absence | Recess | Rest) -> date:
    return e.start + (e.days - 1) * ONE


def _parcels(old: Convocation, e: IntermittentTermination) -> int:
    policy = average_policy(e)
    assert policy is not None
    return sum(
        {
            "remuneration": old.remuneration,
            "weekly_rest": old.weekly_rest,
            "additions": old.additions,
        }[k]
        for k in policy.parcels
    )


def _reinstate(e: Reintegration, c: Contract, prior: list[dict[str, Any]]) -> dict[str, Any]:
    """R1-FOLHA-043: only right after the termination it reverts, on the same contract."""
    ensure(c.kind in (EngagementKind.CLT, EngagementKind.APPRENTICE))
    if not prior:
        raise Conflict("EVENT_ORDER")
    last = prior[-1]
    term = Event.model_validate(last["facts"]).event
    if not isinstance(term, Termination) or last["key"] != e.termination:
        raise Conflict("EVENT_ORDER")
    ensure(c.end is not None and c.end == term.start)
    ensure(term.start < e.effective <= e.start)
    return reintegration(e).finish()


def evaluate(f: Event, c: Contract, prior: list[dict[str, Any]]) -> dict[str, Any]:
    e = f.event
    ensure(
        c.kind
        in (
            EngagementKind.CLT,
            EngagementKind.APPRENTICE,
            EngagementKind.INTERMITTENT,
            EngagementKind.INTERN,
        )
        and c.worker == f.person.worker
        and f.contract == c.code
    )
    # R1-FOLHA-013/034: an intermittent contract takes convocation periods, its rest
    # and its termination by the reviewed average of Portaria MTP 671/2021 art. 37.
    ensure(
        (c.kind == EngagementKind.INTERMITTENT)
        == isinstance(e, (Convocation, Rest, IntermittentTermination))
    )
    # R1-FOLHA-018: an intern only takes the recess of Lei 11.788/2008, art. 13.
    ensure((c.kind == EngagementKind.INTERN) == isinstance(e, Recess))
    if isinstance(e, Reintegration):
        return _reinstate(e, c, prior)
    if isinstance(e, IntermittentTermination) and average_policy(e) is None:
        # R1-FOLHA-034: no reviewed art. 37 average, no rescission calculation.
        raise Conflict("INTERMITTENT_AVERAGE_POLICY")
    ensure(e.start >= c.start and (not c.end or e.start <= c.end))
    if isinstance(e, (Leave, Vacation, Absence, Recess, Rest)):
        ensure(not c.end or interval(e) <= c.end)
    if isinstance(e, Convocation):
        ensure(not c.end or e.end <= c.end)
    if isinstance(e, (Termination, IntermittentTermination)):
        ensure(not c.end or c.end == e.start)
    if isinstance(e, (CessionStart, CessionEnd)):
        # R1-FOLHA-042: S-2231 is for employees (CLT and apprentice).
        ensure(c.kind in (EngagementKind.CLT, EngagementKind.APPRENTICE))
    history = [Event.model_validate(row["facts"]).event for row in prior]
    periods = cession_periods(history)
    open_cession = periods[-1][0] if periods and periods[-1][1] is None else None
    if isinstance(e, CessionStart) and open_cession:
        raise Conflict("CESSION_OPEN")
    if isinstance(e, CessionEnd) and not open_cession:
        raise Conflict("CESSION_NOT_OPEN")
    if open_cession and (
        isinstance(e, Termination)
        or (open_cession.payer == "cessionary" and not isinstance(e, CessionEnd))
    ):
        # Fail closed: with the cessionary paying, leaves, vacation, 13º and
        # termination during the cession are not calculated by this employer;
        # a termination always waits for the end of the cession.
        raise Conflict("CESSION_OPEN")
    base = f.salary + f.variable_average
    holidays = []
    rests: list[Rest] = []
    previous = 0
    cursor = e.start
    advance = 0
    settled = None
    received: list[tuple[date, int]] = []
    reopened = None
    recess_used = 0
    reverted_bonus = 0
    # R1-FOLHA-058: INSS benefit spans, pregnancy and accident stability.
    benefit: list[tuple[date, date]] = []
    pregnant: date | None = None
    births: list[date] = []
    accident_until: date | None = None
    for row in reversed(prior):
        old = Event.model_validate(row["facts"]).event
        if isinstance(old, Reintegration):
            # R1-FOLHA-043: events after a reinstatement are valid; the reverted
            # termination below it stays in the history.
            if old.start > e.start:
                raise Conflict("EVENT_ORDER")
            reopened = reopened or old
            continue
        if isinstance(old, (Termination, IntermittentTermination)):
            if reopened is None:
                raise Conflict("EVENT_ORDER")
            if isinstance(e, (Christmas, Termination)) and old.start.year == e.start.year:
                # The reverted termination settled this year's 13º; what the
                # decision changes is reviewed, never netted automatically.
                if e.reinstatement_review is None:
                    raise Conflict("REINSTATEMENT_BONUS_REVIEW")
                # R1-FOLHA-050 (closure): with the DP review, the 13º paid by the
                # reverted termination is netted as an advance of this year's 13º
                # (MOS S-1.3, S-2298 item 4.4: the amount stays informed in S-2299).
                # Codex review of PR #731 (P1): the reverted termination already
                # deducted this year's earlier installments, which the history
                # restores as ``advance``; only what it paid beyond them is netted.
                result = row["result"]
                reverted_bonus += result["credits"].get("13º salário", 0) - result[
                    "deductions"
                ].get("Adiantamento 13º", 0)
            continue
        if old.start > e.start:
            raise Conflict("EVENT_ORDER")
        if isinstance(old, Leave):
            paid = row.get("result", {}).get("details", {}).get("Dias do empregador")
            span = inss_days(old, int(paid) if paid is not None else min(old.days, 15))
            if span:
                benefit.append(span)
                if old.kind == "accident":
                    until = months_after(span[1] + ONE, 12)
                    accident_until = max(accident_until or until, until)
        if isinstance(old, Pregnancy):
            # Codex review of PR #731 (P1): the latest confirmation is the current
            # pregnancy; an older, completed one never disables its protection.
            pregnant = max(pregnant or old.start, old.start)
        if isinstance(old, Absence) and old.kind == "maternity" and old.birth is not None:
            births.append(old.birth)
        if isinstance(old, Convocation) and isinstance(e, IntermittentTermination):
            received.append((old.start, _parcels(old, e)))
        if isinstance(old, (Vacation, Leave, Absence)) and isinstance(
            e, (Vacation, Leave, Absence, Termination, CessionStart)
        ):
            if interval(old) >= e.start:
                raise Conflict("EVENT_OVERLAP")
        if isinstance(old, Convocation) and old.end >= e.start:
            raise Conflict("EVENT_OVERLAP")
        if isinstance(old, (Recess, Rest)) and interval(old) >= e.start:
            raise Conflict("EVENT_OVERLAP")
        if isinstance(old, Recess) and isinstance(e, Recess) and old.cycle == e.cycle:
            recess_used += old.days
        if isinstance(old, Rest) and isinstance(e, Rest):
            if old.acquisition == e.acquisition:
                rests.append(old)
            else:
                ensure(shifted(old.acquisition, 12) <= e.acquisition)
        if isinstance(old, Vacation) and isinstance(e, Vacation):
            if old.acquisition == e.acquisition:
                holidays.append(old)
            elif old.acquisition < e.acquisition:
                short = old.kind == "collective" and old.start < shifted(old.acquisition, 12)
                ensure(e.acquisition >= (old.start if short else shifted(old.acquisition, 12)))
            else:
                ensure(shifted(e.acquisition, 12) <= old.acquisition)
        if isinstance(e, Leave) and isinstance(old, Leave) and old.episode == e.episode:
            ensure(e.kind == old.kind)
            if (cursor - interval(old)).days <= 60:
                previous += old.days
                cursor = old.start
        if (
            isinstance(old, Christmas)
            and isinstance(e, (Christmas, Termination))
            # R1-FOLHA-003: 13º is annual; a previous year's parcel never settles
            # or advances the current year's one.
            and old.start.year == e.start.year
        ):
            if old.kind == "second" and isinstance(e, Termination):
                settled = row["result"]["gross"]
                continue
            if old.kind == "second" or isinstance(e, Christmas) and e.kind == "first":
                raise Conflict("BONUS_ALREADY_SETTLED")
            advance = row["result"]["gross"]
    if isinstance(e, (Christmas, Termination)):
        if e.external_advance:
            ensure(not advance and bool(e.advance_evidence))
            advance = e.external_advance
        else:
            ensure(not e.advance_evidence)
        ensure(e.reinstatement_review is None or reopened is not None)
        advance += reverted_bonus
    if isinstance(e, Vacation):
        # CLT art. 133, IV: more than six months of INSS benefit in the acquisition
        # period forfeits it; §2º: a new period starts on the return to work.
        window_end = shifted(e.acquisition, 12) - ONE
        on_benefit = sum(overlap(e.acquisition, window_end, a, b) for a, b in benefit)
        if on_benefit > FORFEITURE_DAYS:
            raise Conflict("VACATION_FORFEITED_INSS")
    automatic: list[int] = []
    if isinstance(e, (Christmas, Termination)) and benefit:
        automatic = benefit_months(e.start.year, benefit)
        merged = sorted(set(e.excluded_months) | set(automatic))
        if merged != sorted(e.excluded_months):
            e = e.model_copy(update=dict(excluded_months=merged))
    if isinstance(e, Termination) and e.kind in ("dismissal", "agreement"):
        # ADCT art. 10, II, "b": from the confirmation until five months after the birth.
        if pregnant is not None and not any(b >= pregnant for b in births):
            raise Conflict("STABILITY_PREGNANCY")  # confirmed and not yet born
        # Codex review of PR #731 (P1): a recorded birth protects by itself, with or
        # without the optional confirmation event.
        if any(b <= e.start <= months_after(b, 5) for b in births):
            raise Conflict("STABILITY_PREGNANCY")
        if accident_until is not None and e.start <= accident_until:
            # Lei 8.213/1991 art. 118.
            raise Conflict("STABILITY_ACCIDENT")
    if isinstance(e, Vacation):
        s = vacation(e, base, c, f.person, holidays)
    elif isinstance(e, Leave):
        s = leave(e, base, previous, c.kind)
    elif isinstance(e, Absence):
        s = absence(e, base, c.kind)
    elif isinstance(e, Convocation):
        s = convocation(e)
    elif isinstance(e, Recess):
        s = recess(e, c, recess_used)
    elif isinstance(e, Rest):
        s = rest(e, c, rests)
    elif isinstance(e, Christmas):
        s = christmas(e, base, c, f.person, advance)
    elif isinstance(e, (CessionStart, CessionEnd)):
        s = cession(e)
    elif isinstance(e, Pregnancy):
        s = pregnancy(e)
    elif isinstance(e, AccidentAllowance):
        s = accident_allowance(e)
    elif isinstance(e, IntermittentTermination):
        s = intermittent_termination(e, received, c)
    else:
        s = termination(e, base, c, f.person, advance if settled is None else 0)
        if settled is not None:
            ensure(not e.external_advance and s.credits.get("13º salário") == settled)
            s.fund -= fgts_due(settled, fund_rate(select(e.start), c.kind))
            del s.credits["13º salário"]
            for key in ("Adiantamento 13º", "INSS 13º", "IRRF 13º"):
                del s.debits[key]
            s.info["13º anual"] = "Liquidado em evento anterior"
    if automatic:
        # R1-FOLHA-058: months whose 13º the INSS pays as abono anual (Lei 8.213 art. 40).
        s.info["Meses do 13º pagos pelo INSS"] = ",".join(str(m) for m in automatic)
    return s.finish()


def adjusted_bonus(store: Payroll, receipt: dict[str, Any]) -> dict[str, Any]:
    """Use closed complementary payments without changing the original receipt."""
    if receipt["facts"]["event"]["kind"] not in ("first", "second"):
        return receipt
    amounts = store.conn.execute(
        """SELECT item->'delta'->>'gross' FROM fm_dp_collective,
        jsonb_array_elements(payload->'events') AS item WHERE item->>'source'=%s""",
        (receipt["digest"],),
    ).fetchall()
    if not amounts:
        return receipt
    old = receipt["result"]
    return {**receipt, "result": {**old, "gross": old["gross"] + sum(int(r[0]) for r in amounts)}}


def process(
    store: Payroll, batch: Batch, *, employer: tuple[str, str, str], commit: bool
) -> list[dict[str, Any]]:
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Events not configured")
    store.lock()
    roster = store.latest()
    events = batch.events
    first = events[0].facts.event
    ensure(len({item.identity.cnpj for item in events}) == 1)
    if len(events) > 1:
        ensure(isinstance(first, Vacation) and first.kind == "collective")
        for item in events:
            v = item.facts.event
            ensure(
                isinstance(v, Vacation)
                and isinstance(first, Vacation)
                and (v.start, v.days, v.kind, v.group)
                == (first.start, first.days, first.kind, first.group)
            )
    ensure(len({x.key for x in events}) == len(events) == len({x.facts.contract for x in events}))
    result = []
    for item in events:
        f = item.facts
        if item.identity.cnpj != employer[0]:
            raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
        Cnpj(item.identity.cnpj)
        Cpf(item.identity.cpf)
        identity_digest = digest(item.identity.model_dump(mode="json"))
        facts = compact_facts(f.model_dump(mode="json"))
        old = store.conn.execute(
            "SELECT payload FROM fm_dp_events WHERE event_key=%s", (item.key,)
        ).fetchone()
        if old:
            if old[0]["facts"] != facts or old[0]["identity_digest"] != identity_digest:
                raise Conflict("EVENT_KEY_REUSED")
            result.append(old[0])
            continue
        if (item.identity.employer, item.identity.cnae) != employer[1:]:
            raise Conflict("PAYROLL_EMPLOYER_MISMATCH")
        cv, record = roster.get(("contract", f.contract), (0, None))
        wv, worker = roster.get(("worker", f.person.worker), (0, None))
        if not record or not worker or cv != f.contract_revision or wv != f.person.revision:
            raise Conflict("STALE_PAYROLL_REFERENCE")
        c = Contract.model_validate(record)
        ensure(item.identity.birth < c.start)
        name = Worker.model_validate(worker).name
        prior = [
            adjusted_bonus(store, r[0])
            for r in store.conn.execute(
                "SELECT payload FROM fm_dp_events WHERE contract=%s ORDER BY sequence_no",
                (f.contract,),
            )
        ]
        if prior and prior[-1]["person_digest"] != digest([item.identity.cnpj, item.identity.cpf]):
            raise Conflict("PERSON_CHANGED")
        if isinstance(f.event, CessionStart):
            # R1-FOLHA-042: another employer, never one of this employer's establishments.
            Cnpj(f.event.cessionary_cnpj)
            if f.event.cessionary_cnpj[:8] == item.identity.cnpj[:8]:
                raise Conflict("INVALID_CESSION")
        outcome = evaluate(f, c, prior)
        receipt = dict(
            key=item.key,
            identity_digest=identity_digest,
            person_digest=digest([item.identity.cnpj, item.identity.cpf]),
            name=name,
            admission=c.start.isoformat(),
            facts=facts,
            result=outcome,
        )
        receipt["digest"] = digest(["nfcore.dp.events/1", store.scope.identity_material, receipt])
        if commit:
            if isinstance(f.event, (Termination, IntermittentTermination)) and c.end is None:
                ended = Contract.model_validate({**c.model_dump(), "end": f.event.start})
                store.write("contract", c.code, cv, Command(record=ended, revision=cv))
            if isinstance(f.event, Reintegration):
                # R1-FOLHA-043: the same matrícula is reopened; nothing is deleted.
                back = Contract.model_validate({**c.model_dump(), "end": None})
                store.write("contract", c.code, cv, Command(record=back, revision=cv))
            store.conn.execute(
                """INSERT INTO fm_dp_events
            (host,tenant,unit,environment,event_key,contract,payload,actor,correlation)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    *store.scope.identity_material,
                    item.key,
                    c.code,
                    Jsonb(receipt),
                    store.actor,
                    store.scope.correlation_id,
                ),
            )
        result.append(receipt)
    return result
