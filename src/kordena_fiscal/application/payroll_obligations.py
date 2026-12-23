"""T29. Scoped internal statements in cents. No delivery or payment authority."""

from typing import Annotated, Any, Literal

from psycopg.types.json import Jsonb
from pydantic import Field

from kordena_fiscal.application.monthly_payroll import Close, Month, digest, history, snapshot
from kordena_fiscal.application.payroll import Conflict, Ref
from kordena_fiscal.application.payroll_provisions import report, sources
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.monthly_payroll import Amount
from kordena_fiscal.tax.payroll_provisions import provision
from kordena_fiscal.tax.payroll_regimes import christmas_terms

Row = dict[str, Any]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
FIELDS = ("gross", "inss", "irrf", "cpp", "rat", "third_party", "fgts", "fgts_fine")
STALE = "OBLIGATIONS_STALE"
MISMATCH = "OBLIGATIONS_UNBALANCED"


class Retention(ContractModel):
    reference: Ref
    kind: Literal["inss", "irrf"]
    cents: Annotated[int, Field(gt=0, le=10**12)]


class Reinf(ContractModel):
    """Normalized debit-only statement with separately supplied control totals."""

    cnpj: Annotated[str, Field(pattern=r"^[A-Z0-9]{12}[0-9]{2}$")]
    competence: Month
    receipt: Ref
    inss: Amount
    irrf: Amount
    entries: list[Retention] = Field(max_length=2000)


class SocialControl(ContractModel):
    receipt: Ref
    previdenciario: Amount
    irrf: Amount
    fgts: Amount


class Review(ContractModel):
    esocial: SocialControl
    competence: Month
    review: Ref
    reinf: Reinf
    # Evidence of settlement, never inferred from the event date.
    paid: dict[Annotated[str, Field(pattern=r"^(evt|cct)[.][A-Za-z0-9_.-]{1,64}$")], Ref] = Field(
        default_factory=dict, max_length=4000
    )
    preview_digest: Hash | None = None


class Annual(ContractModel):
    worker: Ref
    # R1-FOLHA-006: informe de rendimentos for any closed calendar year.
    year: Annotated[int, Field(ge=2025, le=2099)]


def _require(ok: bool, code: str = MISMATCH) -> None:
    if not ok:
        raise Conflict(code)


def _scope(store: Payroll) -> None:
    _require(store.scope.environment is FiscalEnvironment.HOMOLOGATION, "SANDBOX_REQUIRED")
    store.lock()
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_obligations')").fetchone():
        raise RuntimeError("Missing obligations partition")


def _book(store: Payroll) -> Row:
    return {
        m: data
        for m, data in store.conn.execute("""
       SELECT DISTINCT ON(competence) competence,payload FROM fm_dp_obligations
       ORDER BY competence,revision DESC""")
    }


def _reconcile(statement: Reinf, cnpj: str, m: str, refs: set[str]) -> dict[str, int]:
    _require(statement.cnpj == cnpj and statement.competence == m, "REINF_SCOPE")
    seen: set[tuple[str, str]] = set()
    totals = dict(inss=0, irrf=0)
    for line in statement.entries:
        key = line.reference, line.kind
        _require(key not in seen and line.reference not in refs, "REINF_OVERLAP")
        seen.add(key)
        totals[line.kind] += line.cents
    _require(totals == dict(inss=statement.inss, irrf=statement.irrf), "REINF_TOTALS")
    return totals


def _event(result: Row) -> Row:
    credits = result["credits"]
    debits = result["deductions"]
    return dict(
        gross=sum(credits.values()) - credits.get("1ª parcela 13º", 0),
        inss=sum(v for k, v in debits.items() if "INSS" in k),
        irrf=sum(v for k, v in debits.items() if "IRRF" in k),
        bonus=credits.get("13º salário", 0) + credits.get("13º projetado no ano seguinte", 0),
        bonus_inss=debits.get("INSS 13º", 0),
        bonus_irrf=debits.get("IRRF 13º", 0),
        exempt=sum(
            credits.get(k, 0)
            for k in (
                "Abono pecuniário",
                "Dobra e terço",
                "65 Férias proporcionais",
                "66 Férias adquiridas e dobra",
                "68 Terço constitucional",
                "69 Aviso indenizado",
            )
        ),
    )


def _vacation_double_reviewed(result: Row) -> None:
    """R1-FOLHA-047: receipts issued before the review kept the vacation dobra out of
    IRRF (SD Cosit nº 1/2009 says it is income). They are not recalculated
    retroactively; the automatic close of the affected month waits for review."""
    _require(not result["credits"].get("Dobra e terço"), "VACATION_DOUBLE_IRRF_REVIEW")


def _build(
    store: Payroll, req: Review, cnpj: str, revision: int, rows: Row, provisions: Row, inputs: Row
) -> Row:
    m = req.competence
    _require(m in rows, "PAYROLL_MONTH_MISSING")
    _require(provisions.get(m, {}).get("status") == "current", "PROVISION_RECONCILE")
    monthly = rows[m]
    close = Close.model_validate(monthly["request"])
    _require(
        close.competence == m
        and monthly["revision"] == close.revision + 1
        and snapshot(store, close) == {k: v for k, v in monthly.items() if k != "revision"},
        STALE,
    )
    totals = monthly["result"]["totals"]
    amounts = {k: totals.get(k, 0) for k in FIELDS}
    exempt = close.christmas_cpp_exempt()
    # Codex review of PR #707 (P1): salário-família paid to workers is deducted
    # from the previdenciário guide (Lei 8.213 art. 68), not left as payable.
    family_offset = totals.get("cpp_offset", 0)
    cash: Row = {}
    refs: set[str] = set()
    required: set[str] = set()

    def add(worker: str, part: Row) -> None:
        entry = cash.setdefault(worker, {})
        for key in ("gross", "inss", "irrf", "bonus", "bonus_inss", "bonus_irrf", "exempt"):
            entry[key] = entry.get(key, 0) + part.get(key, 0)

    # IRRF follows evidenced cash. Employer contributions and FGTS stay by competence.
    amounts["irrf"] = 0
    paid_sources = []
    for period, row in sorted(rows.items()):
        if period > m:
            continue
        payment = row["request"]["wages_paid"]
        _require(
            payment is not None or not row["result"]["totals"]["gross"], "PAYROLL_PAYMENT_MISSING"
        )
        if payment and payment["month"] == m:
            _require(provisions.get(period, {}).get("status") == "current", STALE)
            refs.add(payment["evidence"])
            paid_sources.append(row["digest"])
            amounts["irrf"] += row["result"]["totals"]["irrf"]
            for worker, line in row["result"]["workers"].items():
                add(worker, line)
    for receipt in inputs[m]["events"]:
        _require(
            receipt["digest"]
            == digest(
                [
                    "nfcore.dp.events/1",
                    store.scope.identity_material,
                    {k: v for k, v in receipt.items() if k != "digest"},
                ]
            ),
            STALE,
        )
        key = "evt." + receipt["key"]
        required.add(key)
        refs.add(receipt["key"])
        result = receipt["result"]
        _vacation_double_reviewed(result)
        part = _event(result)
        add(receipt["facts"]["person"]["worker"], part)
        credits = result["credits"]
        base = sum(
            credits.get(k, 0)
            for k in ("Férias", "Terço de férias", "Licença remunerada", "50 Saldo salarial")
        )
        christmas = sum(
            credits.get(k, 0) for k in ("13º salário", "13º projetado no ano seguinte")
        )
        charges = provision(base, 0, close.terms, 800)
        # R1-FOLHA-053: a CPRB company pays no CPP on the 13º in 2025-2027
        # (Lei 12.546 art. 9º-A §1º, Lei 14.973/2024); RAT and terceiros stay.
        bonus = provision(christmas, 0, christmas_terms(close.terms, exempt), 800)
        for field in ("cpp", "rat", "third_party"):
            amounts[field] += charges[field] + bonus[field]
        for field in ("fgts", "fgts_fine"):
            amounts[field] += result[field]
        for field in ("gross", "inss", "irrf"):
            amounts[field] += part[field]
    for (agreement,) in store.conn.execute(
        "SELECT payload FROM fm_dp_collective WHERE payload->'agreement'->>'settlement'=%s"
        " ORDER BY instrument",
        (m,),
    ):
        _require(
            agreement["closed"]
            and agreement["digest"]
            == digest(
                [
                    store.scope.identity_material,
                    {k: v for k, v in agreement.items() if k not in ("digest", "closed")},
                ]
            ),
            STALE,
        )
        instrument = agreement["agreement"]["instrument"]
        required.add("cct." + instrument)
        refs.add(instrument)
        for field in FIELDS:
            amounts[field] += agreement["totals"].get(field, 0)
        for month in agreement["months"]:
            for worker, line in month["workers"].items():
                add(worker, line)
        for event in agreement["events"]:
            original = next(
                (
                    r
                    for r in inputs[event["competence"]]["events"]
                    if r["digest"] == event["source"]
                ),
                None,
            )
            if original is None:
                raise Conflict(STALE)
            add(original["facts"]["person"]["worker"], _event(event["delta"]))
    _require(set(req.paid) == required, "SPECIAL_PAYMENT_MISSING")
    refs.update(req.paid.values())
    _require(
        sum(x["irrf"] for x in cash.values()) == amounts["irrf"] and min(amounts.values()) >= 0
    )
    reinf = _reconcile(req.reinf, cnpj, m, refs)
    social = sum(amounts[k] for k in ("inss", "cpp", "rat", "third_party"))
    _require(family_offset <= social, MISMATCH)
    guides = dict(
        previdenciario=social - family_offset + reinf["inss"],
        irrf=amounts["irrf"] + reinf["irrf"],
    )
    fgts = amounts["fgts"] + amounts["fgts_fine"]
    _require(
        req.esocial.receipt != req.reinf.receipt
        and (social, amounts["irrf"], fgts)
        == (req.esocial.previdenciario, req.esocial.irrf, req.esocial.fgts),
        "ESOCIAL_TOTALS",
    )
    source = digest([monthly["digest"], provisions[m]["digest"], paid_sources])
    data = dict(
        version="nfcore.obligations/2026.1",
        competence=m,
        revision=revision,
        cnpj=cnpj,
        request=req.model_dump(mode="json", exclude={"preview_digest"}),
        source=source,
        payroll=amounts,
        reinf=reinf,
        darf=guides,
        dctfweb=sum(guides.values()),
        fgts_digital=dict(
            channel="PIX",
            cnpj=cnpj,
            competence=m,
            cents=fgts,
            status="sandbox_only",
            qr_code=None,
            copy_paste=None,
        ),
        income=cash,
        payment_authorized=False,
        transmitted=False,
    )
    if family_offset:
        data["deductions"] = dict(salario_familia=family_offset)
    return {**data, "digest": digest([store.scope.identity_material, data])}


def process(store: Payroll, req: Review, cnpj: str, *, commit: bool) -> Row:
    _scope(store)
    _require(bool(req.preview_digest) == commit, "PREVIEW_REQUIRED")
    m = req.competence
    cnpj = Cnpj(cnpj).value
    book = _book(store)
    old = book.get(m, {})
    for other, prior in book.items():
        if other != m:
            _require(
                prior["request"]["reinf"]["receipt"] != req.reinf.receipt
                and prior["request"]["esocial"]["receipt"] != req.esocial.receipt,
                "OBLIGATIONS_DUPLICATE_RECEIPT",
            )
    provisions = report(store)
    rows = history(store)
    inputs = sources(store, rows)
    revision = old.get("revision", 0)
    if old and old["request"] == req.model_dump(mode="json", exclude={"preview_digest"}):
        replay = _build(store, req, cnpj, revision, rows, provisions, inputs)
        if replay == old:
            _require(not commit or req.preview_digest == old["digest"], STALE)
            return {**old, "closed": True}
    data = _build(store, req, cnpj, revision + 1, rows, provisions, inputs)
    if commit:
        _require(req.preview_digest == data["digest"], STALE)
        store.conn.execute(
            """INSERT INTO fm_dp_obligations
          (host,tenant,unit,environment,competence,revision,payload,actor,correlation)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                *store.scope.identity_material,
                m,
                revision + 1,
                Jsonb(data),
                store.actor,
                store.scope.correlation_id,
            ),
        )
    return {**data, "closed": commit}


def income(store: Payroll, query: Annual, cnpj: str) -> Row:
    _scope(store)
    book = _book(store)
    months = [f"{query.year}-{i:02d}-01" for i in range(1, 13)]
    _require(all(m in book for m in months), "INCOME_YEAR_INCOMPLETE")
    provisions = report(store)
    rows = history(store)
    inputs = sources(store, rows)
    totals: dict[str, int] = {}
    for m in months:
        entry = book[m]
        req = Review.model_validate(entry["request"])
        _require(
            req.competence == m
            and entry == _build(store, req, cnpj, entry["revision"], rows, provisions, inputs),
            STALE,
        )
        for field, value in entry["income"].get(query.worker, {}).items():
            totals[field] = totals.get(field, 0) + value
    _require(bool(totals), "INCOME_WORKER_MISSING")
    return dict(
        cnpj=cnpj,
        worker=query.worker,
        year=query.year,
        taxable=totals["gross"] - totals["bonus"] - totals["exempt"],
        exempt=totals["exempt"],
        inss=totals["inss"] - totals["bonus_inss"],
        irrf=totals["irrf"] - totals["bonus_irrf"],
        bonus_net=totals["bonus"] - totals["bonus_inss"] - totals["bonus_irrf"],
        bonus_irrf=totals["bonus_irrf"],
        source=digest([book[m]["digest"] for m in months]),
    )


class Payslips(ContractModel):
    competence: Month


def payslips(store: Payroll, query: Payslips, cnpj: str) -> Row:
    """T30: only the current, reproducible ordinary payroll, grouped per worker."""
    _scope(store)
    row = history(store).get(query.competence)
    if not row:
        raise Conflict("PAYROLL_MONTH_MISSING")
    request = Close.model_validate(row["request"])
    _require(
        request.competence == query.competence and row["revision"] == request.revision + 1, STALE
    )
    current = snapshot(store, request)
    _require(row == dict(current, revision=row["revision"]), STALE)
    workers = current["result"]["workers"]
    _require(bool(workers), "NO_PAYSLIPS")
    roster = store.latest()
    components: dict[str, dict[str, int]] = {worker: {} for worker in workers}
    for code, line in current["result"]["lines"].items():
        worker = roster["contract", code][1]["worker"]
        parts = components[worker]
        for field in (
            "fixed",
            "hourly",
            "commission",
            "overtime",
            "night",
            "night_overtime_premium",
            "risk",
            "additional",
            "dsr",
            "absence",
            "fgts",
        ):
            parts[field] = parts.get(field, 0) + line.get(field, 0)
    for worker, parts in components.items():
        _require(
            sum(parts.values()) - parts["absence"] - parts["fgts"] == workers[worker]["gross"],
            STALE,
        )
        parts["fixed"] += parts["absence"]
    return dict(
        cnpj=cnpj,
        competence=query.competence,
        revision=row["revision"],
        workers=workers,
        components=components,
        net_total=current["result"]["totals"]["net"],
        source=current["digest"],
    )
