"""R1-FOLHA-037: reviewed eSocial S-1.3 SST previews (S-2210, S-2220, S-2240).

The coded values (Tabelas 13, 14, 15, 16, 17, 24 and 27 of the eSocial and the
CID) are typed by the responsible SST professional. NFCore checks only what the
pinned official XSD documents: their formats and the conditional rules written
in the schema annotations. Whether a code exists in its table is checked by the
eSocial when the event is transmitted, which this stage never does. Previews are
bound to the active T23 contract, signed and validated in homologation only, and
never stored: they carry health data of the employee.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal

from lxml import etree
from pydantic import Field

from kordena_fiscal.application.esocial_dp_events import (
    EMPLOYEES,
    REVIEW,
    STALE,
    ZONE,
    Address,
    Digits14,
    Text,
    Uf,
    _active,
    _roster,
)
from kordena_fiscal.application.esocial_payroll import Personal
from kordena_fiscal.application.esocial_projection import preview_envelope
from kordena_fiscal.application.esocial_projection import preview_node as node
from kordena_fiscal.application.monthly_payroll import digest
from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.payroll_events import Day

CpfDigits = Annotated[str, Field(pattern=r"^[0-9]{11}$")]
Code9 = Annotated[str, Field(pattern=r"^[0-9]{9}$")]
Hour = Annotated[str, Field(pattern=r"^([01][0-9]|2[0-3])[0-5][0-9]$")]
Name = Annotated[str, Field(min_length=2, max_length=70, pattern=r"^\S[\S ]*$")]
Council = Annotated[str, Field(min_length=1, max_length=10, pattern=r"^\S[\S ]*$")]
Long = Annotated[str, Field(min_length=1, max_length=999, pattern=r"^\S[\S ]*$")]
Note = Annotated[str, Field(min_length=1, max_length=255, pattern=r"^\S[\S ]*$")]
Measure = Annotated[str, Field(pattern=r"^[0-9]{1,6}(\.[0-9]{1,4})?$")]
YesNo = Literal["S", "N"]

Short14 = Annotated[str, Field(min_length=1, max_length=14, pattern=r"^\S[\S ]*$")]
Short20 = Annotated[str, Field(min_length=1, max_length=20, pattern=r"^\S[\S ]*$")]
Short40 = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^\S[\S ]*$")]
Text200 = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^\S[\S ]*$")]

# Codes whose companion field the XSD annotations make mandatory (S-1.3 NT 08/2026).
NOTE_PROCEDURES = frozenset(
    "0583 0998 0999 1128 1230 1992 1993 1994 1995 1996 1997 1998 1999 9999".split()
)
ABSENT = "09.01.001"
DESCRIBED_AGENTS = frozenset(
    (
        "01.01.001 01.02.001 01.03.001 01.04.001 01.05.001 01.06.001 01.07.001 "
        "01.08.001 01.09.001 01.10.001 01.12.001 01.13.001 01.14.001 01.15.001 "
        "01.16.001 01.17.001 01.18.001 05.01.001"
    ).split()
)
TOLERANCE_AGENTS = frozenset(("01.18.001", "02.01.014"))
COURT_AGENT = "05.01.001"


class Exam(ContractModel):
    date: Day
    procedure: Annotated[str, Field(pattern=r"^[0-9]{4}$")]
    note: Long | None = None
    order: Literal["1", "2"] | None = None
    result: Literal["1", "2", "3", "4"] | None = None


class Coordinator(ContractModel):
    cpf: CpfDigits | None = None
    name: Name
    crm: Council
    uf: Uf


class Monitoring(Personal):
    """S-2220: occupational health exam (ASO) of an employee in Brazil."""

    event: Literal["S-2220"]
    exam_type: Literal["0", "1", "2", "3", "4", "9"]
    aso_date: Day
    aso_result: Literal["1", "2"] | None = None
    exams: list[Exam] = Field(min_length=1, max_length=99)
    doctor: Name
    doctor_crm: Council
    doctor_uf: Uf
    coordinator: Coordinator | None = None


class EpiChecks(ContractModel):
    protection: YesNo
    working: YesNo
    uninterrupted: YesNo
    valid_certificate: YesNo
    periodic_replacement: YesNo
    hygiene: YesNo


class Agent(ContractModel):
    code: Annotated[str, Field(pattern=r"^[0-9]{2}\.[0-9]{2}\.[0-9]{3}$")]
    description: Text | None = None
    assessment: Literal["1", "2"] | None = None
    intensity: Measure | None = None
    tolerance: Measure | None = None
    unit: Annotated[int, Field(ge=1, le=30)] | None = None
    technique: Short40 | None = None
    court_case: Annotated[str, Field(pattern=r"^([0-9]{17}|[0-9]{20}|[0-9]{21})$")] | None = None
    epc: Literal["0", "1", "2"] | None = None
    epc_effective: YesNo | None = None
    epi: Literal["0", "1", "2"] | None = None
    epi_effective: YesNo | None = None
    epi_evaluation: Note | None = None
    epi_checks: EpiChecks | None = None


class Responsible(ContractModel):
    cpf: CpfDigits
    council: Literal["1", "4", "9"] | None = None
    council_name: Short20 | None = None
    number: Short14 | None = None
    uf: Uf | None = None


class Exposure(Personal):
    """S-2240: working conditions at an establishment of the employer (localAmb 1)."""

    event: Literal["S-2240"]
    start: Day
    sector: Text
    establishment_cnpj: Digits14
    activities: Long
    agents: list[Agent] = Field(min_length=1, max_length=999)
    responsible: list[Responsible] = Field(min_length=1, max_length=99)
    note: Long | None = None


class Accident(Personal):
    """S-2210 CAT: initial (tpCat 1), reopening (2) and death (3).

    R1-FOLHA-058: a reopening or a death CAT that follows an earlier CAT carries
    the receipt of that CAT ({catOrigem/nrRecCatOrig}, XSD TS_nrRecibo). The
    receipt is the one the eSocial returned; it is never invented, and a death
    CAT without an earlier CAT goes without it (XSD, CONDICAO_GRUPO).
    """

    event: Literal["S-2210"]
    date: Day
    type: Literal["1", "2", "3"]
    hour: Hour | None = None
    hours_before: Annotated[str, Field(pattern=r"^[0-9]{2}[0-5][0-9]$")] | None = None
    death: bool
    death_date: Day | None = None
    police: YesNo
    situation: Code9
    initiative: Literal["1", "2", "3"]
    note: Long | None = None
    last_day: Day
    leave: YesNo
    place_type: Literal["1", "3", "4", "5", "6", "9"]
    place_description: Note | None = None
    address: Address
    place_cnpj: Digits14 | None = None
    body_part: Code9
    laterality: Literal["0", "1", "2", "3"]
    cause: Code9
    care_date: Day
    care_hour: Hour
    hospitalized: YesNo
    treatment_days: Annotated[int, Field(ge=0, le=9999)]
    away: YesNo
    injury: Code9
    injury_detail: Text200 | None = None
    diagnosis: Text | None = None
    cid: Annotated[str, Field(pattern=r"^[A-Z0-9]{3,4}$")]
    observation: Note | None = None
    issuer_name: Name
    issuer_council: Literal["1", "2", "3"]
    issuer_number: Short14
    issuer_uf: Uf | None = None
    cat_type: Literal["1", "2", "3"] = "1"
    original_receipt: Annotated[str, Field(pattern=r"^1\.[0-9]\.[0-9]{19}$")] | None = None


SstReview = Monitoring | Exposure | Accident
SST_REVIEWS = (Monitoring, Exposure, Accident)


def sst_sources(store: Payroll) -> list[dict[str, Any]]:
    """Active employee contracts for the SST previews; references only."""
    return _active(store, "sst", tuple(str(k) for k in EMPLOYEES), 1)


def _require(condition: bool) -> None:
    if not condition:
        raise Conflict(REVIEW)


def _check_monitoring(req: Monitoring, contract: Contract, today: date) -> None:
    _require(req.aso_date <= today)
    _require(req.exam_type == "0" or req.aso_date >= contract.start)
    for exam in req.exams:
        _require(exam.date <= req.aso_date)
        _require(exam.procedure != "0281" or exam.order is not None)
        _require(exam.procedure not in NOTE_PROCEDURES or exam.note is not None)
    if req.coordinator and req.coordinator.cpf:
        Cpf(req.coordinator.cpf)


def _check_exposure(req: Exposure, contract: Contract, issuer: Cnpj, today: date) -> None:
    _require(contract.start <= req.start <= today + timedelta(days=30))
    Cnpj(req.establishment_cnpj)
    _require(req.establishment_cnpj[:8] == issuer.value[:8])
    codes = [a.code for a in req.agents]
    _require(len(set(codes)) == len(codes))
    _require(ABSENT not in codes or codes == [ABSENT])
    for a in req.agents:
        absent = a.code == ABSENT
        quantitative = a.assessment == "1"
        _require(a.code not in DESCRIBED_AGENTS or a.description is not None)
        _require(not (absent and req.start >= date(2024, 4, 22) and a.description))
        _require(absent == (a.assessment is None))
        for value in (a.intensity, a.unit, a.technique):
            _require(quantitative == (value is not None))
        _require((quantitative and a.code in TOLERANCE_AGENTS) == (a.tolerance is not None))
        _require((a.code == COURT_AGENT) == (a.court_case is not None))
        _require(absent == (a.epc is None) and absent == (a.epi is None))
        _require((a.epc == "2") == (a.epc_effective is not None))
        _require((a.epi == "2") == (a.epi_effective is not None))
        _require((a.epi == "2") == (a.epi_evaluation is not None))
        _require((a.epi == "2") == (a.epi_checks is not None))
    exposed = codes != [ABSENT]
    for r in req.responsible:
        Cpf(r.cpf)
        if exposed:
            _require(r.council is not None and r.number is not None and r.uf is not None)
        _require((r.council == "9") == (r.council_name is not None))


def _check_accident(req: Accident, contract: Contract, issuer: Cnpj, today: date) -> None:
    _require(contract.start <= req.date <= today)
    typical = req.type == "1"
    commuting = req.type == "2"
    _require(not commuting or (req.hour is None and req.hours_before is None))
    _require(
        not (typical or (req.type == "3" and req.date >= date(2022, 1, 26))) or req.hour is not None
    )
    _require(
        not (typical or (req.type == "3" and req.date >= date(2022, 7, 20)))
        or req.hours_before is not None
    )
    _require(req.death == (req.death_date is not None))
    # XSD evtCAT: indCatObito S for tpCat 3 and N for tpCat 2; the catOrigem group is
    # mandatory for tpCat 2 and 3 (CONDICAO_GRUPO O) and absent for the initial CAT.
    _require(req.cat_type != "3" or req.death)
    _require(req.cat_type != "2" or not req.death)
    _require((req.cat_type == "1") == (req.original_receipt is None))
    _require(req.death_date is None or req.date <= req.death_date <= today)
    _require(not req.death or req.away == "N")
    _require(contract.start <= req.last_day <= today)
    _require(req.date <= req.care_date <= today)
    _require((req.issuer_council in ("1", "2")) == (req.issuer_uf is not None))
    own, third = req.place_type == "1", req.place_type == "3"
    _require(not (own or third) or req.place_cnpj is not None)
    if req.place_cnpj is not None:
        Cnpj(req.place_cnpj)
        same_root = req.place_cnpj[:8] == issuer.value[:8]
        _require(same_root if own else not (third and same_root))


def sst_xml(
    store: Payroll, req: SstReview, issuer: Cnpj, now: datetime, profile: str
) -> tuple[bytes, str]:
    if (
        store.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or profile != req.profile_sha256
    ):
        raise Conflict(STALE)
    today = now.astimezone(ZONE).date()
    contract, worker = _roster(store, req, sst_sources(store))
    if isinstance(req, Monitoring):
        _check_monitoring(req, contract, today)
    elif isinstance(req, Exposure):
        _check_exposure(req, contract, issuer, today)
    else:
        _check_accident(req, contract, issuer, today)
    evidence: list[Any] = [
        "nfcore.esocial.sst/1",
        profile,
        _review_facts(req),
        contract.model_dump(mode="json"),
        worker.model_dump(mode="json"),
    ]
    source = digest(evidence)
    root, event = preview_envelope(req.event, issuer, source, now)
    ident = node(event, "ideVinculo")
    node(ident, "cpfTrab", req.cpf)
    node(ident, "matricula", contract.code)
    if isinstance(req, Monitoring):
        _monitoring(event, req)
    elif isinstance(req, Exposure):
        _exposure(event, req)
    else:
        _accident(event, req)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source


def _review_facts(req: SstReview) -> dict[str, Any]:
    """Initial CATs keep the digest they had before tpCat 2/3 existed."""
    facts = req.model_dump(mode="json")
    if isinstance(req, Accident) and req.cat_type == "1":
        facts.pop("cat_type")
        facts.pop("original_receipt")
    return facts


def _fields(parent: etree._Element, *pairs: tuple[str, str | None]) -> None:
    for key, value in pairs:
        if value is not None:
            node(parent, key, value)


def _monitoring(event: etree._Element, req: Monitoring) -> None:
    exam = node(event, "exMedOcup")
    node(exam, "tpExameOcup", req.exam_type)
    aso = node(exam, "aso")
    _fields(aso, ("dtAso", req.aso_date.isoformat()), ("resAso", req.aso_result))
    for item in req.exams:
        row = node(aso, "exame")
        _fields(
            row,
            ("dtExm", item.date.isoformat()),
            ("procRealizado", item.procedure),
            ("obsProc", item.note),
            ("ordExame", item.order),
            ("indResult", item.result),
        )
    doctor = node(aso, "medico")
    _fields(doctor, ("nmMed", req.doctor), ("nrCRM", req.doctor_crm), ("ufCRM", req.doctor_uf))
    if req.coordinator:
        c = req.coordinator
        resp = node(exam, "respMonit")
        _fields(resp, ("cpfResp", c.cpf), ("nmResp", c.name), ("nrCRM", c.crm), ("ufCRM", c.uf))


def _exposure(event: etree._Element, req: Exposure) -> None:
    info = node(event, "infoExpRisco")
    node(info, "dtIniCondicao", req.start.isoformat())
    place = node(info, "infoAmb")
    _fields(
        place,
        ("localAmb", "1"),
        ("dscSetor", req.sector),
        ("tpInsc", "1"),
        ("nrInsc", req.establishment_cnpj),
    )
    node(node(info, "infoAtiv"), "dscAtivDes", req.activities)
    for a in req.agents:
        agent = node(info, "agNoc")
        _fields(
            agent,
            ("codAgNoc", a.code),
            ("dscAgNoc", a.description),
            ("tpAval", a.assessment),
            ("intConc", a.intensity),
            ("limTol", a.tolerance),
            ("unMed", None if a.unit is None else str(a.unit)),
            ("tecMedicao", a.technique),
            ("nrProcJud", a.court_case),
        )
        if a.epc is None or a.epi is None:
            continue
        protection = node(agent, "epcEpi")
        _fields(
            protection,
            ("utilizEPC", a.epc),
            ("eficEpc", a.epc_effective),
            ("utilizEPI", a.epi),
            ("eficEpi", a.epi_effective),
        )
        if a.epi_evaluation and a.epi_checks:
            node(node(protection, "epi"), "docAval", a.epi_evaluation)
            k = a.epi_checks
            _fields(
                node(protection, "epiCompl"),
                ("medProtecao", k.protection),
                ("condFuncto", k.working),
                ("usoInint", k.uninterrupted),
                ("przValid", k.valid_certificate),
                ("periodicTroca", k.periodic_replacement),
                ("higienizacao", k.hygiene),
            )
    for r in req.responsible:
        _fields(
            node(info, "respReg"),
            ("cpfResp", r.cpf),
            ("ideOC", r.council),
            ("dscOC", r.council_name),
            ("nrOC", r.number),
            ("ufOC", r.uf),
        )
    if req.note:
        node(node(info, "obs"), "obsCompl", req.note)


def _accident(event: etree._Element, req: Accident) -> None:
    cat = node(event, "cat")
    _fields(
        cat,
        ("dtAcid", req.date.isoformat()),
        ("tpAcid", req.type),
        ("hrAcid", req.hour),
        ("hrsTrabAntesAcid", req.hours_before),
        ("tpCat", req.cat_type),
        ("indCatObito", "S" if req.death else "N"),
        ("dtObito", req.death_date.isoformat() if req.death_date else None),
        ("indComunPolicia", req.police),
        ("codSitGeradora", req.situation),
        ("iniciatCAT", req.initiative),
        ("obsCAT", req.note),
        ("ultDiaTrab", req.last_day.isoformat()),
        ("houveAfast", req.leave),
    )
    place = node(cat, "localAcidente")
    a = req.address
    _fields(
        place,
        ("tpLocal", req.place_type),
        ("dscLocal", req.place_description),
        ("dscLograd", a.street),
        ("nrLograd", a.number),
        ("bairro", a.district),
        ("cep", a.cep),
        ("codMunic", a.city),
        ("uf", a.uf),
    )
    if req.place_cnpj:
        _fields(node(place, "ideLocalAcid"), ("tpInsc", "1"), ("nrInsc", req.place_cnpj))
    _fields(
        node(cat, "parteAtingida"),
        ("codParteAting", req.body_part),
        ("lateralidade", req.laterality),
    )
    node(node(cat, "agenteCausador"), "codAgntCausador", req.cause)
    care = node(cat, "atestado")
    _fields(
        care,
        ("dtAtendimento", req.care_date.isoformat()),
        ("hrAtendimento", req.care_hour),
        ("indInternacao", req.hospitalized),
        ("durTrat", str(req.treatment_days)),
        ("indAfast", req.away),
        ("dscLesao", req.injury),
        ("dscCompLesao", req.injury_detail),
        ("diagProvavel", req.diagnosis),
        ("codCID", req.cid),
        ("observacao", req.observation),
    )
    _fields(
        node(care, "emitente"),
        ("nmEmit", req.issuer_name),
        ("ideOC", req.issuer_council),
        ("nrOC", req.issuer_number),
        ("ufOC", req.issuer_uf),
    )
    if req.original_receipt is not None:
        node(node(cat, "catOrigem"), "nrRecCatOrig", req.original_receipt)
