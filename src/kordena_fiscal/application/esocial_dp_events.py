"""R1-FOLHA-020: reviewed eSocial S-1.3 previews for the remaining DP events.

Every preview is bound to the scoped T23 roster revisions (or to the reviewed
employer profile for S-1005), validated against the hash-pinned official XSD
when signed, and never transmitted. Codes whose meaning is not evidenced by the
official XSD package (Tabelas do eSocial) are not inferred here.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from lxml import etree
from pydantic import Field

from kordena_fiscal.application.esocial_payroll import (
    CATEGORY,
    Personal,
    Review,
    personnel_sources,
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
from kordena_fiscal.tax.payroll_events import Day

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


DpReview = Prelim | InternStart | InternEnd | RegistryChange | EstablishmentReview | Reopening
DP_REVIEWS = (Prelim, InternStart, InternEnd, RegistryChange, EstablishmentReview, Reopening)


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
        node(intern, "nivEstagio", req.level)
        node(intern, "dtPrevTerm", req.expected_end.isoformat())
        school = node(intern, "instEnsino")
        node(school, "cnpjInstEnsino", req.school_cnpj)
        if req.agent_cnpj:
            node(node(intern, "ageIntegracao"), "cnpjAgntInteg", req.agent_cnpj)
        if req.supervisor_cpf:
            node(node(intern, "supervisorEstagio"), "cpfSupervisor", req.supervisor_cpf)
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


def _end(contract: Contract) -> date:
    if contract.end is None:
        raise Conflict(REVIEW)
    return contract.end
