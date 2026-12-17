"""R1-FOLHA-038: read eSocial totalizers and reconcile them with the T24 close.

The totalizers (S-5001, S-5002, S-5003, S-5011 and S-5013) are the government's
answer to the periodic events. NFCore never emits, signs or transmits them: it
only reads a returned document, validates it against the hash-pinned S-1.3 XSD
and compares its amounts with the closed T24 month. Nothing is persisted and no
amount is corrected here; a divergence is reported for professional review.

What this does not claim: the trust chain of the government's XML signature
(external validation), and totals outside the ordinary monthly scope (13th
salary, termination, previous periods, judicial suspension, other revenue
codes), which are reported as "unsupported" instead of being assumed equal.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal

from lxml import etree
from pydantic import Field, TypeAdapter

from kordena_fiscal.application.esocial_payroll import (
    INDIVIDUAL_CATEGORIES,
    Monthly,
    Personal,
    month_close,
    receipt_person,
)
from kordena_fiscal.application.monthly_payroll import digest
from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.domain.identifiers import Cnpj, Cpf
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.xml.esocial_schema import TOTALIZERS, EsocialSandboxSchemas, _namespace
from kordena_fiscal.xml.schema import XmlSchemaValidationError

EMPLOYEES = (EngagementKind.CLT, EngagementKind.APPRENTICE, EngagementKind.INTERMITTENT)
CATEGORIES = {"101", "103", "111"}
# Monthly amounts only; every other value type is reported, never assumed.
CP_BASE, CP_WITHHELD = "11", "21"
CP_REVENUE = "108201"
FGTS_MONTHLY = {"11", "15"}
IRRF_REVENUE = "056107"
# R1-FOLHA-041 (XSD S-5001 {tpCR} e S-5002 {CRMen}): contribuinte individual 11% em
# 109901; IRRF em 056107 para 722/723 e em 058806 para 701.
INDIVIDUALS = tuple(INDIVIDUAL_CATEGORIES)
CI_REVENUE = "109901"
IRRF_BY_CATEGORY = {"722": IRRF_REVENUE, "723": IRRF_REVENUE, "701": "058806"}
Xml = Annotated[str, Field(min_length=1, max_length=2_097_152)]
STALE = "STALE_PAYROLL_REFERENCE"


class WorkerTotalizers(Personal, Monthly):
    scope: Literal["worker"]
    documents: dict[Literal["S-5001", "S-5002", "S-5003"], Xml] = Field(min_length=1)


class EmployerTotalizers(Monthly):
    scope: Literal["employer"]
    documents: dict[Literal["S-5011", "S-5013"], Xml] = Field(min_length=1)


TotalizerRequest = Annotated[WorkerTotalizers | EmployerTotalizers, Field(discriminator="scope")]
TOTALIZER_ADAPTER: TypeAdapter[WorkerTotalizers | EmployerTotalizers] = TypeAdapter(
    TotalizerRequest  # type: ignore[arg-type]
)


def _cents(text: str | None) -> int:
    try:
        value = Decimal(text or "")
    except InvalidOperation:
        raise Conflict("TOTALIZER_INVALID") from None
    cents = value * 100
    if cents != cents.to_integral_value():
        raise Conflict("TOTALIZER_INVALID")
    return int(cents)


class _Doc:
    def __init__(self, code: str, root: etree._Element) -> None:
        self.code = code
        self.ns = {"e": _namespace(TOTALIZERS[code])}
        self.event = root.find(f"e:{TOTALIZERS[code]}", self.ns)

    def all(self, path: str, base: etree._Element | None = None) -> list[etree._Element]:
        node = self.event if base is None else base
        return list(node.findall(path, self.ns)) if node is not None else []

    def text(self, path: str, base: etree._Element | None = None) -> str | None:
        found = self.all(path, base)
        return found[0].text if found else None


def _read(
    code: str, xml: str, issuer: Cnpj, schemas: EsocialSandboxSchemas, competence: str
) -> _Doc:
    raw = xml.encode("utf-8")
    try:
        schemas.validate_totalizer(code, raw, employer=("1", issuer.value[:8]))
    except XmlSchemaValidationError:
        raise Conflict("TOTALIZER_SCHEMA_INVALID") from None
    root = etree.fromstring(
        raw, parser=etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    )
    doc = _Doc(code, root)
    if doc.text("e:ideEvento/e:perApur") != competence[:7] and code != "S-5002":
        raise Conflict("TOTALIZER_PERIOD_MISMATCH")
    if code != "S-5002" and doc.text("e:ideEvento/e:indApuracao") != "1":
        raise Conflict("TOTALIZER_PERIOD_MISMATCH")
    return doc


def _item(items: list[dict[str, Any]], code: str, name: str, nfcore: int, esocial: int) -> None:
    items.append(
        dict(
            event=code,
            item=name,
            nfcore=nfcore,
            esocial=esocial,
            status="match" if nfcore == esocial else "divergent",
        )
    )


def _unsupported(items: list[dict[str, Any]], code: str, name: str) -> None:
    items.append(dict(event=code, item=name, status="unsupported"))


def _kinds(store: Payroll, lines: dict[str, Any]) -> dict[str, Contract]:
    roster = store.latest()
    out = {}
    for code in lines:
        found = roster.get(("contract", code))
        if not found:
            raise Conflict(STALE)
        out[code] = Contract.model_validate(found[1])
    return out


def _s5001(
    doc: _Doc,
    mine: set[str],
    worker: dict[str, Any],
    base: int,
    individual: tuple[set[str], int] = (set(), 0),
) -> list[Any]:
    items: list[dict[str, Any]] = []
    total = withheld = ci_total = ci_withheld = 0
    for incid in doc.all("e:infoCp/e:ideEstabLot/e:infoCategIncid"):
        matricula = doc.text("e:matricula", incid)
        category = doc.text("e:codCateg", incid)
        ci = category in individual[0] and matricula is None
        if not ci and (
            category not in CATEGORIES or (matricula is not None and matricula not in mine)
        ):
            _unsupported(items, doc.code, "categoria ou matrícula fora dos vínculos do NFCore")
            continue
        for value in doc.all("e:infoBaseCS", incid):
            kind, thirteenth = doc.text("e:tpValor", value), doc.text("e:ind13", value)
            amount = _cents(doc.text("e:valor", value))
            if thirteenth == "0" and kind == CP_BASE:
                if ci:
                    ci_total += amount
                else:
                    total += amount
            elif thirteenth == "0" and kind == CP_WITHHELD:
                if ci:
                    ci_withheld += amount
                else:
                    withheld += amount
            else:
                _unsupported(items, doc.code, f"tipo de valor {kind} (13º {thirteenth})")
    if mine or not individual[0]:
        _item(items, doc.code, "base de contribuição previdenciária mensal", base, total)
        _item(
            items,
            doc.code,
            "contribuição descontada do trabalhador",
            worker["employee_inss"],
            withheld,
        )
    if individual[0]:
        _item(items, doc.code, "remuneração do contribuinte individual", individual[1], ci_total)
        _item(
            items,
            doc.code,
            "contribuição descontada do contribuinte individual",
            worker["individual_inss"],
            ci_withheld,
        )
    calculated = discounted = ci_calculated = ci_discounted = 0
    for calc in doc.all("e:infoCpCalc"):
        revenue = doc.text("e:tpCR", calc)
        if revenue == CI_REVENUE and individual[0]:
            ci_calculated += _cents(doc.text("e:vrCpSeg", calc))
            ci_discounted += _cents(doc.text("e:vrDescSeg", calc))
            continue
        if revenue != CP_REVENUE:
            _unsupported(items, doc.code, f"código de receita {revenue}")
            continue
        calculated += _cents(doc.text("e:vrCpSeg", calc))
        discounted += _cents(doc.text("e:vrDescSeg", calc))
    if mine or not individual[0]:
        _item(
            items,
            doc.code,
            "contribuição calculada pelo eSocial (108201)",
            worker["employee_inss"],
            calculated,
        )
        _item(
            items,
            doc.code,
            "contribuição descontada informada (108201)",
            worker["employee_inss"],
            discounted,
        )
    if individual[0]:
        for name, amount in (("calculada", ci_calculated), ("descontada", ci_discounted)):
            _item(
                items,
                doc.code,
                f"contribuição do contribuinte individual {name} (109901)",
                worker["individual_inss"],
                amount,
            )
    return items


def _fgts(doc: _Doc, path: str, base_tag: str, deposit_tag: str) -> tuple[int, int, list[Any]]:
    items: list[dict[str, Any]] = []
    base = deposit = 0
    for value in doc.all(path):
        kind = doc.text("e:tpValor", value)
        if kind not in FGTS_MONTHLY or doc.text("e:indIncid", value) != "1":
            _unsupported(items, doc.code, f"FGTS tipo de valor {kind}")
            continue
        base += _cents(doc.text(f"e:{base_tag}", value))
        deposit += _cents(doc.text(f"e:{deposit_tag}", value) or "0")
    return base, deposit, items


def _s5003(doc: _Doc, mine: set[str], base: int, deposit: int) -> list[Any]:
    items: list[dict[str, Any]] = []
    path = "e:infoFGTS/e:ideEstab/e:ideLotacao/e:infoTrabFGTS"
    for trab in doc.all(path):
        matricula = doc.text("e:matricula", trab)
        if doc.text("e:codCateg", trab) not in CATEGORIES or (
            matricula is not None and matricula not in mine
        ):
            _unsupported(items, doc.code, "categoria ou matrícula fora dos vínculos do NFCore")
    returned_base, returned_deposit, extra = _fgts(
        doc, f"{path}/e:infoBaseFGTS/e:basePerApur", "remFGTS", "dpsFGTS"
    )
    if doc.all(f"{path}/e:infoBaseFGTS/e:infoBasePerAntE"):
        _unsupported(items, doc.code, "FGTS de período anterior")
    _item(items, doc.code, "base do FGTS mensal", base, returned_base)
    _item(items, doc.code, "depósito do FGTS mensal", deposit, returned_deposit)
    return items + extra


def _s5002(
    doc: _Doc,
    competence: str,
    paid: str | None,
    worker: dict[str, Any],
    allowed: set[str] = CATEGORIES,
) -> list[Any]:
    items: list[dict[str, Any]] = []
    period = doc.text("e:ideEvento/e:perApur")
    if paid is None:
        _unsupported(items, doc.code, "pagamento dos salários não registrado no fechamento")
    elif period != paid[:7]:
        items.append(
            dict(
                event=doc.code,
                item="período de pagamento",
                nfcore=paid[:7],
                esocial=period,
                status="divergent",
            )
        )
    income = social = tax = 0
    for dm in doc.all("e:ideTrabalhador/e:dmDev"):
        category = doc.text("e:codCateg", dm) or ""
        if doc.text("e:perRef", dm) != competence[:7] or category not in allowed:
            _unsupported(items, doc.code, "demonstrativo de outro período ou categoria")
            continue
        for total in doc.all("e:totApurMen", dm):
            if doc.text("e:CRMen", total) != IRRF_BY_CATEGORY.get(category, IRRF_REVENUE):
                _unsupported(items, doc.code, f"código de receita {doc.text('e:CRMen', total)}")
                continue
            income += _cents(doc.text("e:vlrRendTrib", total))
            social += _cents(doc.text("e:vlrPrevOficial", total))
            tax += _cents(doc.text("e:vlrCRMen", total))
            if _cents(doc.text("e:vlrRendTrib13", total)) or _cents(
                doc.text("e:vlrCR13Men", total)
            ):
                _unsupported(items, doc.code, "IRRF sobre 13º salário")
    _item(items, doc.code, "rendimento tributável mensal", worker["gross"], income)
    _item(items, doc.code, "previdência oficial deduzida", worker["inss"], social)
    revenues = sorted({IRRF_BY_CATEGORY.get(c, IRRF_REVENUE) for c in allowed})
    _item(items, doc.code, f"IRRF mensal ({', '.join(revenues)})", worker["irrf"], tax)
    return items


def reconcile_totalizers(
    store: Payroll,
    req: WorkerTotalizers | EmployerTotalizers,
    *,
    employer: tuple[str, ...],
    profile: str,
    schemas: EsocialSandboxSchemas,
    now: datetime,
) -> dict[str, Any]:
    if store.scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise Conflict("ESOCIAL_SANDBOX_REQUIRED")
    if now.tzinfo is None or req.profile_sha256 != profile:
        raise Conflict(STALE)
    issuer = Cnpj(employer[0])
    month = month_close(store, req)
    lines: dict[str, Any] = month["result"]["lines"]
    contracts = _kinds(store, lines)
    items: list[dict[str, Any]] = []
    docs = {
        code: _read(code, xml, issuer, schemas, req.competence)
        for code, xml in sorted(req.documents.items())
    }
    if isinstance(req, WorkerTotalizers):
        contract, _, _, _ = receipt_person(
            store, req, issuer, (*EMPLOYEES, *INDIVIDUALS), admission=True
        )
        cpf = Cpf(req.cpf).value
        worker = month["result"]["workers"].get(contract.worker)
        if worker is None:
            raise Conflict("TOTALIZER_WORKER_NOT_IN_MONTH")
        mine = {
            code
            for code, c in contracts.items()
            if c.worker == contract.worker and c.kind in EMPLOYEES
        }
        base = sum(lines[code]["gross"] for code in mine)
        deposit = sum(lines[code]["fgts"] for code in mine)
        ci_codes = {
            code
            for code, c in contracts.items()
            if c.worker == contract.worker and c.kind in INDIVIDUALS
        }
        ci_categories = {
            category
            for code in ci_codes
            for category in INDIVIDUAL_CATEGORIES[contracts[code].kind]
        }
        individual = (ci_categories, sum(lines[code]["gross"] for code in ci_codes))
        allowed = (CATEGORIES if mine else set()) | ci_categories
        for code, doc in docs.items():
            path = (
                "e:ideTrabalhador/e:cpfBenef"
                if code == "S-5002"
                else ("e:ideTrabalhador/e:cpfTrab")
            )
            if doc.text(path) != cpf:
                raise Conflict("TOTALIZER_WORKER_MISMATCH")
            if code == "S-5001":
                items += _s5001(doc, mine, worker, base, individual)
            elif code == "S-5003":
                items += _s5003(doc, mine, base, deposit)
            else:
                paid = (month["request"].get("wages_paid") or {}).get("month")
                items += _s5002(doc, req.competence, paid, worker, allowed)
        subject: Any = ["worker", contract.worker]
    else:
        employees = {code for code, c in contracts.items() if c.kind in EMPLOYEES}
        totals = month["result"]["totals"]
        for code, doc in docs.items():
            if (
                doc.text(
                    "e:infoCS/e:indExistInfo" if code == "S-5011" else ("e:infoFGTS/e:indExistInfo")
                )
                == "3"
            ):
                _item(items, code, "existência de informação", 1, 0)
                continue
            if code == "S-5011":
                withheld = sum(_cents(n.text) for n in doc.all("e:infoCS/e:infoCPSeg/e:vrDescCP"))
                calculated = sum(_cents(n.text) for n in doc.all("e:infoCS/e:infoCPSeg/e:vrCpSeg"))
                _item(
                    items, code, "contribuição descontada dos segurados", totals["inss"], withheld
                )
                _item(
                    items, code, "contribuição dos segurados calculada", totals["inss"], calculated
                )
            else:
                base, deposit, extra = _fgts(
                    doc,
                    "e:infoFGTS/e:ideEstab/e:ideLotacao/e:infoBaseFGTS/e:basePerApur",
                    "baseFGTS",
                    "vrFGTS",
                )
                items += extra
                _item(
                    items,
                    code,
                    "base do FGTS mensal",
                    sum(lines[c]["gross"] for c in employees),
                    base,
                )
                _item(items, code, "FGTS mensal", totals["fgts"], deposit)
        subject = ["employer", issuer.value[:8]]
    status = (
        "divergent"
        if any(i["status"] == "divergent" for i in items)
        else "partial"
        if any(i["status"] == "unsupported" for i in items)
        else "reconciled"
    )
    return dict(
        competence=req.competence,
        subject=subject[0],
        status=status,
        items=items,
        external=[
            "assinatura do eSocial não verificada: cadeia de confiança externa",
            "nenhuma transmissão, correção ou persistência feita pelo NFCore",
        ],
        evidence=digest(
            [
                "nfcore.esocial.totalizers/1",
                profile,
                month["digest"],
                subject,
                {code: digest(xml) for code, xml in sorted(req.documents.items())},
                items,
            ]
        ),
    )
