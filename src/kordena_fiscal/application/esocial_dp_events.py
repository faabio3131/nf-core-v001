"""R1-FOLHA-020: reviewed eSocial S-1.3 previews for the remaining DP events.

Every preview is bound to the scoped T23 roster revisions (or to the reviewed
employer profile for S-1005), validated against the hash-pinned official XSD
when signed, and never transmitted. Codes whose meaning is not evidenced by the
official XSD package (Tabelas do eSocial) are not inferred here.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from lxml import etree
from pydantic import Field

from kordena_fiscal.application.esocial_payroll import (
    CATEGORY,
    Personal,
    Review,
    personnel_sources,
    receipt_person,
)
from kordena_fiscal.application.esocial_projection import preview_envelope
from kordena_fiscal.application.esocial_projection import preview_node as node
from kordena_fiscal.application.monthly_payroll import digest, history
from kordena_fiscal.application.payroll import Conflict, Contract, Worker
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.payroll_events import (
    CessionStart,
    Day,
    Event,
    Reintegration,
    Termination,
    cession_periods,
)
from kordena_fiscal.tax.payroll_provisions import TERMINATIONS

STALE = "STALE_PAYROLL_REFERENCE"
REVIEW = "ESOCIAL_DP_REVIEW_REQUIRED"
Period = Annotated[str, Field(pattern=r"^20[2-9][0-9]-(0[1-9]|1[012])$")]
Digits14 = Annotated[str, Field(pattern=r"^[0-9]{14}$")]
Text = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^\S[\S ]*$")]
Uf = Literal[
    "AC",
    "AL",
    "AP",
    "AM",
    "BA",
    "CE",
    "DF",
    "ES",
    "GO",
    "MA",
    "MT",
    "MS",
    "MG",
    "PA",
    "PB",
    "PR",
    "PE",
    "PI",
    "RJ",
    "RN",
    "RS",
    "RO",
    "RR",
    "SC",
    "SP",
    "SE",
    "TO",
]
EMPLOYEES = (EngagementKind.CLT, EngagementKind.APPRENTICE, EngagementKind.INTERMITTENT)
ZONE = ZoneInfo("America/Sao_Paulo")


class Address(ContractModel):
    """Reviewed Brazilian address (S-2205/S-2300 {endereco/brasil})."""

    street: Text
    number: Annotated[str, Field(min_length=1, max_length=10, pattern=r"^\S[\S ]*$")]
    district: Annotated[str, Field(min_length=1, max_length=90, pattern=r"^\S[\S ]*$")]
    cep: Annotated[str, Field(pattern=r"^[0-9]{8}$")]
    city: Annotated[str, Field(pattern=r"^[0-9]{7}$")]
    uf: Uf


class PersonData(ContractModel):
    sex: Literal["M", "F"]
    race: Literal[1, 2, 3, 4, 5]
    education: Annotated[str, Field(pattern=r"^(0[1-9]|1[012])$")]
    born_in_brazil_and_brazilian: Literal[True]


class Prelim(Personal):
    """S-2190: preliminary registration of an employee before the S-2200."""

    event: Literal["S-2190"]
    birth: Day
    category: Literal["101", "103", "111"]


class InternStart(Personal, PersonData):
    """S-2300 for a 901 intern (Lei 11.788/2008), with {infoEstagiario}."""

    event: Literal["S-2300"]
    birth: Day
    address: Address
    mandatory: Literal["O", "N"]
    level: Literal["1", "2", "3", "4", "8"]
    expected_end: Day
    school_cnpj: Digits14
    agent_cnpj: Digits14 | None = None
    supervisor_cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")] | None = None


class InternEnd(Personal):
    """S-2399 for a 901 intern whose T23 contract carries its end date."""

    event: Literal["S-2399"]


class RegistryChange(Personal, PersonData):
    """S-2205: reviewed registry data after a T23 worker revision."""

    event: Literal["S-2205"]
    effective: Day
    address: Address


class EstablishmentReview(Review):
    """S-1005 for an establishment of the same CNPJ root as the employer."""

    event: Literal["S-1005"]
    valid_from: Period
    establishment_cnpj: Digits14
    cnae: Annotated[str, Field(pattern=r"^[0-9]{7}$")]
    fap: Annotated[str, Field(pattern=r"^[0-2]\.[0-9]{4}$")] | None = None


class Reopening(Review):
    """S-1298: reopens a past period closed by the reviewed T24 payroll.

    Monthly (``YYYY-MM``, indApuracao 1) or annual 13º (``YYYY``, indApuracao 2);
    bound to the closed T24 months of that period, never transmitted.
    """

    event: Literal["S-1298"]
    period: Annotated[str, Field(pattern=r"^20[2-9][0-9](-(0[1-9]|1[012]))?$")]


class Cession(Personal):
    """R1-FOLHA-036, S-2231: start or end of a CLT employee's cession.

    respRemun follows ``employer_keeps_paying``. R1-FOLHA-042: N (the cessionary
    pays) needs the T25 cession receipt with the same start, cessionary and payer,
    the fact that makes the monthly close (T24) stop paying the ceded days; its
    end needs the T25 end receipt on the same day. The end carries the reviewed
    start so that dtTermCessao >= dtIniCessao is checked without storing previews.
    """

    event: Literal["S-2231"]
    phase: Literal["start", "end"]
    start: Day
    end: Day | None = None
    cessionary_cnpj: Digits14 | None = None
    employer_keeps_paying: bool | None = None


class Reinstatement(Personal):
    """R1-FOLHA-036, S-2298: reinstatement bound to the T25 termination receipt.

    The T23 contract revision must already have removed the end date, so the
    monthly payroll includes the employee again. Types 3 to 6 are for public
    administration only and are refused.
    """

    event: Literal["S-2298"]
    type: Literal["1", "2", "9"]
    court_case: Annotated[str, Field(pattern=r"^[0-9]{20}$")] | None = None
    amnesty_law: Annotated[str, Field(pattern=r"^\w{5,13}$")] | None = None
    returned: Day
    effective: Day


class InternChange(Personal):
    """R1-FOLHA-036, S-2306: reviewed change of a 901 internship contract."""

    event: Literal["S-2306"]
    effective: Day
    mandatory: Literal["O", "N"]
    level: Literal["1", "2", "3", "4", "8"]
    expected_end: Day
    school_cnpj: Digits14
    agent_cnpj: Digits14 | None = None
    supervisor_cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")] | None = None


DpReview = (
    Prelim
    | InternStart
    | InternEnd
    | RegistryChange
    | EstablishmentReview
    | Reopening
    | Cession
    | Reinstatement
    | InternChange
)
DP_REVIEWS = (
    Prelim,
    InternStart,
    InternEnd,
    RegistryChange,
    EstablishmentReview,
    Reopening,
    Cession,
    Reinstatement,
    InternChange,
)


def tsv_end_sources(store: Payroll) -> list[dict[str, Any]]:
    """Intern contracts with an end date: references only, no CPF or names."""
    roster = store.latest()
    rows = []
    for (category, code), (cv, raw) in sorted(roster.items()):
        if category != "contract" or not raw or raw["kind"] != "intern" or not raw.get("end"):
            continue
        wv, person = roster.get(("worker", raw["worker"]), (0, None))
        if person:
            rows.append(
                dict(
                    event_key=code,
                    contract=code,
                    contract_revision=cv,
                    worker_revision=wv,
                    kind="tsv_end",
                    receipt_sha256=_bound(store, "tsv-end", cv, raw, wv, person),
                )
            )
    return rows


def registry_sources(store: Payroll) -> list[dict[str, Any]]:
    """Contracts whose worker record has a later T23 revision than its first."""
    roster = store.latest()
    rows = []
    for (category, code), (cv, raw) in sorted(roster.items()):
        if category != "contract" or not raw or raw["kind"] not in CATEGORY:
            continue
        wv, person = roster.get(("worker", raw["worker"]), (0, None))
        if person and wv >= 2:
            rows.append(
                dict(
                    event_key=code,
                    contract=code,
                    contract_revision=cv,
                    worker_revision=wv,
                    kind="registry",
                    receipt_sha256=_bound(store, "registry", cv, raw, wv, person),
                )
            )
    return rows


def _active(
    store: Payroll, purpose: str, kinds: tuple[str, ...], minimum: int
) -> list[dict[str, Any]]:
    roster = store.latest()
    rows = []
    for (category, code), (cv, raw) in sorted(roster.items()):
        if category != "contract" or not raw or raw["kind"] not in kinds or raw.get("end"):
            continue
        wv, person = roster.get(("worker", raw["worker"]), (0, None))
        if person and cv >= minimum:
            rows.append(
                dict(
                    event_key=code,
                    contract=code,
                    contract_revision=cv,
                    worker_revision=wv,
                    kind=purpose,
                    receipt_sha256=_bound(store, purpose, cv, raw, wv, person),
                )
            )
    return rows


def _t25_cession(
    store: Payroll, contract: str, start: date
) -> tuple[CessionStart, date | None, str] | None:
    """R1-FOLHA-042: the T25 cession that starts on ``start``, its last day and receipt."""
    rows = store.conn.execute(
        "SELECT payload FROM fm_dp_events WHERE contract=%s "
        "AND payload->'facts'->'event'->>'kind' IN ('cession','cession_end') "
        "ORDER BY sequence_no",
        (contract,),
    ).fetchall()
    events = [Event.model_validate(row["facts"]).event for (row,) in rows]
    digests = [row["digest"] for (row,) in rows if row["facts"]["event"]["kind"] == "cession"]
    for (opened, last), receipt in zip(cession_periods(events), digests, strict=True):
        if opened.start == start:
            return opened, last, receipt
    return None


def cession_sources(store: Payroll) -> list[dict[str, Any]]:
    """R1-FOLHA-036: active employee contracts (no end date), references only."""
    return _active(store, "cession", tuple(str(k) for k in EMPLOYEES), 1)


def intern_change_sources(store: Payroll) -> list[dict[str, Any]]:
    """R1-FOLHA-036: active intern contracts with a later T23 contract revision."""
    return _active(store, "intern_change", (str(EngagementKind.INTERN),), 2)


def reinstatement_sources(store: Payroll) -> list[dict[str, Any]]:
    """R1-FOLHA-036: last T25 receipt is a termination and the contract has no end.

    R1-FOLHA-043: a T25 reinstatement receipt reopens the contract and leaves the
    termination as the last personnel source, so S-2298 refers to it.
    """
    last: dict[str, dict[str, Any]] = {}
    reverted: dict[str, dict[str, Any]] = {}
    for row in personnel_sources(store, tuple(str(k) for k in EMPLOYEES)):
        code = row["contract"]
        if row["kind"] == "reinstatement":
            # Later events of the reopened contract do not hide the reverted termination.
            if code in last and last[code]["kind"] in TERMINATIONS:
                reverted[code] = last[code]
            continue
        if row["kind"] != "admission":
            last[code] = row
            if row["kind"] in TERMINATIONS:
                reverted.pop(code, None)
    roster = store.latest()
    out = []
    for code, row in sorted(last.items()):
        if roster["contract", code][1].get("end"):
            continue
        source = row if row["kind"] in TERMINATIONS else reverted.get(code)
        if source is not None:
            out.append(dict(source, kind="reinstatement"))
    return out


def _bound(store: Payroll, purpose: str, cv: int, raw: Any, wv: int, person: Any) -> str:
    return digest([f"nfcore.dp.{purpose}/1", store.scope.identity_material, cv, raw, wv, person])


def _roster(
    store: Payroll, req: Personal, sources: list[dict[str, Any]]
) -> tuple[Contract, Worker]:
    Cpf(req.cpf)
    for source in sources:
        if (
            source["event_key"] == req.event_key
            and source["receipt_sha256"] == req.receipt_sha256
            and source["contract_revision"] == req.contract_revision
            and source["worker_revision"] == req.worker_revision
        ):
            roster = store.latest()
            contract = Contract.model_validate(roster["contract", req.event_key][1])
            worker = Worker.model_validate(roster["worker", contract.worker][1])
            if len(contract.code) > 30 or len(worker.name) > 70:
                raise Conflict(REVIEW)
            return contract, worker
    raise Conflict(STALE)


def _admission(
    store: Payroll, req: Personal, kinds: tuple[EngagementKind, ...]
) -> tuple[Contract, Worker]:
    sources = [
        s
        for s in personnel_sources(store, tuple(str(k) for k in kinds))
        if s["kind"] == "admission"
    ]
    contract, worker = _roster(store, req, sources)
    if store.conn.execute(
        "SELECT 1 FROM fm_dp_events WHERE contract=%s", (contract.code,)
    ).fetchone():
        raise Conflict(STALE)
    return contract, worker


def _person(parent: etree._Element, req: PersonData, worker: Worker) -> None:
    for key, value in (
        ("nmTrab", worker.name),
        ("sexo", req.sex),
        ("racaCor", str(req.race)),
        ("grauInstr", req.education),
    ):
        node(parent, key, value)


def _address(parent: etree._Element, address: Address) -> None:
    local = node(node(parent, "endereco"), "brasil")
    for key, value in (
        ("dscLograd", address.street),
        ("nrLograd", address.number),
        ("bairro", address.district),
        ("cep", address.cep),
        ("codMunic", address.city),
        ("uf", address.uf),
    ):
        node(local, key, value)


def dp_xml(
    store: Payroll, req: DpReview, issuer: Cnpj, now: datetime, profile: str
) -> tuple[bytes, str]:
    if (
        store.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or profile != req.profile_sha256
    ):
        raise Conflict(STALE)
    today = now.astimezone(ZONE).date()
    evidence: list[Any] = ["nfcore.esocial.dp/1", profile, req.model_dump(mode="json")]
    if isinstance(req, EstablishmentReview):
        if req.establishment_cnpj[:8] != issuer.value[:8]:
            raise Conflict(REVIEW)
        Cnpj(req.establishment_cnpj)
        root, event = preview_envelope(req.event, issuer, digest(evidence), now)
        inclusion = node(node(event, "infoEstab"), "inclusao")
        ident = node(inclusion, "ideEstab")
        for key, value in (
            ("tpInsc", "1"),
            ("nrInsc", req.establishment_cnpj),
            ("iniValid", req.valid_from),
        ):
            node(ident, key, value)
        data = node(inclusion, "dadosEstab")
        node(data, "cnaePrep", req.cnae)
        if req.fap is not None:
            if not "0.5000" <= req.fap <= "2.0000":
                raise Conflict(REVIEW)
            node(node(data, "aliqGilrat"), "fap", req.fap)
        return etree.tostring(root, encoding="utf-8", xml_declaration=True), digest(evidence)
    if isinstance(req, Reopening):
        closed = sorted(
            (month, row["digest"])
            for month, row in history(store).items()
            if month.startswith(req.period)
        )
        if not closed or req.period >= today.isoformat()[: len(req.period)]:
            raise Conflict(REVIEW)
        evidence.append(closed)
        root, event = preview_envelope(req.event, issuer, digest(evidence), now, req.period)
        return etree.tostring(root, encoding="utf-8", xml_declaration=True), digest(evidence)
    if isinstance(req, Prelim):
        contract, worker = _admission(store, req, EMPLOYEES)
        if CATEGORY[contract.kind] != req.category or req.birth >= contract.start:
            raise Conflict(REVIEW)
    elif isinstance(req, InternStart):
        contract, worker = _admission(store, req, (EngagementKind.INTERN,))
        if (
            req.birth >= contract.start
            or req.expected_end <= contract.start
            or contract.start > today
            or (contract.end is not None and req.expected_end > contract.end)
        ):
            raise Conflict(REVIEW)
        Cnpj(req.school_cnpj)
        if req.agent_cnpj:
            Cnpj(req.agent_cnpj)
        if req.supervisor_cpf:
            Cpf(req.supervisor_cpf)
    elif isinstance(req, InternEnd):
        contract, worker = _roster(store, req, tsv_end_sources(store))
        if contract.end is None or contract.end > today:
            raise Conflict(REVIEW)
    elif isinstance(req, Cession):
        contract, worker = _roster(store, req, cession_sources(store))
        starting = req.phase == "start"
        if (
            not contract.start <= req.start <= today
            or starting != (req.end is None)
            or starting != (req.cessionary_cnpj is not None)
            or starting != (req.employer_keeps_paying is not None)
            or (req.end is not None and not req.start <= req.end <= today)
        ):
            raise Conflict(REVIEW)
        if req.cessionary_cnpj is not None:
            Cnpj(req.cessionary_cnpj)
            # Different from the employer and from its S-1005 establishments.
            if req.cessionary_cnpj[:8] == issuer.value[:8]:
                raise Conflict(REVIEW)
        recorded = _t25_cession(store, contract.code, req.start)
        if recorded is not None:
            opened, last, receipt = recorded
            if (
                (starting and opened.cessionary_cnpj != req.cessionary_cnpj)
                or (starting and req.employer_keeps_paying != (opened.payer == "employer"))
                or (not starting and opened.payer == "cessionary" and last != req.end)
            ):
                raise Conflict(REVIEW)
            evidence.append(["cession", receipt])
        elif req.employer_keeps_paying is False:
            # R1-FOLHA-042: without the T25 receipt only S (employer pays) is reviewed.
            raise Conflict(REVIEW)
    elif isinstance(req, Reinstatement):
        if not any(
            s["event_key"] == req.event_key
            and s["receipt_sha256"] == req.receipt_sha256
            for s in reinstatement_sources(store)
        ):
            raise Conflict(STALE)
        contract, worker, facts, _ = receipt_person(store, req, issuer, EMPLOYEES)
        term = facts.event if facts else None
        if (
            not isinstance(term, Termination)
            or contract.end is not None
            or not term.start < req.effective <= req.returned <= today + timedelta(days=30)
            or (req.type == "1") != (req.court_case is not None)
            or (req.type == "2") != (req.amnesty_law is not None)
        ):
            raise Conflict(REVIEW)
        back = _reintegration(store, contract.code)
        if back is not None and (
            back.termination != req.event_key
            or (back.type, back.court_case, back.amnesty_law) != (
                req.type,
                req.court_case,
                req.amnesty_law,
            )
            or (back.start, back.effective) != (req.returned, req.effective)
        ):
            # R1-FOLHA-043: S-2298 repeats the reinstatement recorded in T25.
            raise Conflict(REVIEW)
        evidence.append(["termination", term.start.isoformat(), term.kind])
    elif isinstance(req, InternChange):
        contract, worker = _roster(store, req, intern_change_sources(store))
        if (
            not contract.start <= req.effective <= today
            or req.expected_end <= req.effective
            or (contract.end is not None and req.expected_end > contract.end)
        ):
            raise Conflict(REVIEW)
        Cnpj(req.school_cnpj)
        if req.agent_cnpj:
            Cnpj(req.agent_cnpj)
        if req.supervisor_cpf:
            Cpf(req.supervisor_cpf)
    else:
        contract, worker = _roster(store, req, registry_sources(store))
        if not contract.start <= req.effective <= today:
            raise Conflict(REVIEW)
    evidence.extend([contract.model_dump(mode="json"), worker.model_dump(mode="json")])
    source = digest(evidence)
    root, event = preview_envelope(req.event, issuer, source, now)
    _body(event, req, contract, worker)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source


def _body(event: etree._Element, req: DpReview, contract: Contract, worker: Worker) -> None:
    if isinstance(req, Prelim):
        info = node(event, "infoRegPrelim")
        for key, value in (
            ("cpfTrab", req.cpf),
            ("dtNascto", req.birth.isoformat()),
            ("dtAdm", contract.start.isoformat()),
            ("matricula", contract.code),
            ("codCateg", req.category),
            ("natAtividade", "1"),
        ):
            node(info, key, value)
        return
    if isinstance(req, InternStart):
        person = node(event, "trabalhador")
        node(person, "cpfTrab", req.cpf)
        _person(person, req, worker)
        birth = node(person, "nascimento")
        for key, value in (
            ("dtNascto", req.birth.isoformat()),
            ("paisNascto", "105"),
            ("paisNac", "105"),
        ):
            node(birth, key, value)
        _address(person, req.address)
        info = node(event, "infoTSVInicio")
        for key, value in (
            ("cadIni", "N"),
            ("matricula", contract.code),
            ("codCateg", "901"),
            ("dtInicio", contract.start.isoformat()),
        ):
            node(info, key, value)
        intern = node(node(info, "infoComplementares"), "infoEstagiario")
        node(intern, "natEstagio", req.mandatory)
        _intern(intern, req)
        return
    if isinstance(req, InternChange):
        ident = node(event, "ideTrabSemVinculo")
        node(ident, "cpfTrab", req.cpf)
        node(ident, "matricula", contract.code)
        change = node(event, "infoTSVAlteracao")
        node(change, "dtAlteracao", req.effective.isoformat())
        intern = node(node(change, "infoComplementares"), "infoEstagiario")
        node(intern, "natEstagio", req.mandatory)
        _intern(intern, req)
        return
    if isinstance(req, Cession):
        ident = node(event, "ideVinculo")
        node(ident, "cpfTrab", req.cpf)
        node(ident, "matricula", contract.code)
        info = node(event, "infoCessao")
        if req.end is not None:
            node(node(info, "fimCessao"), "dtTermCessao", req.end.isoformat())
            return
        start = node(info, "iniCessao")
        node(start, "dtIniCessao", req.start.isoformat())
        node(start, "cnpjCess", req.cessionary_cnpj or "")
        node(start, "respRemun", "S" if req.employer_keeps_paying else "N")
        return
    if isinstance(req, Reinstatement):
        ident = node(event, "ideVinculo")
        node(ident, "cpfTrab", req.cpf)
        node(ident, "matricula", contract.code)
        info = node(event, "infoReintegr")
        node(info, "tpReint", req.type)
        if req.court_case:
            node(info, "nrProcJud", req.court_case)
        if req.amnesty_law:
            node(info, "nrLeiAnistia", req.amnesty_law)
        node(info, "dtEfetRetorno", req.returned.isoformat())
        node(info, "dtEfeito", req.effective.isoformat())
        return
    if isinstance(req, InternEnd):
        ident = node(event, "ideTrabSemVinculo")
        node(ident, "cpfTrab", req.cpf)
        node(ident, "matricula", contract.code)
        node(node(event, "infoTSVTermino"), "dtTerm", _end(contract).isoformat())
        return
    if not isinstance(req, RegistryChange):
        raise Conflict(REVIEW)
    node(node(event, "ideTrabalhador"), "cpfTrab", req.cpf)
    change = node(event, "alteracao")
    node(change, "dtAlteracao", req.effective.isoformat())
    data = node(change, "dadosTrabalhador")
    _person(data, req, worker)
    node(data, "paisNac", "105")
    _address(data, req.address)


def _intern(intern: etree._Element, req: InternStart | InternChange) -> None:
    node(intern, "nivEstagio", req.level)
    node(intern, "dtPrevTerm", req.expected_end.isoformat())
    school = node(intern, "instEnsino")
    node(school, "cnpjInstEnsino", req.school_cnpj)
    if req.agent_cnpj:
        node(node(intern, "ageIntegracao"), "cnpjAgntInteg", req.agent_cnpj)
    if req.supervisor_cpf:
        node(node(intern, "supervisorEstagio"), "cpfSupervisor", req.supervisor_cpf)


def _end(contract: Contract) -> date:
    if contract.end is None:
        raise Conflict(REVIEW)
    return contract.end


def _reintegration(store: Payroll, contract: str) -> Reintegration | None:
    """R1-FOLHA-043: last T25 reinstatement of the contract, when there is one."""
    row = store.conn.execute(
        "SELECT payload FROM fm_dp_events WHERE contract=%s "
        "AND payload->'facts'->'event'->>'kind'='reinstatement' "
        "ORDER BY sequence_no DESC LIMIT 1",
        (contract,),
    ).fetchone()
    if not row:
        return None
    e = Event.model_validate(row[0]["facts"]).event
    return e if isinstance(e, Reintegration) else None

