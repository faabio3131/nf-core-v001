"""Scoped T24 monthly closes and projections into the canonical T04/T11/T12 models."""

import json
from calendar import monthrange
from datetime import date, timedelta
from fractions import Fraction
from hashlib import sha256
from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Conflict, Contract, Ref, Rubric
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.annual_regime_comparison import HistoryMonth
from kordena_fiscal.tax.monthly_payroll import EMPLOYEE, Amount, Pay, Person, Terms, calculate
from kordena_fiscal.tax.payroll_events import (
    PAID_BY_SOCIAL_SECURITY,
    Absence,
    Event,
    cession_periods,
    paternity_days,
)
from kordena_fiscal.tax.payroll_parameters import ParametersUnavailable, PayrollParameters, select
from kordena_fiscal.tax.payroll_regimes import RegimeProfile, RegimeUnavailable, resolve
from kordena_fiscal.tax.quarterly_simulation import Quarter, simulate
from kordena_fiscal.tax.simples_nacional import (
    Activity,
    MonthFacts,
    SimplesFacts,
    calculate_simples,
    next_factor_r,
)
from kordena_fiscal.tax.worker_deductions import Obligations

# R1-FOLHA-001: competence is no longer locked to 2026. Any month is accepted by the
# contract and the engine fails closed (PAYROLL_PARAMETERS_UNAVAILABLE) when no
# official parameter version covers it.
Month = Annotated[str, Field(pattern=r"^20[2-9][0-9]-(0[1-9]|1[012])-01$")]


class Paid(ContractModel):
    month: Annotated[str, Field(pattern=r"^20[2-9][0-9]-(0[1-9]|1[012])-01$")]
    evidence: Ref


class Close(ContractModel):
    competence: Month
    revision: Annotated[int, Field(ge=0, le=2147483646)]
    terms: Terms
    pay: list[Pay] = Field(max_length=2000)
    people: list[Person] = Field(max_length=2000)
    no_activity_review: Ref | None = None
    wages_paid: Paid | None = None
    fgts_paid: Paid | None = None
    cpp_paid: Paid | None = None
    # R1-FOLHA-014/015/016/017: pensão, consignado, salário-família, assistencial.
    obligations: list[Obligations] = Field(default_factory=list, max_length=2000)
    # R1-FOLHA-054: employer profile; when present, ``terms`` are resolved from it
    # (or must equal the resolution), never typed by hand against the regime.
    regime: RegimeProfile | None = None

    @model_validator(mode="before")
    @classmethod
    def _resolve_terms(cls, data: Any) -> Any:
        if not isinstance(data, dict) or data.get("regime") is None:
            return data
        regime = data["regime"]
        if not isinstance(regime, RegimeProfile):
            # Strict models: a raw mapping (request JSON) goes through the JSON path.
            regime = RegimeProfile.model_validate_json(json.dumps(regime))
        data = {**data, "regime": regime}
        try:
            resolved = resolve(regime, date.fromisoformat(str(data["competence"]))).terms
        except RegimeUnavailable as error:
            raise ValueError(error.code) from error
        if data.get("terms") is None:
            return {**data, "terms": resolved}
        given = data["terms"]
        if not isinstance(given, Terms):
            given = Terms.model_validate_json(json.dumps(given))
        if given != resolved:
            raise ValueError("TERMS_DIVERGE_FROM_REGIME")
        return data

    def christmas_cpp_exempt(self) -> bool:
        """Lei 12.546 art. 9º-A §1º: no CPP on the 13º of a CPRB company (2025-2027)."""
        if self.regime is None:
            return False
        return resolve(self.regime, date.fromisoformat(self.competence)).christmas_cpp_exempt

    @model_validator(mode="after")
    def _covered(self) -> "Close":
        if len({o.worker for o in self.obligations}) != len(self.obligations) or not {
            o.worker for o in self.obligations
        } <= {w.worker for w in self.people}:
            raise ValueError("obligations must name distinct workers of the close")
        # Fail closed at the contract boundary (422) when no official version covers
        # the competence: never calculate with an assumed or future table.
        select(date.fromisoformat(self.competence))
        return self


class Prior(ContractModel):
    competence: Annotated[str, Field(pattern=r"^20[2-9][0-9]-(0[1-9]|1[012])-01$")]
    revenue: Amount
    payroll: Amount
    evidence: Ref


class Revenue(ContractModel):
    competence: Month
    trade: Amount
    services: Amount
    evidence: Ref


class Factor(ContractModel):
    scope: Literal["reviewed_single_establishment"]
    review: Ref
    opened_month: str
    uf: str
    prior: list[Prior] = Field(max_length=12)
    months: list[Revenue] = Field(min_length=1, max_length=12)


class Real(ContractModel):
    scope: Literal["reviewed_single_establishment_before_payroll"]
    quarter: Quarter


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _facts(request: Close) -> dict[str, Any]:
    # Preserve exact pre-T30 request digests, including legacy nullable payment fields.
    facts = request.model_dump(mode="json")
    if not facts["obligations"]:
        del facts["obligations"]
    if facts["regime"] is None:
        del facts["regime"]
    if facts["terms"]["individual_cpp_bps"] is None:
        del facts["terms"]["individual_cpp_bps"]
    for line in facts["pay"]:
        for key in ("attendance", "benefits"):
            if line[key] is None:
                del line[key]
    return facts


def month_index(competence: str) -> int:
    return int(competence[:4]) * 12 + int(competence[5:7])


def month_of(index: int) -> str:
    year, month = divmod(index - 1, 12)
    return f"{year:04d}-{month + 1:02d}-01"


def parameters(competence: str) -> PayrollParameters:
    try:
        return select(date.fromisoformat(competence))
    except ParametersUnavailable as error:
        raise Conflict("PAYROLL_PARAMETERS_UNAVAILABLE") from error


def _bank(row: dict[str, Any], key: str) -> dict[str, int]:
    return {code: line[key] for code, line in row["result"]["lines"].items() if line.get(key)}


def _openings(rows: dict[str, Any], request: Close) -> dict[str, int]:
    previous = max((m for m in rows if m < request.competence), default=None)
    if not previous:
        return {}
    opening = _bank(rows[previous], "bank_balance")
    if not opening:
        return {}
    if month_index(previous) + 1 != month_index(request.competence):
        raise Conflict("BANK_MONTH_GAP")
    revisions = {line["contract"]: line["revision"] for line in rows[previous]["request"]["pay"]}
    tracked = {p.contract: p.revision for p in request.pay if p.attendance}
    if any(tracked.get(code) != revisions[code] for code in opening):
        raise Conflict("BANK_CONTRACT_REVIEW")
    return opening


def snapshot(store: Payroll, request: Close) -> dict[str, Any]:
    for proof in (request.cpp_paid, request.fgts_paid, request.wages_paid):
        if proof and proof.month < request.competence:
            raise Conflict("INVALID_SETTLEMENT_PERIOD")
    params = parameters(request.competence)
    start = date.fromisoformat(request.competence)
    days = monthrange(start.year, start.month)[1]
    end = start.replace(day=days)
    roster = store.latest()
    active = {}
    for (category, code), (_, data) in roster.items():
        if category == "contract" and data:
            c = Contract.model_validate(data)
            if c.start <= end and (not c.end or c.end >= start):
                active[code] = c
    ceded = _ceded(store, active, start, end)
    benefit = _benefit_days(store, active, start, end)
    if bool(request.no_activity_review) != (not active):
        raise Conflict("INVALID_NO_ACTIVITY")
    if not active and any((request.wages_paid, request.cpp_paid, request.fgts_paid)):
        raise Conflict("INVALID_SETTLEMENT_PERIOD")
    for w in request.people:
        if (
            not roster.get(("worker", w.worker))
            or roster["worker", w.worker][0] != w.revision
            or not roster["worker", w.worker][1]
        ):
            raise Conflict("STALE_WORKER")
    for line in request.pay:
        if line.contract not in active or roster["contract", line.contract][0] != line.revision:
            raise Conflict("STALE_CONTRACT")
        revision, raw = roster.get(("rubric", line.rubric), (0, None))
        if not raw or line.rubric_revision != revision:
            raise Conflict("STALE_RUBRIC")
        rubric = Rubric.model_validate(raw)
        c = active[line.contract]
        first = max(start, c.start)
        last = min(end, c.end or end)
        # R1-FOLHA-042: days ceded with the cessionary paying are not paid here.
        # R1-FOLHA-033/048: nor days of a benefit the Previdência pays directly.
        off = ceded.get(line.contract, set()) | benefit.get(line.contract, set())
        paid_days = [d for d in range(first.day, last.day + 1) if d not in off]
        if not paid_days and any(
            value not in (0, None)
            for key, value in line.model_dump().items()
            if key not in ("contract", "revision", "rubric", "rubric_revision")
            and not key.endswith("_bps")
        ):
            # The engine needs one line per active contract: here it pays nothing.
            raise Conflict("CEDED_CONTRACT")
        if line.attendance and [d.day for d in line.attendance.days] != paid_days:
            raise ValueError("attendance must cover every active day exactly once")
        if (
            rubric.start > first
            or (rubric.end and rubric.end < last)
            or line.working_days + line.rest_days > len(paid_days)
        ):
            raise Conflict("INVALID_INTERVAL")
    used = (
        {("worker", w.worker) for w in request.people}
        | {("contract", c) for c in active}
        | {("rubric", p.rubric) for p in request.pay}
    )
    sources = sorted(
        (category, code, version, digest(data))
        for (category, code), (version, data) in roster.items()
        if data and (category, code) in used
    )
    rows = history(store)
    result = calculate(
        request.terms,
        request.pay,
        request.people,
        active,
        openings=_openings(rows, request),
        params=params,
        obligations={o.worker: o for o in request.obligations},
        active=_active_share(active, start, end, ceded),
    )
    following = min((m for m in rows if m > request.competence), default=None)
    if following:
        closing = _bank({"result": result}, "bank_balance")
        if closing != _bank(rows[following], "bank_opening") or (
            closing and month_index(following) != month_index(request.competence) + 1
        ):
            raise Conflict("BANK_DEPENDENT_MONTH")
        if closing:
            later = {p["contract"]: p["revision"] for p in rows[following]["request"]["pay"]}
            if any(
                p.contract in closing and later.get(p.contract) != p.revision for p in request.pay
            ):
                raise Conflict("BANK_CONTRACT_REVIEW")
    facts = _facts(request)
    label = params.engine_label
    payload = dict(
        version=f"nfcore.payroll/{label}",
        request=facts,
        result=result,
        source_digest=digest(sources),
        digest=digest([store.scope.identity_material, label, facts, sources, result]),
    )
    # The certified 2026 snapshot shape is preserved byte for byte; every other
    # exercise records the exact normative version and its official sources.
    if label != "2026.1":
        payload["parameters"] = params.describe()
    return payload


def _active_share(
    active: dict[str, Contract],
    start: date,
    end: date,
    ceded: dict[str, set[int]] | None = None,
) -> dict[str, Fraction]:
    """Share of the month each worker had an employment contract (salário-família).

    R1-FOLHA-042: days ceded with the cessionary paying the remuneration are left
    out, because this employer pays no salary with which to pay the quota.
    """
    days: dict[str, set[int]] = {}
    for code, c in active.items():
        if c.kind in EMPLOYEE:
            first = max(start, c.start).day
            last = min(end, c.end or end).day
            off = (ceded or {}).get(code, set())
            days.setdefault(c.worker, set()).update(
                d for d in range(first, last + 1) if d not in off
            )
    return {worker: Fraction(len(d), end.day) for worker, d in days.items()}


def _ceded(
    store: Payroll, active: dict[str, Contract], start: date, end: date
) -> dict[str, set[int]]:
    """R1-FOLHA-042: days of the month ceded with the cessionary paying (T25 receipts)."""
    if not active:
        return {}
    events: dict[str, list[object]] = {}
    for code, payload in store.conn.execute(
        "SELECT contract, payload FROM fm_dp_events WHERE contract = ANY(%s) "
        "AND payload->'facts'->'event'->>'kind' IN ('cession','cession_end') "
        "ORDER BY sequence_no",
        (sorted(active),),
    ):
        events.setdefault(code, []).append(Event.model_validate(payload["facts"]).event)
    ceded: dict[str, set[int]] = {}
    for code, items in events.items():
        for opened, last in cession_periods(items):
            if opened.payer != "cessionary":
                continue
            day = max(start, opened.start)
            stop = min(end, last or end)
            while day <= stop:
                ceded.setdefault(code, set()).add(day.day)
                day += timedelta(days=1)
    return ceded


def history(store: Payroll) -> dict[str, Any]:
    return {
        month: {"revision": rev, **payload}
        for month, rev, payload in store.conn.execute(
            """SELECT DISTINCT ON(competence) competence,revision,payload FROM fm_dp_monthly
        ORDER BY competence,revision DESC"""
        )
    }


def close(store: Payroll, request: Close) -> dict[str, Any]:
    from psycopg.types.json import Jsonb

    store.lock()
    old = history(store).get(request.competence)
    if old and old["request"] == _facts(request):
        return dict(old)
    if request.revision != (old["revision"] if old else 0):
        raise Conflict("STALE_REVISION")
    payload = snapshot(store, request)
    number = request.revision + 1
    store.conn.execute(
        """INSERT INTO fm_dp_monthly
        (host,tenant,unit,environment,competence,revision,payload,actor,correlation)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            *store.scope.identity_material,
            request.competence,
            number,
            Jsonb(payload),
            store.actor,
            store.scope.correlation_id,
        ),
    )
    return {"revision": number, **payload}


def feed(rows: dict[str, Any], month: str) -> dict[str, Any]:
    if month not in rows:
        raise Conflict("PAYROLL_MONTH_MISSING")
    totals = rows[month]["result"]["totals"]
    evidence = {rows[month]["digest"]}
    cash = 0
    for row in rows.values():
        for key, item in (
            ("wages_paid", "qualifying_wages"),
            ("fgts_paid", "fgts"),
            ("cpp_paid", "cpp"),
        ):
            proof = row["request"][key]
            if proof and proof["month"] == month:
                evidence.add(row["digest"])
                cash += row["result"]["totals"][item]
    return dict(
        payroll=cash,
        real_payroll_expense_excluding_employer=totals["gross"] + totals["fgts"],
        employer_contributions=totals["employer"],
        evidence=digest(sorted(evidence)),
    )


def factor(rows: dict[str, Any], request: Factor, *, project: bool = False) -> dict[str, Any]:
    months = [
        MonthFacts(date.fromisoformat(m.competence), m.revenue, 0, m.payroll, m.evidence)
        for m in request.prior
    ]
    annual = []
    for m in request.months:
        values = feed(rows, m.competence)
        evidence = digest([request.review, values["evidence"], m.evidence])
        annual.append(
            HistoryMonth(
                competence=m.competence,
                trade_revenue=m.trade,
                service_revenue=m.services,
                payroll=values["payroll"],
                evidence=evidence,
                real_payroll_expense_excluding_employer=values[
                    "real_payroll_expense_excluding_employer"
                ],
            )
        )
        months.append(
            MonthFacts(
                date.fromisoformat(m.competence),
                m.trade + m.services,
                0,
                values["payroll"],
                evidence,
            )
        )
    facts = SimplesFacts(
        months[-1].competence,
        date.fromisoformat(request.opened_month),
        request.uf,
        Activity.SERVICE_FACTOR_R,
        tuple(months),
        request.review,
        request.review,
        request.review,
    )
    result = calculate_simples(facts, ordinary_domestic_base_cents=request.months[-1].services)
    if project:
        projected = next_factor_r(facts)
        return dict(
            current=str(result.factor_r) if result.factor_r is not None else None,
            following=str(projected) if projected is not None else None,
        )
    return dict(
        annex=result.annex.value,
        factor_r=str(result.factor_r) if result.factor_r is not None else None,
        factor_payroll_cents=result.factor_payroll_cents,
        factor_revenue_cents=result.factor_revenue_cents,
        history=[item.model_dump() for item in annual],
    )


def real(rows: dict[str, Any], request: Real) -> dict[str, Any]:
    q = request.quarter
    period = date.fromisoformat(q.period_start)
    if period.month not in (1, 4, 7, 10):
        raise ValueError("Invalid quarter")
    inputs = [feed(rows, period.replace(month=period.month + i).isoformat()) for i in range(3)]
    cost = sum(
        i["real_payroll_expense_excluding_employer"] + i["employer_contributions"] for i in inputs
    )
    statements = [
        rows[period.replace(month=period.month + i).isoformat()].get("provisions") for i in range(3)
    ]
    detail: dict[str, Any] = {}
    if any(statements):
        if not all(statements):
            raise Conflict("PROVISION_RECONCILE")
        dre: dict[str, int] = {}
        for statement in statements:
            if statement is None:
                raise Conflict("PROVISION_RECONCILE")
            cost += statement["adjustment"]
            for center, values in statement["dre"].items():
                dre[center] = dre.get(center, 0) + values["expense"]
            inputs.append({"provision_digest": statement["digest"]})
        if sum(dre.values()) != cost:
            raise Conflict("PROVISION_RECONCILE")
        detail["dre_by_cost_center"] = dre
    after = Quarter.model_validate(
        {**q.model_dump(), "real_accounting_result": q.real_accounting_result - cost}
    )
    return dict(
        **detail,
        payroll_expense=cost,
        real_accounting_result=after.real_accounting_result,
        evidence=digest(inputs),
        simulation=simulate(period, after),
    )


def _benefit_days(
    store: Payroll, active: dict[str, Contract], start: date, end: date
) -> dict[str, set[int]]:
    """R1-FOLHA-033/048: days of the month inside a leave the Previdência pays directly.

    Licença-adotante (Lei 8.213/1991 art. 71-A) and the salário-paternidade of a MEI's
    employee (art. 73-D §3º): the employer pays no salary for the legal period, so a
    pay line covering those days would pay the same days twice. The Empresa Cidadã
    extension that follows is paid by the employer in the event statement itself.
    """
    if not active:
        return {}
    off: dict[str, set[int]] = {}
    for code, payload in store.conn.execute(
        "SELECT contract, payload FROM fm_dp_events WHERE contract = ANY(%s) "
        "AND payload->'facts'->'event'->>'kind' = ANY(%s) ORDER BY sequence_no",
        (sorted(active), list(PAID_BY_SOCIAL_SECURITY)),
    ):
        e = Event.model_validate(payload["facts"]).event
        if not isinstance(e, Absence):
            continue
        legal = 120 if e.kind == "adoption" else paternity_days(e.start)[0]
        day = max(start, e.start)
        stop = min(end, e.start + timedelta(days=legal - 1))
        while day <= stop:
            off.setdefault(code, set()).add(day.day)
            day += timedelta(days=1)
    return off
