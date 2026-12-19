"""T26. Complementary statements from immutable T23/T24/T25 sources."""

from typing import Annotated, Any, Literal

from psycopg.types.json import Jsonb
from pydantic import Field

from kordena_fiscal.application.monthly_payroll import (
    Close,
    Month,
    digest,
    history,
    month_index,
    month_of,
    parameters,
)
from kordena_fiscal.application.payroll import Conflict, Contract, Ref
from kordena_fiscal.application.payroll_events import adjusted_bonus, evaluate
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.monthly_payroll import Pay, Terms, calculate
from kordena_fiscal.tax.payroll_events import Christmas, Event, Termination, Vacation, ensure, ratio
from kordena_fiscal.tax.quarterly_simulation import percentage

Row = dict[str, Any]


class Agreement(ContractModel):
    instrument: Ref
    kind: Literal["cct", "dissidio"]
    category: Ref
    union: Ref
    review: Ref
    document_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    start: Month
    end: Month
    settlement: Month
    increase_bps: Annotated[int, Field(gt=0, le=10000)]
    event_basis: Literal["salary", "variable_average", "both"]
    contracts: list[Ref] = Field(min_length=1, max_length=2000)
    components: list[Literal["fixed", "hourly_rate", "risk_base", "additional", "commission"]] = (
        Field(min_length=1, max_length=5)
    )


class Submission(ContractModel):
    agreement: Agreement
    preview_digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None


def differences(before: Row, after: Row) -> Row:
    return {k: v - before[k] for k, v in after.items() if type(v) is int}


def revise(p: Pay, a: Agreement) -> Pay:
    fields = p.model_dump()
    for name in a.components:
        fields[name] += percentage(fields[name], a.increase_bps)
    return Pay.model_validate(fields)


def historical(store: Payroll, code: str, revision: int) -> Contract:
    row = store.conn.execute(
        """SELECT payload FROM fm_dp_history
        WHERE category='contract' AND code=%s AND revision=%s""",
        (code, revision),
    ).fetchone()
    if not row or not row[0]:
        raise Conflict("STALE_CONTRACT")
    return Contract.model_validate(row[0])


def event_delta(old: Row, new: Row, terms: Terms) -> Row:
    def charges(s: Row) -> Row:
        credits = s["credits"]
        base = sum(
            credits.get(k, 0)
            for k in ("Férias", "Terço de férias", "Licença remunerada", "13º salário")
        )
        return dict(
            cpp=percentage(base, terms.cpp_bps),
            rat=ratio(base, terms.rat_bps * terms.fap_10000, 10**8),
            third_party=percentage(base, terms.third_party_bps),
        )

    return {
        **differences(old, new),
        **differences(charges(old), charges(new)),
        "credits": differences(old["credits"], new["credits"]),
        "deductions": differences(old["deductions"], new["deductions"]),
    }


def reflections(store: Payroll, a: Agreement, terms: dict[str, Terms]) -> list[Row]:
    prior: dict[str, list[Row]] = {}
    result = []
    for (receipt,) in store.conn.execute(
        """SELECT payload FROM fm_dp_events
            WHERE contract=ANY(%s) ORDER BY sequence_no""",
        (a.contracts,),
    ):
        receipt = adjusted_bonus(store, receipt)
        facts = Event.model_validate(receipt["facts"])
        event = facts.event
        chain = prior.setdefault(facts.contract, [])
        month = event.start.replace(day=1).isoformat()
        if isinstance(event, Termination) and month >= a.start:
            raise Conflict("CCT_TERMINATION_REVIEW")
        if isinstance(event, (Vacation, Christmas)) and a.start <= month <= a.end:
            c = historical(store, facts.contract, facts.contract_revision)
            updated = Event.model_validate(
                {
                    **receipt["facts"],
                    **{
                        field: receipt["facts"][field]
                        + percentage(receipt["facts"][field], a.increase_bps)
                        for field in ("salary", "variable_average")
                        if a.event_basis in ("both", field)
                    },
                }
            )
            after = evaluate(updated, c, chain)
            result.append(
                dict(
                    source=receipt["digest"],
                    key=receipt["key"],
                    contract=facts.contract,
                    competence=month,
                    kind=event.kind,
                    delta=event_delta(receipt["result"], after, terms[month]),
                )
            )
            receipt = {**receipt, "result": after}
        elif (
            isinstance(event, Christmas)
            and event.kind == "second"
            and any(r["contract"] == facts.contract and r["kind"] == "first" for r in result)
        ):
            raise Conflict("CCT_BONUS_REVIEW")
        chain.append(receipt)
    return result


def simulate(store: Payroll, a: Agreement) -> Row:
    selected = set(a.contracts)
    ensure(
        a.start <= a.end <= a.settlement
        and len(selected) == len(a.contracts)
        and len(set(a.components)) == len(a.components)
    )
    rows = history(store)
    terms: dict[str, Terms] = {}
    months = []
    covered = set()
    workers = set()
    # R1-FOLHA-004: an agreement may span exercises (e.g. data-base in November with
    # differences through February); each month is recalculated with its own
    # parameter version.
    for index in range(month_index(a.start), month_index(a.end) + 1):
        month = month_of(index)
        params = parameters(month)
        if month not in rows:
            raise Conflict("CCT_MISSING_MONTH")
        source = rows[month]
        request = Close.model_validate(source["request"])
        terms[month] = request.terms
        contracts = {p.contract: historical(store, p.contract, p.revision) for p in request.pay}
        changed = selected.intersection(contracts)
        for code in changed:
            c = contracts[code]
            ensure(c.kind in (EngagementKind.CLT, EngagementKind.APPRENTICE))
            workers.add(c.worker)
        covered.update(changed)
        pay = [revise(p, a) if p.contract in changed else p for p in request.pay]
        after: Row = calculate(
            request.terms,
            pay,
            request.people,
            contracts,
            openings={
                k: line.get("bank_opening", 0) for k, line in source["result"]["lines"].items()
            },
            params=params,
        )
        before = source["result"]
        entry: Row = dict(
                competence=month,
                revision=source["revision"],
                source=source["digest"],
                totals=differences(before["totals"], after["totals"]),
                lines={
                    k: differences(before["lines"][k], after["lines"][k]) for k in sorted(changed)
                },
                workers={
                    k: differences(before["workers"][k], after["workers"][k])
                    for k in sorted({contracts[x].worker for x in changed})
                },
            )
        if params.engine_label != "2026.1":
            entry["parameters"] = params.version
        months.append(entry)
    ensure(covered == selected)
    events = reflections(store, a, terms)
    totals = {
        k: sum(m["totals"][k] for m in months)
        for k in ("gross", "net", "inss", "irrf", "fgts", "cpp", "rat", "third_party")
    }
    for ref in events:
        d = ref["delta"]
        for k in ("gross", "net", "fgts", "cpp", "rat", "third_party"):
            totals[k] += d[k]
        for key, value in d["deductions"].items():
            if key.startswith("INSS"):
                totals["inss"] += value
            elif key.startswith("IRRF"):
                totals["irrf"] += value
            elif key == "Adiantamento 13º":
                totals["gross"] -= value
    ensure(
        totals["gross"] > 0 and totals["net"] == totals["gross"] - totals["inss"] - totals["irrf"]
    )
    totals["expense"] = sum(totals[k] for k in ("gross", "fgts", "cpp", "rat", "third_party"))
    out = dict(
        version="nfcore.cct/2026.1",
        agreement=a.model_dump(mode="json"),
        workers=sorted(workers),
        months=months,
        events=events,
        totals=totals,
        payment_authorized=False,
        transmitted=False,
    )
    return {**out, "digest": digest([store.scope.identity_material, out])}


def process(store: Payroll, request: Submission, *, commit: bool) -> Row:
    store.ensure_monthly()
    for table in ("fm_dp_events", "fm_dp_collective"):
        if not store.conn.execute(
            "SELECT 1 WHERE row_security_active(%s::regclass)", (table,)
        ).fetchone():
            raise RuntimeError("Missing payroll partition")
    store.lock()
    a = request.agreement
    ensure(commit == bool(request.preview_digest))
    existing = store.conn.execute(
        "SELECT payload FROM fm_dp_collective WHERE instrument=%s", (a.instrument,)
    ).fetchone()
    if existing:
        saved: Row = existing[0]
        if saved["agreement"] != a.model_dump(mode="json") or (
            commit and saved["digest"] != request.preview_digest
        ):
            raise Conflict("CCT_CONFLICT")
        return saved
    out = simulate(store, a)
    for (old,) in store.conn.execute("SELECT payload FROM fm_dp_collective"):
        other = old["agreement"]
        if (
            other["start"] <= a.end
            and other["end"] >= a.start
            and (
                set(old["workers"]).intersection(out["workers"])
                or set(other["contracts"]).intersection(a.contracts)
            )
        ):
            raise Conflict("CCT_CONFLICT")
    out["closed"] = commit
    if commit:
        if request.preview_digest != out["digest"]:
            raise Conflict("STALE_REVISION")
        store.conn.execute(
            """INSERT INTO fm_dp_collective
          (host,tenant,unit,environment,instrument,payload,actor,correlation)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                *store.scope.identity_material,
                a.instrument,
                Jsonb(out),
                store.actor,
                store.scope.correlation_id,
            ),
        )
    return out
