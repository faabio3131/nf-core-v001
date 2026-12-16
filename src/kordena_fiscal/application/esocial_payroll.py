"""Scoped, reviewed CLT previews. No inferred payment date or personnel registry."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from lxml import etree
from pydantic import Field

from kordena_fiscal.application.collective_payroll import historical
from kordena_fiscal.application.esocial_projection import preview_envelope
from kordena_fiscal.application.esocial_projection import preview_node as node
from kordena_fiscal.application.monthly_payroll import Close, Month, digest, history, snapshot
from kordena_fiscal.application.payroll import Conflict, Contract, Ref, Worker
from kordena_fiscal.application.payroll_provisions import report
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.payroll_events import Day, Event, Termination

Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Code = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,29}$")]
STALE = "STALE_PAYROLL_REFERENCE"
REVIEW = "ESOCIAL_PAYROLL_REVIEW_REQUIRED"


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


class Admission(Personal):
    event: Literal["S-2200"]
    birth: Day
    sex: Literal["M", "F"]
    race: Literal[1, 2, 3, 4, 5]
    education: Annotated[str, Field(pattern=r"^(0[1-9]|1[012])$")]
    born_in_brazil_and_brazilian: Literal[True]
    union_cnpj: Annotated[str, Field(pattern=r"^[0-9]{14}$")]
    ordinary_urban_clt_101_rgps_first_admission: Literal[True]


class Change(Personal):
    event: Literal["S-2206"]
    effective: Day
    ordinary_clt_101_rgps: Literal[True]
    position: Annotated[str, Field(min_length=1, max_length=100)]
    cbo: Annotated[str, Field(pattern=r"^[0-9]{6}$")]


class Exit(Personal):
    event: Literal["S-2299"]
    reason: Literal["01", "02", "06", "07", "33"]


class Monthly(Review):
    competence: Month
    payroll_digest: Hash


class Closing(Monthly):
    event: Literal["S-1299"]
    no_other_periodic_events: Literal[True]


class PayReview(Personal, Monthly):
    statement: Code
    ordinary_clt_101_single_contract: Literal[True]


class Earnings(PayReview):
    event: Literal["S-1200"]
    lotation: Code
    table: Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,8}$")]
    income_assessment: Literal[0, 1]
    inss_rubric: Code | None = None
    irrf_rubric: Code | None = None


class Payment(PayReview):
    event: Literal["S-1210"]
    paid_on: Day
    settlement_evidence: Ref


PayrollReview = Admission | Change | Exit | Earnings | Payment | Closing


def personnel_sources(store: Payroll) -> list[dict[str, Any]]:
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Missing payroll partition")
    roster = store.latest()
    result = []
    for (row,) in store.conn.execute("SELECT payload FROM fm_dp_events ORDER BY sequence_no"):
        facts = Event.model_validate(row["facts"])
        revision, raw = roster.get(("contract", facts.contract), (0, None))
        worker, person = roster.get(("worker", facts.person.worker), (0, None))
        if raw and person and raw["worker"] == facts.person.worker and raw["kind"] == "clt":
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
    return result


def _person(
    store: Payroll, req: Personal, issuer: Cnpj
) -> tuple[Contract, Worker, Event, dict[str, Any]]:
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Missing payroll partition")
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
        or contract.kind is not EngagementKind.CLT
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
    facts: Event,
    receipt: dict[str, Any],
    today: date,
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
        link = node(event, "vinculo")
        _value(link, dict(matricula=contract.code, tpRegTrab="1", tpRegPrev="1", cadIni="N"))
        data = node(node(link, "infoRegimeTrab"), "infoCeletista")
        _value(
            data,
            dict(
                dtAdm=contract.start.isoformat(),
                tpAdmissao="1",
                indAdmissao="1",
                tpRegJor="1",
                natAtividade="1",
                cnpjSindCategProf=Cnpj(req.union_cnpj).value,
            ),
        )
        node(node(link, "infoContrato"), "codCateg", "101")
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
    term = facts.event
    if (
        not isinstance(term, Termination)
        or contract.end != term.start
        or term.start > today
        or req.reason
        != {
            "dismissal": "02",
            "cause": "01",
            "agreement": "33",
            "resignation": "07",
            "expiry": "06",
        }[term.kind]
    ):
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
    if [c for c in lines if roster["contract", c][1]["worker"] == contract.worker] != [
        contract.code
    ] or contract.worker not in workers:
        raise Conflict(REVIEW)
    amounts = workers[contract.worker]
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
    line = next(p for p in month["request"]["pay"] if p["contract"] == contract.code)
    if line["fixed"] != amounts["gross"]:
        raise Conflict(REVIEW)
    node(node(event, "ideTrabalhador"), "cpfTrab", req.cpf)
    dm = node(event, "dmDev")
    _value(dm, dict(ideDmDev=req.statement, codCateg="101"))
    site = node(node(dm, "infoPerApur"), "ideEstabLot")
    node(site, "tpInsc", "1")
    node(site, "nrInsc", issuer.value)
    node(site, "codLotacao", req.lotation)
    remun = node(site, "remunPerApur")
    node(remun, "matricula", contract.code)
    used = set()
    for key, code in (
        ("gross", line["rubric"]),
        ("inss", req.inss_rubric),
        ("irrf", req.irrf_rubric),
    ):
        if not amounts[key] and not code:
            continue
        raw = roster.get(("rubric", code or ""), (0, None))[1]
        if (
            not code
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
                vrRubr=_money(amounts[key]),
                indApurIR=str(req.income_assessment),
            ),
        )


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
    evidence: list[Any] = [profile, req.model_dump(mode="json")]
    if isinstance(req, Monthly):
        month = _month(store, req)
        period = req.competence[:7]
        if isinstance(req, Payment):
            period = req.paid_on.isoformat()[:7]
        evidence.append(month["digest"])
        if isinstance(req, Earnings):
            roster = store.latest()
            evidence.extend(
                roster.get(("rubric", r)) for r in (req.inss_rubric, req.irrf_rubric) if r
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
            _personal(event, req, contract, worker, facts, receipt, today)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source
