"""Scoped, reviewed CLT previews. No inferred payment date or personnel registry."""

from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from lxml import etree
from pydantic import Field, model_validator

from kordena_fiscal.application.collective_payroll import historical
from kordena_fiscal.application.esocial_projection import preview_envelope
from kordena_fiscal.application.esocial_projection import preview_node as node
from kordena_fiscal.application.monthly_payroll import Close, Month, digest, history, snapshot
from kordena_fiscal.application.payroll import Conflict, Contract, Ref, Worker
from kordena_fiscal.application.payroll_provisions import report, sources
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax import working_time
from kordena_fiscal.tax.payroll_events import (
    Convocation,
    Day,
    Event,
    IntermittentTermination,
    Termination,
    average_policy,
)
from kordena_fiscal.tax.payroll_parameters import select
from kordena_fiscal.tax.working_time import exempt_from_control

Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Code = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,29}$")]
STALE = "STALE_PAYROLL_REFERENCE"
REVIEW = "ESOCIAL_PAYROLL_REVIEW_REQUIRED"
# R1-FOLHA-021: worker categories evidenced by the official S-1.3 XSD itself
# (S-2200 {aprend} for 103, S-1200 {infoInterm} for 111, S-2300 {infoEstagiario}
# for 901). Other Table 01 codes stay blocked until the official table is pinned.
CATEGORY = {
    EngagementKind.CLT: "101",
    EngagementKind.APPRENTICE: "103",
    EngagementKind.INTERMITTENT: "111",
    EngagementKind.INTERN: "901",
}
# R1-FOLHA-041: contribuintes individuais, conferidos no Anexo I dos leiautes S-1.3
# (Tabelas, cons. até NT 08/2026, SHA-256 f425f150...136a): Tabela 01 códigos 701
# (autônomo em geral), 722 (diretor não empregado sem FGTS) e 723 (empresário, sócio
# e membro de conselho), com a natureza da Tabela 03 exigida da rubrica do pró-labore
# ou do serviço (3501, 3506 e 3508). 721 fica de fora porque o motor não calcula FGTS
# para sócio; 711/712 (transportadores) têm base própria e continuam fora.
INDIVIDUAL_CATEGORIES = {
    EngagementKind.PARTNER: {"722": "3506", "723": "3508"},
    EngagementKind.INDEPENDENT: {"701": "3501"},
}
KINDS = (*CATEGORY, *INDIVIDUAL_CATEGORIES)
# S-1200 {infoAgNocivo}: N for 901 and for 7XX other than 731/734/738 (XSD).
NO_EXPOSURE = {"901", "701", "722", "723"}
Category = Literal["101", "103", "111", "901", "701", "722", "723"]
INDIVIDUAL = {"701", "722", "723"}


def category_matches(kind: EngagementKind, category: str) -> bool:
    return CATEGORY.get(kind) == category or category in INDIVIDUAL_CATEGORIES.get(kind, {})


class Review(ContractModel):
    profile_sha256: Hash
    review: Ref
    approved: Literal[True]


class Personal(Review):
    event_key: Ref
    receipt_sha256: Hash
    cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")]
    contract_revision: Annotated[int, Field(gt=0)]
    worker_revision: Annotated[int, Field(gt=0)]


class Schedule(ContractModel):
    """R1-FOLHA-056: contractual schedule of S-2200 {horContratual} (EC 141/2026).

    ``weekly_minutes`` becomes {qtdHrsSem}; ``journey`` is {tpJornada} checked
    against the admission date (MOS S-2200 10.4/10.10); ``exempt`` is EC 141 art. 8º
    (graduate earning at least 2,5x the RGPS ceiling, {tpRegJor} = 3).
    """

    weekly_minutes: Annotated[int, Field(ge=60, le=5999)]
    weekly_rest_days: Annotated[int, Field(ge=0, le=7)]
    journey: Literal["2", "3", "4", "5", "6", "7", "9", "13", "14", "15", "16", "17", "18", "19"]
    part_time: Literal["0", "2", "3"] = "0"
    night: Literal["S", "N"]
    description: Annotated[str, Field(min_length=1, max_length=999)]
    collective_agreement: Ref | None = None
    exempt_graduate: bool = Field(default=False, strict=True)
    monthly_remuneration: Annotated[int, Field(ge=0, le=10**12)] = 0


class Admission(Personal):
    event: Literal["S-2200"]
    birth: Day
    sex: Literal["M", "F"]
    race: Literal[1, 2, 3, 4, 5]
    education: Annotated[str, Field(pattern=r"^(0[1-9]|1[012])$")]
    born_in_brazil_and_brazilian: Literal[True]
    union_cnpj: Annotated[str, Field(pattern=r"^[0-9]{14}$")]
    ordinary_urban_clt_101_rgps_first_admission: Literal[True]
    schedule: Schedule | None = None


class Change(Personal):
    event: Literal["S-2206"]
    effective: Day
    ordinary_clt_101_rgps: Literal[True]
    position: Annotated[str, Field(min_length=1, max_length=100)]
    cbo: Annotated[str, Field(pattern=r"^[0-9]{6}$")]


class Exit(Personal):
    """S-2299 for 101 and, since R1-FOLHA-049, for the intermittent contract (111).

    Table 19 code 35 (extinção do contrato intermitente) ended on 30/06/2018, so the
    111 rescission uses the ordinary codes, all of them valid for every category.
    Code 31 (reversão de reintegração) ended on 17/09/2024 (MOS S-2299 item 22).
    """

    event: Literal["S-2299"]
    reason: Literal["01", "02", "06", "07", "33"]
    # R1-FOLHA-052: {pensAlim} is required for every CLT contract (XSD: "obrigatório e
    # exclusivo" when tpRegTrab = 1). It records a court-ordered alimony withheld from
    # the FGTS, a fact of the case declared by the reviewer, never presumed:
    # 0 none, 1 percentage, 2 amount, 3 both. Amount in cents.
    alimony: Literal["0", "1", "2", "3"]
    # Percentual em centésimos (1250 = 12,50%), como os valores em centavos.
    alimony_percent: Annotated[int, Field(gt=0, le=10000)] | None = None
    alimony_amount: Annotated[int, Field(gt=0)] | None = None

    @model_validator(mode="after")
    def _alimony(self) -> "Exit":
        if (self.alimony in ("1", "3")) != (self.alimony_percent is not None):
            raise ValueError("alimony_percent only with alimony 1 or 3")
        if (self.alimony in ("2", "3")) != (self.alimony_amount is not None):
            raise ValueError("alimony_amount only with alimony 2 or 3")
        return self
    # MOS S-2299 item 13.1: the days worked in the termination month, one {dia}
    # each; [0] when none (XSD TS_dia). Only for 111 and bound to the T25 receipts.
    worked_days: list[Annotated[int, Field(ge=0, le=31)]] | None = Field(
        default=None, min_length=1, max_length=31
    )


class Monthly(Review):
    competence: Month
    payroll_digest: Hash


class Closing(Monthly):
    event: Literal["S-1299"]
    no_other_periodic_events: Literal[True]


class DeductionReference(ContractModel):
    code: Code
    revision: Annotated[int, Field(gt=0)]


# T23 pinned Table 03. Card/ticket only for meal and food vouchers.
DEDUCTIONS = {
    "absence": {"9207", "9209"},
    "vt": {"9216"},
    "vr": {"9241", "9242"},
    "va": {"9241", "9242"},
}
# Codex review of PR #707 (P1): per-worker obligations of R1-FOLHA-014..017 reach
# S-1200/S-1210 with their Table 03 natures (pensão 9213, consignado 9253/9254,
# contribuição assistencial 9232, salário-família 1409 as a credit).
OBLIGATIONS = {
    "alimony": {"9213"},
    "consigned": {"9253", "9254"},
    "union_due": {"9232"},
    "family_allowance": {"1409"},
}
NATURES = {**DEDUCTIONS, **OBLIGATIONS}


class PayReview(Personal, Monthly):
    deduction_rubrics: dict[
        Literal[
            "absence", "vt", "vr", "va", "alimony", "consigned", "union_due", "family_allowance"
        ],
        DeductionReference,
    ] = Field(default_factory=dict)
    statement: Code
    ordinary_clt_101_single_contract: bool = Field(strict=True)
    additional_contracts: list[Code] = Field(default_factory=list, max_length=99)
    # The reviewer confirms the Table 01 category derived from the T23 contract.
    category: Category = "101"


class Earnings(PayReview):
    event: Literal["S-1200"]
    lotation: Code
    table: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,8}$")]
    income_assessment: Literal[0, 1]
    component_rubrics: dict[
        Literal[
            "hourly",
            "commission",
            "overtime",
            "night",
            "night_overtime_premium",
            "risk",
            "additional",
            "dsr",
        ],
        Code,
    ] = Field(default_factory=dict)
    basis: Literal["monthly", "bonus", "retroactive"] = "monthly"
    credit_rubric: Code | None = None
    advance_rubric: Code | None = None
    instrument: Ref | None = None
    agreement_date: Day | None = None
    inss_rubric: Code | None = None
    irrf_rubric: Code | None = None
    # S-1200 {infoAgNocivo}: mandatory for 1XX categories (XSD CONDICAO_GRUPO),
    # Table 02 values enumerated in the XSD; never inferred by NFCore.
    exposure: Literal[1, 2, 3, 4] | None = None
    # S-1200 {infoInterm}: days actually worked by a 111 employee, bound to the
    # T25 convocation receipts of the competence; [0] when nobody was called.
    worked_days: list[Annotated[int, Field(ge=0, le=31)]] = Field(
        default_factory=list, max_length=31
    )
    # R1-FOLHA-041, only for 701/722/723 without S-2300: {infoComplem} (nmTrab from
    # the T23 cadastro, dtNascto reviewed) and {infoComplCont/codCBO}. The reviewer
    # confirms the worker has no RET registration active in the competence.
    birth: Day | None = None
    cbo: Annotated[str, Field(pattern=r"^[0-9]{6}$")] | None = None
    no_ret_registration: Literal[True] | None = None


class Payment(PayReview):
    event: Literal["S-1210"]
    paid_on: Day
    settlement_evidence: Ref


PayrollReview = Admission | Change | Exit | Earnings | Payment | Closing


def personnel_sources(
    store: Payroll, kinds: tuple[str, ...] = ("clt",)
) -> list[dict[str, Any]]:
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Missing payroll partition")
    roster = store.latest()
    result = []
    for (row,) in store.conn.execute("SELECT payload FROM fm_dp_events ORDER BY sequence_no"):
        facts = Event.model_validate(row["facts"])
        revision, raw = roster.get(("contract", facts.contract), (0, None))
        worker, person = roster.get(("worker", facts.person.worker), (0, None))
        if raw and person and raw["worker"] == facts.person.worker and raw["kind"] in kinds:
            result.append(
                dict(
                    event_key=row["key"],
                    receipt_sha256=row["digest"],
                    contract=facts.contract,
                    worker=facts.person.worker,
                    contract_revision=revision,
                    worker_revision=worker,
                    kind=facts.event.kind,
                )
            )
    # A new hire has no T25 receipt yet. Bind the reviewed identity to both
    # current T23 revisions, only while no T25 identity exists for the contract.
    issued = {r["contract"] for r in result}
    for (category, code), (cv, raw) in roster.items():
        if category != "contract" or not raw or raw["kind"] not in kinds or code in issued:
            continue
        wv, person = roster.get(("worker", raw["worker"]), (0, None))
        if not person or raw.get("end"):
            continue
        result.append(
            dict(
                event_key=code,
                contract=code,
                worker=raw["worker"],
                contract_revision=cv,
                worker_revision=wv,
                kind="admission",
                receipt_sha256=digest(
                    ["nfcore.dp.admission/1", store.scope.identity_material, cv, raw, wv, person]
                ),
            )
        )
    return result


def _person(
    store: Payroll,
    req: Personal,
    issuer: Cnpj,
    kinds: tuple[EngagementKind, ...] | None = None,
    admission: bool | None = None,
) -> tuple[Contract, Worker, Event | None, dict[str, Any]]:
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Missing payroll partition")
    if kinds is None:
        kinds = (
            KINDS
            if isinstance(req, PayReview)
            else (EngagementKind.CLT, EngagementKind.INTERMITTENT)
            if isinstance(req, Exit)
            else (EngagementKind.CLT,)
        )
    # R1-FOLHA-038: the totalizer reconciliation binds a worker like S-1200 does.
    if admission if admission is not None else isinstance(req, (Admission, PayReview)):
        for source in personnel_sources(store, tuple(str(k) for k in kinds)):
            if (
                source["kind"] == "admission"
                and source["event_key"] == req.event_key
                and source["receipt_sha256"] == req.receipt_sha256
                and source["contract_revision"] == req.contract_revision
                and source["worker_revision"] == req.worker_revision
            ):
                Cpf(req.cpf)
                roster = store.latest()
                contract = Contract.model_validate(roster["contract", req.event_key][1])
                worker = Worker.model_validate(roster["worker", contract.worker][1])
                if (
                    len(contract.code) > 30
                    or store.conn.execute(
                        "SELECT 1 FROM fm_dp_events WHERE contract=%s", (contract.code,)
                    ).fetchone()
                ):
                    raise Conflict(STALE)
                return contract, worker, None, {}
    row = store.conn.execute(
        "SELECT payload FROM fm_dp_events WHERE event_key=%s", (req.event_key,)
    ).fetchone()
    if not row:
        raise Conflict(STALE)
    receipt = row[0]
    if (
        receipt["digest"] != req.receipt_sha256
        or receipt["key"] != req.event_key
        or req.receipt_sha256
        != digest(
            [
                "nfcore.dp.events/1",
                store.scope.identity_material,
                {k: v for k, v in receipt.items() if k != "digest"},
            ]
        )
        or receipt["person_digest"] != digest([issuer.value, Cpf(req.cpf).value])
    ):
        raise Conflict(STALE)
    facts = Event.model_validate(receipt["facts"])
    roster = store.latest()
    cv, raw = roster.get(("contract", facts.contract), (0, None))
    wv, worker = roster.get(("worker", facts.person.worker), (0, None))
    if not raw or not worker or cv != req.contract_revision or wv != req.worker_revision:
        raise Conflict(STALE)
    contract = Contract.model_validate(raw)
    old = historical(store, facts.contract, facts.contract_revision)
    if (
        contract.worker != facts.person.worker
        or old.worker != contract.worker
        or old.start != contract.start
        or old.kind != contract.kind
        or contract.kind not in kinds
        or len(contract.code) > 30
        or facts.person.revision != wv
    ):
        raise Conflict(STALE)
    return contract, Worker.model_validate(worker), facts, receipt


def _month(store: Payroll, req: Monthly) -> dict[str, Any]:
    store.ensure_monthly()
    row = history(store).get(req.competence)
    if not row or row["digest"] != req.payroll_digest:
        raise Conflict(STALE)
    facts = Close.model_validate(row["request"])
    fresh = snapshot(store, facts)
    if (
        facts.competence != req.competence
        or row["revision"] != facts.revision + 1
        or fresh != {k: v for k, v in row.items() if k != "revision"}
    ):
        raise Conflict(STALE)
    return fresh


def _value(parent: etree._Element, fields: dict[str, str]) -> None:
    for tag, value in fields.items():
        node(parent, tag, value)


def _money(amount: int) -> str:
    if amount <= 0:
        raise Conflict(REVIEW)
    return f"{amount // 100}.{amount % 100:02d}"


def _personal(
    event: etree._Element,
    req: Admission | Change | Exit,
    contract: Contract,
    worker: Worker,
    facts: Event | None,
    receipt: dict[str, Any],
    today: date,
    called: set[int] | None = None,
) -> None:
    if isinstance(req, Admission):
        if req.birth >= contract.start or len(worker.name) > 70 or contract.start > today:
            raise Conflict(REVIEW)
        person = node(event, "trabalhador")
        _value(
            person,
            dict(
                cpfTrab=req.cpf,
                nmTrab=worker.name,
                sexo=req.sex,
                racaCor=str(req.race),
                grauInstr=req.education,
            ),
        )
        _value(
            node(person, "nascimento"),
            dict(dtNascto=req.birth.isoformat(), paisNascto="105", paisNac="105"),
        )
        exempt = False
        if req.schedule is not None:
            plan = req.schedule
            exempt = plan.exempt_graduate and exempt_from_control(
                True, plan.monthly_remuneration, select(contract.start).ceiling
            )
            if plan.exempt_graduate != exempt or working_time.check_schedule(
                contract.start,
                plan.weekly_minutes,
                plan.weekly_rest_days,
                plan.journey,
                contract.start,
                exempt=exempt,
                collective_agreement=plan.collective_agreement is not None,
            ):
                raise Conflict(REVIEW)
        link = node(event, "vinculo")
        _value(link, dict(matricula=contract.code, tpRegTrab="1", tpRegPrev="1", cadIni="N"))
        data = node(node(link, "infoRegimeTrab"), "infoCeletista")
        _value(
            data,
            dict(
                dtAdm=contract.start.isoformat(),
                tpAdmissao="1",
                indAdmissao="1",
                # EC 141/2026 art. 8º, Portaria 2041/2026 art. 18: tpRegJor 3.
                tpRegJor="3" if exempt else "1",
                natAtividade="1",
                cnpjSindCategProf=Cnpj(req.union_cnpj).value,
            ),
        )
        info = node(link, "infoContrato")
        node(info, "codCateg", "101")
        if req.schedule is not None:
            plan = req.schedule
            hours, minutes = divmod(plan.weekly_minutes, 60)
            _value(
                node(info, "horContratual"),
                dict(
                    qtdHrsSem=f"{hours}.{minutes * 100 // 60:02d}".removesuffix(".00"),
                    tpJornada=plan.journey,
                    tmpParc=plan.part_time,
                    horNoturno=plan.night,
                    dscJorn=plan.description,
                ),
            )
        return
    _value(node(event, "ideVinculo"), dict(cpfTrab=req.cpf, matricula=contract.code))
    if isinstance(req, Change):
        if (
            req.contract_revision < 2
            or not contract.start < req.effective <= today
            or (contract.end and req.effective >= contract.end)
            or req.position != contract.name
        ):
            raise Conflict(REVIEW)
        change = node(event, "altContratual")
        node(change, "dtAlteracao", req.effective.isoformat())
        link = node(change, "vinculo")
        node(link, "tpRegPrev", "1")
        data = node(link, "infoContrato")
        _value(data, dict(nmCargo=req.position, CBOCargo=req.cbo, codCateg="101"))
        node(data, "localTrabalho")
        return
    if facts is None:
        raise Conflict(STALE)
    term = facts.event
    codes = {
        "dismissal": "02",
        "cause": "01",
        "agreement": "33",
        "resignation": "07",
        "expiry": "06",
        # R1-FOLHA-022: Tabela 19 (S-1.3), motivos 41 e 42 for the apprentice.
        "apprentice_performance": "41",
        "apprentice_school": "42",
    }
    intermittent = contract.kind is EngagementKind.INTERMITTENT
    if intermittent:
        # R1-FOLHA-049: the intermittent rescission exists only for a T25 receipt
        # computed under a reviewed average policy (R1-FOLHA-034, art. 37).
        if not isinstance(term, IntermittentTermination):
            raise Conflict(REVIEW)
        if average_policy(term) is None:
            raise Conflict("INTERMITTENT_AVERAGE_POLICY")
        reason = codes[term.reason]
        days = req.worked_days or []
        if (
            called is None
            or not days
            or len(set(days)) != len(days)
            or (0 in days and days != [0])
            or (days != [0] and not set(days) <= {d for d in called if d <= term.start.day})
        ):
            raise Conflict(REVIEW)
    else:
        if not isinstance(term, Termination) or req.worked_days is not None:
            raise Conflict(REVIEW)
        reason = codes[term.kind]
        if term.contract_term is not None:
            # Early end of the apprenticeship by the employer (CLT art. 479).
            reason = "03"
    if contract.end != term.start or term.start > today or req.reason != reason:
        raise Conflict(REVIEW)
    data = node(event, "infoDeslig")
    _value(
        data,
        dict(
            mtvDeslig=req.reason,
            dtDeslig=term.start.isoformat(),
            indPagtoAPI="S" if term.notice == "indemnified" else "N",
        ),
    )
    if term.notice == "indemnified":
        node(data, "dtProjFimAPI", receipt["result"]["details"]["Projeção"])
    node(data, "pensAlim", req.alimony)
    if req.alimony_percent is not None:
        node(
            data, "percAliment", f"{req.alimony_percent // 100}.{req.alimony_percent % 100:02d}"
        )
    if req.alimony_amount is not None:
        node(data, "vrAlim", f"{req.alimony_amount // 100}.{req.alimony_amount % 100:02d}")
    if intermittent:
        # {hrsTrab} only for classTrib 22 (S-1000), which the CNPJ issuer never is.
        for day in sorted(req.worked_days or []):
            node(node(data, "infoInterm"), "dia", str(day))


def _pay(
    issuer: Cnpj,
    store: Payroll,
    event: etree._Element,
    req: PayReview,
    contract: Contract,
    month: dict[str, Any],
    today: date,
) -> None:
    workers = month["result"]["workers"]
    lines = month["result"]["lines"]
    roster = store.latest()
    codes = [contract.code, *req.additional_contracts]
    expected = {c for c in lines if roster["contract", c][1]["worker"] == contract.worker}
    if (
        set(codes) != expected
        or len(codes) != len(expected)
        or contract.worker not in workers
        or req.ordinary_clt_101_single_contract != (len(codes) == 1)
        or not category_matches(contract.kind, req.category)
        or any(roster["contract", c][1]["kind"] != contract.kind for c in codes)
        # 13th salary and retroactive bases stay reviewed for 101 and 103 only.
        or (
            req.category in ("111", *NO_EXPOSURE)
            and isinstance(req, Earnings)
            and req.basis != "monthly"
        )
        # Without S-2300 a contribuinte individual has no {matricula}: one dmDev line.
        or (req.category in INDIVIDUAL and len(codes) != 1)
    ):
        raise Conflict(REVIEW)
    for c in codes:
        if store.conn.execute(
            "SELECT 1 FROM fm_dp_events WHERE contract=%s "
            "AND payload->>'person_digest' IS DISTINCT FROM %s",
            (c, digest([issuer.value, req.cpf])),
        ).fetchone():
            raise Conflict(STALE)
    amounts = workers[contract.worker]
    refs = req.deduction_rubrics
    due = {part for part in DEDUCTIONS if any(lines[c].get(part, 0) for c in codes)}
    owed = {part for part in OBLIGATIONS if amounts.get(part, 0)}
    if isinstance(req, Earnings) and req.basis != "monthly":
        if refs or due:
            raise Conflict(REVIEW)
    else:
        if set(refs) != due | owed or len({r.code for r in refs.values()}) != len(refs):
            raise Conflict(REVIEW)
        for part, ref in refs.items():
            revision, raw = roster.get(("rubric", ref.code), (0, None))
            if (
                not raw
                or revision != ref.revision
                or raw["nature"] not in NATURES[part]
                or raw["start"] > req.competence
                or (raw.get("end") and raw["end"] < req.competence)
            ):
                raise Conflict(REVIEW)
        benefit_total = 0
        for part in ("vt", "vr", "va"):
            value = sum(lines[c].get(part, 0) for c in codes)
            if value != amounts.get(part, 0):
                raise Conflict(REVIEW)
            benefit_total += value
        withheld = sum(amounts.get(k, 0) for k in ("alimony", "consigned", "union_due"))
        if amounts["net"] != (
            amounts["gross"]
            + amounts.get("family_allowance", 0)
            - amounts["inss"]
            - amounts["irrf"]
            - benefit_total
            - withheld
        ):
            raise Conflict(REVIEW)
        if isinstance(req, Earnings):
            other = {
                req.inss_rubric,
                req.irrf_rubric,
                *req.component_rubrics.values(),
                *(p["rubric"] for p in month["request"]["pay"] if p["contract"] in codes),
            }
            if any(ref.code in other for ref in refs.values()):
                raise Conflict(REVIEW)
    if isinstance(req, Payment):
        paid = month["request"]["wages_paid"]
        if (
            not paid
            or paid["evidence"] != req.settlement_evidence
            or req.paid_on > today
            or req.paid_on.replace(day=1).isoformat() != paid["month"]
            or req.paid_on < contract.start
        ):
            raise Conflict(REVIEW)
        beneficiary = node(event, "ideBenef")
        node(beneficiary, "cpfBenef", req.cpf)
        _value(
            node(beneficiary, "infoPgto"),
            dict(
                dtPgto=req.paid_on.isoformat(),
                tpPgto="1",
                perRef=req.competence[:7],
                ideDmDev=req.statement,
                vrLiq=_money(amounts["net"]),
            ),
        )
        return
    if not isinstance(req, Earnings):
        raise Conflict(REVIEW)
    if (req.exposure is None) != (req.category in NO_EXPOSURE):
        raise Conflict(REVIEW)
    individual = req.category in INDIVIDUAL
    extra = (req.birth, req.cbo, req.no_ret_registration)
    if any(x is None for x in extra) if individual else any(x is not None for x in extra):
        raise Conflict(REVIEW)
    who = node(event, "ideTrabalhador")
    node(who, "cpfTrab", req.cpf)
    if individual:
        name = roster["worker", contract.worker][1]["name"]
        if (
            req.birth is None
            or req.birth >= contract.start
            or not 2 <= len(name) <= 70
            or due
            or req.component_rubrics
        ):
            raise Conflict(REVIEW)
        complement = node(who, "infoComplem")
        _value(complement, dict(nmTrab=name, dtNascto=req.birth.isoformat()))
    if req.category == "111":
        _intermittent(store, who, req, codes)
    elif req.worked_days:
        raise Conflict(REVIEW)
    dm = node(event, "dmDev")
    _value(dm, dict(ideDmDev=req.statement, codCateg=req.category))

    def site_at(parent: etree._Element) -> etree._Element:
        site = node(parent, "ideEstabLot")
        _value(site, dict(tpInsc="1", nrInsc=issuer.value, codLotacao=req.lotation))
        return site

    if req.basis != "monthly":
        if len(codes) != 1 or req.component_rubrics or not req.credit_rubric:
            raise Conflict(REVIEW)
        if req.basis == "bonus":
            if req.instrument or req.agreement_date:
                raise Conflict(REVIEW)
            row = store.conn.execute(
                "SELECT payload FROM fm_dp_events WHERE event_key=%s", (req.event_key,)
            ).fetchone()
            if not row or row[0]["digest"] != req.receipt_sha256:
                raise Conflict(STALE)
            receipt = row[0]
            fact = receipt["facts"]["event"]
            if fact["kind"] not in ("first", "second") or fact["start"][:7] != req.competence[:7]:
                raise Conflict(REVIEW)
            value = receipt["result"]
            debit = value["deductions"]
            items = [
                (value["gross"], req.credit_rubric),
                (debit.get("Adiantamento 13º", 0), req.advance_rubric),
                (debit.get("INSS 13º", 0), req.inss_rubric),
                (debit.get("IRRF 13º", 0), req.irrf_rubric),
            ]
            if sum(x for x, _ in items[1:]) != value["withheld"]:
                raise Conflict(REVIEW)
            _items(site_at(node(dm, "infoPerApur")), contract.code, items, req, roster)
            return
        if (
            not req.instrument
            or not req.agreement_date
            or req.agreement_date > today
            or req.advance_rubric
        ):
            raise Conflict(REVIEW)
        row = store.conn.execute(
            "SELECT payload FROM fm_dp_collective WHERE instrument=%s", (req.instrument,)
        ).fetchone()
        if not row:
            raise Conflict(STALE)
        data = row[0]
        agreement = data["agreement"]
        if (
            not data["closed"]
            or agreement["settlement"] != req.competence
            or req.agreement_date.isoformat()[:7] > req.competence[:7]
            or data["digest"]
            != digest(
                [
                    store.scope.identity_material,
                    {k: v for k, v in data.items() if k not in ("digest", "closed")},
                ]
            )
            or any(r["contract"] == contract.code for r in data["events"])
        ):
            raise Conflict(REVIEW)
        adc = node(node(dm, "infoPerAnt"), "ideADC")
        _value(
            adc,
            dict(
                dtAcConv=req.agreement_date.isoformat(),
                tpAcConv="C" if agreement["kind"] == "cct" else "D",
                dsc=req.instrument,
                remunSuc="N",
            ),
        )
        count = 0
        for part in data["months"]:
            if contract.code not in part["lines"]:
                continue
            delta = part["workers"][contract.worker]
            if (
                part["competence"] >= req.competence
                or delta["gross"] != part["lines"][contract.code]["gross"]
                or delta["net"] != delta["gross"] - delta["inss"] - delta["irrf"]
            ):
                raise Conflict(REVIEW)
            period = node(adc, "idePeriodo")
            node(period, "perRef", part["competence"][:7])
            _items(
                site_at(period),
                contract.code,
                [
                    (delta["gross"], req.credit_rubric),
                    (delta["inss"], req.inss_rubric if delta["inss"] else None),
                    (delta["irrf"], req.irrf_rubric if delta["irrf"] else None),
                ],
                req,
                roster,
                prior=True,
            )
            count += 1
        if not count:
            raise Conflict(REVIEW)
        return
    if req.credit_rubric or req.advance_rubric or req.instrument or req.agreement_date:
        raise Conflict(REVIEW)
    nature = INDIVIDUAL_CATEGORIES.get(contract.kind, {}).get(req.category)
    site = site_at(node(dm, "infoPerApur"))
    seen = set()
    total = 0
    for key in codes:
        line = next(p for p in month["request"]["pay"] if p["contract"] == key)
        if nature is not None and (
            not line["fixed"] or roster.get(("rubric", line["rubric"]), (0, {}))[1].get(
                "nature"
            ) != nature
        ):
            raise Conflict(REVIEW)
        components = lines[key]
        entries = [(line["fixed"], line["rubric"])] if line["fixed"] else []
        for k, v in sorted(req.component_rubrics.items()):
            if components[k]:
                entries.append((components[k], v))
                seen.add(k)
        gross = sum(x for x, _ in entries) - components.get("absence", 0)
        for part, ref in sorted(refs.items()):
            amount = components.get(part, 0)
            if amount:
                entries.append((amount, ref.code))
        if gross != components["gross"]:
            raise Conflict(REVIEW)
        total += gross
        # The reviewer designates the primary registration for consolidated deductions.
        if key == contract.code:
            entries.extend([(amounts["inss"], req.inss_rubric), (amounts["irrf"], req.irrf_rubric)])
            entries.extend(
                (amounts[part], ref.code) for part, ref in sorted(refs.items()) if part in owed
            )
        _items(site, None if nature else key, entries, req, roster)
    if total != amounts["gross"] or seen != set(req.component_rubrics):
        raise Conflict(REVIEW)
    if req.cbo is not None:
        node(node(dm, "infoComplCont"), "codCBO", req.cbo)


def _items(
    site: etree._Element,
    registration: str | None,
    items: list[tuple[int, str | None]],
    req: Earnings,
    roster: Any,
    *,
    prior: bool = False,
) -> None:
    remun = node(site, "remunPerAnt" if prior else "remunPerApur")
    if registration is not None:
        node(remun, "matricula", registration)
    used = set()
    for amount, code in items:
        if not amount and not code:
            continue
        raw = roster.get(("rubric", code or ""), (0, None))[1]
        if (
            amount <= 0
            or not code
            or not raw
            or code in used
            or raw["start"] > req.competence
            or (raw.get("end") and raw["end"] < req.competence)
        ):
            raise Conflict(REVIEW)
        used.add(code)
        _value(
            node(remun, "itensRemun"),
            dict(
                codRubr=code,
                ideTabRubr=req.table,
                vrRubr=_money(amount),
                indApurIR=str(req.income_assessment),
            ),
        )

    if not used:
        raise Conflict(REVIEW)
    if req.exposure is not None:
        node(node(remun, "infoAgNocivo"), "grauExp", str(req.exposure))


def _intermittent(
    store: Payroll, parent: etree._Element, req: Earnings, codes: list[str]
) -> None:
    """Bind {infoInterm} to the convocation receipts (T25) of the competence."""
    days = req.worked_days
    if not days or len(set(days)) != len(days) or (0 in days and days != [0]):
        raise Conflict(REVIEW)
    called = _called(store, codes, req.competence[:7])
    if days != [0] and not set(days) <= called:
        raise Conflict(REVIEW)
    for day in sorted(days):
        node(node(parent, "infoInterm"), "dia", str(day))


def _called(store: Payroll, codes: list[str], month: str) -> set[int]:
    """Days of ``month`` covered by the T25 convocation receipts of ``codes``."""
    called: set[int] = set()
    for (row,) in store.conn.execute(
        "SELECT payload FROM fm_dp_events WHERE contract = ANY(%s) ORDER BY sequence_no",
        (codes,),
    ):
        fact = Event.model_validate(row["facts"]).event
        if not isinstance(fact, Convocation):
            continue
        current = fact.start
        while current <= fact.end:
            if current.isoformat()[:7] == month:
                called.add(current.day)
            current += timedelta(days=1)
    return called


def payroll_xml(
    store: Payroll, req: PayrollReview, issuer: Cnpj, now: datetime, profile: str
) -> tuple[bytes, str]:
    if (
        store.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or profile != req.profile_sha256
    ):
        raise Conflict(STALE)
    today = now.astimezone(ZoneInfo("America/Sao_Paulo")).date()
    period = None
    month: dict[str, Any] = {}
    review_facts = req.model_dump(mode="json")
    if isinstance(req, PayReview) and not req.deduction_rubrics:
        review_facts.pop("deduction_rubrics", None)
    # R1-FOLHA-041 fields stay out of the certified digests when unused.
    for key in (
        "birth", "cbo", "no_ret_registration", "worked_days", "alimony_percent", "alimony_amount"
    ):
        if review_facts.get(key, 0) is None:
            review_facts.pop(key)
    evidence: list[Any] = [profile, review_facts]
    if isinstance(req, Monthly):
        month = _month(store, req)
        period = req.competence[:7]
        if isinstance(req, Payment):
            period = req.paid_on.isoformat()[:7]
        evidence.append(month["digest"])
        # T27 already reconciles the T25 vacation/13th and T26 settlement chain.
        # Never add employer expenses to net pay or emit an inferred settlement.
        dependencies = sources(store, history(store))[req.competence]
        if dependencies["events"] or dependencies["agreements"]:
            current = report(store).get(req.competence)
            if not current or current["status"] != "current":
                raise Conflict("PROVISION_RECONCILE")
            evidence.extend([digest(dependencies), current["digest"]])

        if isinstance(req, PayReview) and req.deduction_rubrics:
            roster = store.latest()
            evidence.extend(
                roster.get(("rubric", ref.code)) for _, ref in sorted(req.deduction_rubrics.items())
            )
        if isinstance(req, Earnings):
            roster = store.latest()
            evidence.extend(
                roster.get(("rubric", r))
                for r in (
                    req.credit_rubric,
                    req.advance_rubric,
                    req.inss_rubric,
                    req.irrf_rubric,
                    *sorted(req.component_rubrics.values()),
                )
                if r
            )
    if isinstance(req, Closing):
        provision = report(store).get(req.competence)
        if provision and provision["status"] != "current":
            raise Conflict(STALE)
        evidence.append(provision)
        if period is None or period >= today.isoformat()[:7]:
            raise Conflict(REVIEW)
        settlements = sorted(
            (key, row["digest"])
            for key, row in history(store).items()
            if (row["request"].get("wages_paid") or {}).get("month") == req.competence
        )
        evidence.append(settlements)
        source = digest(["nfcore.esocial.payroll/1", evidence])
        root, event = preview_envelope(req.event, issuer, source, now, period)
        _value(
            node(event, "infoFech"),
            dict(
                evtRemun="S" if month["result"]["lines"] else "N",
                evtPgtos="S" if settlements else "N",
                evtComProd="N",
                evtContratAvNP="N",
                evtInfoComplPer="N",
                naoValid="N",
            ),
        )
    else:
        contract, worker, facts, receipt = _person(store, req, issuer)
        evidence.extend([contract.model_dump(mode="json"), worker.model_dump(mode="json")])
        if (
            isinstance(req, Earnings)
            and req.basis == "bonus"
            and receipt
            and receipt["facts"]["event"]["kind"] == "second"
        ):
            period = req.competence[:4]
        if isinstance(req, Change):
            previous = historical(store, contract.code, req.contract_revision - 1)
            if (
                previous.worker != contract.worker
                or previous.start != contract.start
                or previous.name == contract.name
            ):
                raise Conflict(STALE)
            evidence.append(previous.model_dump(mode="json"))
        source = digest(["nfcore.esocial.payroll/1", evidence])
        root, event = preview_envelope(req.event, issuer, source, now, period)
        if isinstance(req, PayReview):
            _pay(issuer, store, event, req, contract, month, today)
        else:
            called = None
            if (
                isinstance(req, Exit)
                and facts is not None
                and isinstance(facts.event, IntermittentTermination)
            ):
                called = _called(store, [contract.code], facts.event.start.isoformat()[:7])
            _personal(event, req, contract, worker, facts, receipt, today, called)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source


# R1-FOLHA-036: the same T25 receipt binding, reused for S-2298 (other kinds).
receipt_person = _person
month_close = _month
