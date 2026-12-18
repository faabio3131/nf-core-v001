"""T28 source-bound eSocial previews for ordinary private companies only."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from lxml import etree
from pydantic import Field, TypeAdapter

from kordena_fiscal.application.collective_payroll import historical
from kordena_fiscal.application.esocial_dp_events import DP_REVIEWS, DpReview, dp_xml
from kordena_fiscal.application.esocial_payroll import PayrollReview, Review, payroll_xml
from kordena_fiscal.application.esocial_projection import preview_envelope, preview_node
from kordena_fiscal.application.esocial_sst_events import SST_REVIEWS, SstReview, sst_xml
from kordena_fiscal.application.monthly_payroll import digest
from kordena_fiscal.application.payroll import Conflict, Ref
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.signing.esocial_xmldsig import sign_esocial_sandbox_xml
from kordena_fiscal.tax.payroll_events import (
    Absence,
    Day,
    Event,
    Leave,
    Vacation,
    paternity_days,
)
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault
from kordena_fiscal.xml.esocial_schema import EsocialSandboxSchemas

Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]

# R1-FOLHA-040: Tabela 18 (Motivos de Afastamento), Anexo I dos leiautes S-1.3,
# versão consolidada até a NT 08/2026, página oficial gov.br/esocial "Tabelas"
# (texto fornecido pelo proprietário em 17/12/2026, SHA-256 f425f150...136a).
# code -> (início, término) da vigência do código; None = sem término.
TABLE_18: dict[str, tuple[date, date | None]] = {
    "17": (date(2021, 7, 19), None),  # Licença-maternidade
    "18": (date(2018, 1, 1), None),  # Prorrogação por 60 dias, Lei 11.770/2008 (Empresa Cidadã)
    "19": (date(2014, 1, 1), None),  # Aborto não criminoso
    "20": (date(2014, 1, 1), None),  # Licença-maternidade por adoção ou guarda judicial
    "21": (date(2014, 1, 1), None),  # Licença não remunerada (observação obrigatória no XSD)
    "46": (date(2027, 1, 1), None),  # Licença-paternidade (Lei 15.371/2026)
    "47": (date(2027, 1, 1), None),  # Prorrogação da licença-paternidade (Empresa Cidadã)
    "48": (date(2027, 1, 1), None),  # Paternidade: responsável sobrevivente ou adoção/guarda
    "49": (date(2027, 1, 1), None),  # Paternidade: antecipação/prorrogação por atestado
    "50": (date(2027, 1, 1), None),  # Paternidade: prorrogação de 1/3 (deficiência, art. 12)
    "51": (date(2027, 1, 1), None),  # Equiparação: ausência materna no registro civil
    "52": (date(2027, 1, 1), None),  # Equiparação: adoção ou guarda apenas pelo pai
}
# R1-FOLHA-033: o código 20 tem três descrições na Tabela 18; o código é o mesmo e a
# descrição de 01/01/2027 passa a "responsável parental sobrevivente ou decorrente de
# adoção ou de guarda judicial de criança ou adolescente".
TABLE_18_DESCRIPTIONS = {
    "20": (
        (date(2014, 1, 1), "adoção ou guarda judicial de criança, inclusive cônjuge sobrevivente"),
        (date(2021, 7, 19), "cônjuge sobrevivente ou adoção ou guarda judicial de criança"),
        (date(2027, 1, 1), "responsável parental sobrevivente ou adoção ou guarda judicial"),
    )
}
ABSENCE_CODES = {
    "maternity": ("17", "18"),
    "adoption": ("20", "18"),
    "miscarriage": ("19",),
    "unpaid": ("21",),
    "paternity": ("46", "47", "48"),
    "paternity_inss": ("46", "48"),
    "paternity_equivalent": ("51", "52"),
}
# Licença-paternidade: sem código na Tabela 18 até 31/12/2026 (a data recusa 46 a 52).
# R1-FOLHA-048: 48 serve à paternidade por adoção ou guarda com o período legal; o
# responsável sobrevivente (período remanescente, art. 71-B), 49 (atestado médico) e
# 50 (1/3 por deficiência, arredondamento não regulamentado) não têm período que o
# motor possa determinar: ficam na Tabela 18 e são recusados para revisão.
EXTENSIONS = {"18": "17", "47": "46"}
LEGAL_DAYS = {"maternity": 120, "adoption": 120}
MATERNITY_DAYS = 120
Period = Annotated[str, Field(pattern=r"^20[2-9][0-9]-(0[1-9]|1[012])$")]
Classification = Literal["01", "02", "03", "99"]
Employer = tuple[str, str, str]
ZONE = ZoneInfo("America/Sao_Paulo")


class EmployerReview(Review):
    event: Literal["S-1000"]
    valid_from: Period
    classification: Classification
    non_cooperative_private_company: Literal[True]
    construction: Literal[0, 1]
    payroll_relief: Literal[0, 1]
    small_business: bool
    electronic_registry: Literal[0, 1] | None = None


class LotationReview(Review):
    event: Literal["S-1020"]
    valid_from: Period
    classification: Classification
    lotation: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,29}$")]
    fpas: Annotated[str, Field(pattern=r"^[0-9]{3}$")]
    third_parties: Annotated[str, Field(pattern=r"^[0-9]{4}$")]
    ordinary_establishment_without_suspension: Literal[True]


class LeaveReview(Review):
    event: Literal["S-2230"]
    event_key: Ref
    receipt_sha256: Hash
    cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")]
    reason: Literal[
        "01", "03", "15", "17", "18", "19", "20", "21", "46", "47", "48", "49", "50", "51", "52"
    ]
    last_day: Day | None = None
    return_evidence: Ref | None = None
    # S-2230 {observacao}: obrigatória para o código 21 (XSD), nunca para os demais.
    note: Annotated[str, Field(min_length=3, max_length=255, pattern=r"^[^<>&]*$")] | None = None


ReviewedEvent = Annotated[
    EmployerReview | LotationReview | LeaveReview | PayrollReview | DpReview | SstReview,
    Field(discriminator="event"),
]
REVIEW_ADAPTER: TypeAdapter[ReviewedEvent] = TypeAdapter(ReviewedEvent)


def profile_reference(store: Payroll, employer: Employer) -> str:
    return digest(["nfcore.esocial.profile/1", store.scope.identity_material, employer])


def leave_sources(store: Payroll) -> list[dict[str, str]]:
    """References to issued T25 facts, without CPF, names or medical details."""
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Missing payroll event partition")
    rows: list[dict[str, str]] = []
    for (receipt,) in store.conn.execute("SELECT payload FROM fm_dp_events ORDER BY sequence_no"):
        facts = Event.model_validate(receipt["facts"])
        if isinstance(facts.event, (Vacation, Leave, Absence)):
            rows.append({
                "key": receipt["key"], "digest": receipt["digest"],
                "contract": facts.contract, "start": facts.event.start.isoformat(),
                "kind": facts.event.kind,
            })
    return rows


def _employer(event: etree._Element, request: EmployerReview) -> None:
    if (
        (request.payroll_relief and request.classification not in ("02", "03", "99"))
        or (request.valid_from >= "2026-02" and request.electronic_registry is not None)
        or (request.valid_from < "2026-02" and request.electronic_registry is None)
    ):
        raise Conflict("ESOCIAL_EMPLOYER_REVIEW_REQUIRED")
    node = preview_node
    inclusion = node(node(event, "infoEmpregador"), "inclusao")
    node(node(inclusion, "idePeriodo"), "iniValid", request.valid_from)
    data = node(inclusion, "infoCadastro")
    for key, value in (
        ("classTrib", request.classification), ("indCoop", "0"),
        ("indConstr", str(request.construction)), ("indDesFolha", str(request.payroll_relief)),
    ):
        node(data, key, value)
    if request.small_business:
        node(data, "indPorte", "S")
    if request.electronic_registry is not None:
        node(data, "indOptRegEletron", str(request.electronic_registry))


def _lotation(event: etree._Element, request: LotationReview) -> None:
    if (
        "esocial" in request.lotation[:7].casefold()
        or (request.classification in ("01", "02", "03") and request.third_parties != "0000")
    ):
        raise Conflict("ESOCIAL_LOTATION_REVIEW_REQUIRED")
    node = preview_node
    inclusion = node(node(event, "infoLotacao"), "inclusao")
    ident = node(inclusion, "ideLotacao")
    node(ident, "codLotacao", request.lotation)
    node(ident, "iniValid", request.valid_from)
    data = node(inclusion, "dadosLotacao")
    node(data, "tpLotacao", "01")
    fpas = node(data, "fpasLotacao")
    node(fpas, "fpas", request.fpas)
    node(fpas, "codTercs", request.third_parties)


def _absence_period(leave: Absence, reason: str) -> tuple[date, int]:
    """Período do afastamento informado no S-2230 para uma licença do R1-FOLHA-012."""
    if leave.kind not in ABSENCE_CODES:
        raise Conflict("ESOCIAL_LEAVE_CODE_UNAVAILABLE")
    extension = reason in EXTENSIONS
    if reason not in ABSENCE_CODES[leave.kind] or (extension and leave.extension is None):
        raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
    if leave.kind in ("maternity", "adoption", "paternity"):
        # XSD regra b: a prorrogação (18 ou 47) começa depois de encerrado o afastamento
        # legal (17, 20, 46 ou 48), num S-2230 separado.
        legal = LEGAL_DAYS.get(leave.kind) or paternity_days(leave.start)[0]
        if not extension:
            return leave.start, legal
        return leave.start + timedelta(days=legal), leave.days - legal
    return leave.start, leave.days


def _leave_facts(
    store: Payroll, request: LeaveReview, issuer: Cnpj, now: datetime,
) -> tuple[Event, str | None, str, date, int]:
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("Missing payroll event partition")
    row = store.conn.execute(
        "SELECT payload FROM fm_dp_events WHERE event_key=%s", (request.event_key,)
    ).fetchone()
    if not row:
        raise Conflict("STALE_PAYROLL_REFERENCE")
    receipt = row[0]
    proof: str = receipt["digest"]
    if (
        proof != request.receipt_sha256
        or proof != digest([
            "nfcore.dp.events/1", store.scope.identity_material,
            {k: v for k, v in receipt.items() if k != "digest"},
        ])
        or receipt["person_digest"] != digest([issuer.value, Cpf(request.cpf).value])
    ):
        raise Conflict("STALE_PAYROLL_REFERENCE")
    facts = Event.model_validate(receipt["facts"])
    contract = historical(store, facts.contract, facts.contract_revision)
    leave = facts.event
    if (
        not isinstance(leave, (Vacation, Leave, Absence))
        or contract.kind is not EngagementKind.CLT
        or contract.worker != facts.person.worker
        or len(contract.code) > 30
        or leave.start < contract.start
    ):
        raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
    start, days = leave.start, leave.days
    if isinstance(leave, Absence):
        start, days = _absence_period(leave, request.reason)
        valid_from, valid_to = TABLE_18[request.reason]
        if start < valid_from or (valid_to is not None and start > valid_to):
            raise Conflict("ESOCIAL_LEAVE_CODE_UNAVAILABLE")
    elif request.reason in TABLE_18:
        raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
    if (request.note is not None) != (request.reason == "21"):
        raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
    last = start + timedelta(days=days - 1)
    today = now.astimezone(ZONE).date()
    if (
        bool(request.last_day) != bool(request.return_evidence)
        or (request.last_day is not None and (request.last_day != last or last > today))
        or (contract.end is not None and last > contract.end)
    ):
        raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
    if isinstance(leave, Vacation):
        if (
            request.reason != "15" or leave.start > today + timedelta(days=60)
            or receipt["result"]["credits"].get("Licença remunerada", 0)
            or "Novo período aquisitivo" in receipt["result"]["details"]
        ):
            raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
        return facts, None, proof, start, days
    if isinstance(leave, Absence):
        # XSD a2: só o código 18 pode começar até 120 dias depois da data atual.
        if start > today + timedelta(days=120 if request.reason == "18" else 0):
            raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
        return facts, None, proof, start, days
    if request.reason != ("01" if leave.kind == "accident" else "03") or leave.start > today:
        raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
    previous: list[tuple[bool, str]] = []
    for (other,) in store.conn.execute(
        "SELECT payload FROM fm_dp_events WHERE contract=%s ORDER BY sequence_no",
        (facts.contract,),
    ):
        prior = Event.model_validate(other["facts"]).event
        if not isinstance(prior, Leave) or prior.kind != leave.kind or prior.start >= leave.start:
            continue
        end = prior.start + timedelta(days=prior.days - 1)
        if 0 < (leave.start - end).days <= 60:
            if other["person_digest"] != receipt["person_digest"]:
                raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
            previous.append((prior.episode == leave.episode, other["digest"]))
    same = "S" if any(item[0] for item in previous) else "N"
    return facts, same, digest([proof, previous]), start, days


def reviewed_xml(
    store: Payroll, request: ReviewedEvent, *, employer: Employer, now: datetime,
) -> tuple[bytes, str]:
    if store.scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise Conflict("ESOCIAL_SANDBOX_REQUIRED")
    issuer = Cnpj(employer[0])
    if not issuer.value.isascii() or not issuer.value.isdigit():
        raise Conflict("ESOCIAL_ISSUER_UNSUPPORTED")
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone required")
    store.lock()
    profile = profile_reference(store, employer)
    if request.profile_sha256 != profile:
        raise Conflict("STALE_PAYROLL_REFERENCE")
    if isinstance(request, DP_REVIEWS):
        return dp_xml(store, request, issuer, now, profile)
    if isinstance(request, SST_REVIEWS):
        return sst_xml(store, request, issuer, now, profile)
    if not isinstance(request, (EmployerReview, LotationReview, LeaveReview)):
        return payroll_xml(store, request, issuer, now, profile)
    facts = None
    same = None
    evidence = profile
    period: date | None = None
    if isinstance(request, LeaveReview):
        facts, same, evidence, period, _ = _leave_facts(store, request, issuer, now)
    dump = request.model_dump(mode="json")
    if isinstance(request, LeaveReview) and request.note is None:
        dump.pop("note")  # keeps the certified S-2230 preview digests byte-for-byte
    source = digest(["nfcore.esocial.reviewed-preview/1", profile, evidence, dump])
    root, event = preview_envelope(request.event, issuer, source, now)
    if isinstance(request, EmployerReview):
        _employer(event, request)
    elif isinstance(request, LotationReview):
        _lotation(event, request)
    else:
        if (
            facts is None or period is None
            or not isinstance(facts.event, (Vacation, Leave, Absence))
        ):
            raise Conflict("ESOCIAL_LEAVE_REVIEW_REQUIRED")
        node = preview_node
        ident = node(event, "ideVinculo")
        node(ident, "cpfTrab", Cpf(request.cpf).value)
        node(ident, "matricula", facts.contract)
        info = node(event, "infoAfastamento")
        start = node(info, "iniAfastamento")
        node(start, "dtIniAfast", period.isoformat())
        node(start, "codMotAfast", request.reason)
        if same is not None:
            node(start, "infoMesmoMtv", same)
        if request.note is not None:
            node(start, "observacao", request.note)
        if isinstance(facts.event, Vacation):
            node(node(start, "perAquis"), "dtInicio", facts.event.acquisition.isoformat())
        if request.last_day is not None:
            node(node(info, "fimAfastamento"), "dtTermAfast", request.last_day.isoformat())
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source


def sign_reviewed_preview(
    store: Payroll, request: ReviewedEvent, *, employer: Employer, now: datetime,
    vault: EncryptedA1Vault, schemas: EsocialSandboxSchemas,
) -> tuple[bytes, str]:
    unsigned, source = reviewed_xml(store, request, employer=employer, now=now)
    issuer = Cnpj(employer[0])
    material = vault.resolve(scope=store.scope, issuer_cnpj=issuer.value)
    return sign_esocial_sandbox_xml(
        request.event, unsigned, scope=store.scope, employer=("1", issuer.value[:8]),
        material=material, schemas=schemas,
    ), source
