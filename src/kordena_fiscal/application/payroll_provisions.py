"""T27 scoped expense ledger, revision chain and reconciliation into T24/T11."""

from datetime import date
from typing import Annotated, Literal

from psycopg.types.json import Jsonb
from pydantic import Field

from kordena_fiscal.application.collective_payroll import historical
from kordena_fiscal.application.monthly_payroll import (
    Close,
    Month,
    digest,
    history,
    month_index,
    month_of,
)
from kordena_fiscal.application.payroll import Conflict, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.payroll_events import ensure
from kordena_fiscal.tax.payroll_provisions import (
    CATEGORIES,
    Assignment,
    Opening,
    Row,
    accrue,
    allocate,
    movement,
    settlement,
)
from kordena_fiscal.tax.payroll_regimes import christmas_terms


class Statement(ContractModel):
    competence: Month
    revision: Annotated[int, Field(ge=0, le=2147483646)]
    review: Ref
    basis: Literal["payroll_excludes_events_and_supplements"]
    assignments: list[Assignment] = Field(max_length=2000)
    opening: list[Opening] = Field(default_factory=list, max_length=10000)
    preview_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None


def ledger(store: Payroll) -> Row:
    for table in ("fm_dp_provisions", "fm_dp_events", "fm_dp_collective", "fm_dp_monthly"):
        if not store.conn.execute(
            "SELECT 1 WHERE row_security_active(%s::regclass)", (table,)
        ).fetchone():
            raise RuntimeError("Missing payroll partition")
    return {
        month: data
        for month, data in store.conn.execute(
            """SELECT DISTINCT ON(competence) competence,payload FROM fm_dp_provisions
            ORDER BY competence,revision DESC"""
        )
    }


def sources(store: Payroll, rows: Row) -> Row:
    result: Row = {
        m: dict(
            monthly=r["digest"], events=[], agreements=[], extra={}, supplements={}, leave_delta={}
        )
        for m, r in rows.items()
    }
    for (event,) in store.conn.execute("SELECT payload FROM fm_dp_events ORDER BY sequence_no"):
        month = event["facts"]["event"]["start"][:7] + "-01"
        if month in result:
            result[month]["events"].append(event)
    for (item,) in store.conn.execute("SELECT payload FROM fm_dp_collective ORDER BY instrument"):
        paid = item["agreement"]["settlement"]
        by_contract: dict[str, int] = {}
        for part in item["months"]:
            m = part["competence"]
            if m not in rows or rows[m]["digest"] != part["source"]:
                raise Conflict("PROVISION_CCT_STALE")
            result[m]["agreements"].append(item["digest"])
            for code, line in part["lines"].items():
                result[m]["extra"][code] = line["gross"]
                by_contract[code] = by_contract.get(code, 0) + sum(
                    line[k] for k in ("gross", "fgts", "cpp", "rat", "third_party")
                )
        for ref in item["events"]:
            code = ref["contract"]
            delta = ref["delta"]
            if ref["kind"] in ("individual", "collective"):
                leave = result[ref["competence"]]["leave_delta"]
                credits = delta["credits"]
                leave[code] = leave.get(code, 0) + credits["Férias"] + credits["Abono pecuniário"]
            by_contract[code] += sum(
                delta[k] for k in ("gross", "fgts", "cpp", "rat", "third_party")
            ) - delta["deductions"].get("Adiantamento 13º", 0)
        ensure(sum(by_contract.values()) == item["totals"]["expense"])
        # A standalone first instalment is an advance. T25 recognises the entire
        # benefit and FGTS at settlement. Paired deltas already net the advance.
        settled = {ref["contract"] for ref in item["events"] if ref["kind"] == "second"}
        for ref in item["events"]:
            code = ref["contract"]
            if ref["kind"] == "first" and code not in settled:
                by_contract[code] -= ref["delta"]["gross"] + ref["delta"]["fgts"]
        if paid in result:
            result[paid]["agreements"].append(item["digest"])
            extra = result[paid]["supplements"]
            for code, n in by_contract.items():
                extra[code] = extra.get(code, 0) + n
    return result


def prior(book: Row, inputs: Row, month: str) -> Row:
    """Walk the provision chain from its first January up to ``month`` (exclusive).

    R1-FOLHA-005: the chain is continuous across exercises (vacation balances
    carry over from December to January); it always starts in a January, as the
    certified 2026 ledger did.
    """
    previous: Row = {}
    first = min(book, default=month)
    start = month_index(first[:4] + "-01-01")
    for i in range(start, month_index(month)):
        m = month_of(i)
        old = book.get(m)
        if (
            not old
            or old["previous"] != previous.get("digest")
            or old["source"] != digest(inputs.get(m))
        ):
            raise Conflict("PROVISION_RECONCILE")
        previous = old
    return previous


def initial(req: Statement, previous: Row) -> Row:
    if previous:
        ensure(not req.opening)
        return dict(previous["balances"])
    balances: Row = {}
    for o in req.opening:
        ensure(o.kind == "vacation" and o.principal > 0)
        entries = balances.setdefault(o.contract, {}).setdefault(o.kind, {})
        ensure(o.center not in entries)
        entries[o.center] = o.model_dump(exclude={"kind", "contract", "center"})
    return balances


def statement(store: Payroll, req: Statement, monthly: Row, source: Row, previous: Row) -> Row:
    opening = initial(req, previous)
    close = Close.model_validate(monthly["request"])
    lines = monthly["result"]["lines"]
    mapping = {a.contract: a for a in req.assignments}
    ensure(
        len(mapping) == len(req.assignments)
        and set(mapping) == set(lines) | set(source["supplements"])
    )
    ensure(set(opening) <= set(lines))
    events: Row = {}
    for event in source["events"]:
        key = event["facts"]["contract"]
        ensure(key in lines)
        events.setdefault(key, []).append(event)
    entries: Row = {}
    balances: Row = {}
    dre: Row = {}
    contracts = {p.contract: historical(store, p.contract, p.revision) for p in close.pay}
    bonus_terms = christmas_terms(close.terms, close.christmas_cpp_exempt())
    for code, a in mapping.items():
        ensure(sum(a.centers.values()) == 10000)
        line = lines.get(code, {})
        wages = sum(line.get(k, 0) for k in ("gross", "fgts", "cpp", "rat", "third_party"))
        held = contracts.get(code)
        apprentice = held is not None and held.kind == EngagementKind.APPRENTICE
        actual = settlement(
            events.get(code, []), close.terms, 200 if apprentice else 800, bonus_terms
        )
        actual["vacation"] += source["leave_delta"].get(code, 0)
        posted = allocate(
            dict(
                payroll=wages,
                events=actual["expense"],
                supplements=source["supplements"].get(code, 0),
            ),
            a.centers,
        )
        changes: Row = {}
        if code in contracts:
            contract = contracts[code]
            base = line["gross"] + source["extra"].get(code, 0)
            additions = accrue(
                date.fromisoformat(req.competence), contract, a, base, close.terms, bonus_terms
            )
            for kind in CATEGORIES:
                added = allocate(additions[kind], a.centers)
                clear = actual["termination"] or (kind == "bonus" and actual["paid"])
                change = movement(opening.get(code, {}).get(kind, {}), added, actual[kind], clear)
                changes[kind] = change
                for center, amounts in change["closing"].items():
                    if any(amounts.values()):
                        balances.setdefault(code, {}).setdefault(kind, {})[center] = amounts
                    costs = posted.setdefault(center, {})
                    costs[kind] = sum(added.get(center, {}).values()) - sum(
                        change["reversal"][center].values()
                    )
        entries[code] = dict(movements=changes, allocation=posted)
        for center, values in posted.items():
            dest = dre.setdefault(center, {})
            for k, n in values.items():
                dest[k] = dest.get(k, 0) + n
    for dest in dre.values():
        dest["expense"] = sum(dest.values())
    expense = sum(d["expense"] for d in dre.values())
    payroll = monthly["result"]["totals"]["expense"]
    ensure(sum(d.get("payroll", 0) for d in dre.values()) == payroll)
    facts = req.model_dump(mode="json", exclude={"preview_digest"})
    out = dict(
        version="nfcore.provisions/2026.1",
        revision=req.revision + 1,
        request=facts,
        source=digest(source),
        previous=previous.get("digest"),
        entries=entries,
        balances=balances,
        dre=dre,
        expense=expense,
        adjustment=expense - payroll,
    )
    return {**out, "digest": digest([store.scope.identity_material, out])}


def process(store: Payroll, req: Statement, *, commit: bool) -> Row:
    ensure(commit == bool(req.preview_digest))
    store.lock()
    book = ledger(store)
    m = req.competence
    old = book.get(m, {})
    if (
        commit
        and old.get("digest") == req.preview_digest
        and old["request"] == req.model_dump(mode="json", exclude={"preview_digest"})
    ):
        return {**old, "closed": True}
    if req.revision != old.get("revision", 0):
        raise Conflict("STALE_REVISION")
    rows = history(store)
    if m not in rows:
        raise Conflict("PAYROLL_MONTH_MISSING")
    inputs = sources(store, rows)
    out = statement(store, req, rows[m], inputs[m], prior(book, inputs, m))
    if commit:
        if req.preview_digest != out["digest"]:
            raise Conflict("STALE_REVISION")
        store.conn.execute(
            """INSERT INTO fm_dp_provisions
        (host,tenant,unit,environment,competence,revision,payload,actor,correlation)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                *store.scope.identity_material,
                m,
                out["revision"],
                Jsonb(out),
                store.actor,
                store.scope.correlation_id,
            ),
        )
    return {**out, "closed": commit}


def integrate(store: Payroll, rows: Row, period: str) -> Row:
    book = ledger(store)
    if not book:
        return rows
    end = int(period[5:7]) + 2
    ensure(end in (3, 6, 9, 12))
    inputs = sources(store, rows)
    prior(book, inputs, month_of(month_index(period) + 3))
    return {m: {**r, "provisions": book.get(m)} for m, r in rows.items()}


def report(store: Payroll) -> Row:
    store.lock()
    book = ledger(store)
    if not book:
        return {}
    try:
        inputs = sources(store, history(store))
    except Conflict as exc:
        return {m: {**v, "status": str(exc)} for m, v in book.items()}
    result: Row = {}
    for m, v in book.items():
        try:
            prior(book, inputs, month_of(month_index(m) + 1))
            status = "current"
        except Conflict:
            status = "reconcile"
        result[m] = {**v, "status": status}
    return result
