"""R1-FOLHA-038: reading and reconciling eSocial totalizers (synthetic data only).

The returned documents here are written by the test from the T24 close and
signed with a synthetic A1, the way a government answer would be enveloped.
Nothing is transmitted. With NFCORE_ESOCIAL_SCHEMA_ARCHIVE set, every document
goes through the hash-pinned official S-1.3 XSD in the Portal endpoint.
"""

import os
from datetime import UTC, datetime

import pytest
from cryptography.hazmat.primitives.serialization import pkcs12
from lxml import etree
from test_t23_department import ITEM, LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t24_payroll import command
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1
from test_t28_reviewed_events import EMPLOYER

from kordena_fiscal.application.esocial_totalizers import (
    EmployerTotalizers,
    WorkerTotalizers,
    reconcile_totalizers,
)
from kordena_fiscal.application.monthly_payroll import Close, close
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.signing.nfse_xmldsig import append_nfse_signature

database = db_fixture
CPF = "52998224725"
ROUTE = "/v1/portal/payroll/esocial/totalizers/reconcile?unit_id=unit"
NOW = datetime(2026, 12, 16, 12, tzinfo=UTC)
ARCHIVE = bool(os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"))
RECEIPT = "1.2.0000000000000000001"
KEY = synthetic_a1()


class NoSchema:
    """Stand-in when the official archive is not configured; XSD is covered below."""

    def validate_totalizer(self, code, xml, *, employer):
        assert employer == ("1", ISSUER[:8])


def money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def envelope(name, build):
    ns = f"http://www.esocial.gov.br/schema/evt/{name}/v_S_01_03_00"
    root = etree.Element(f"{{{ns}}}eSocial", nsmap={None: ns})
    event = etree.SubElement(root, f"{{{ns}}}{name}", Id="ID1123456780000" + "0" * 20 + "1")

    def add(parent, tag, value=None):
        child = etree.SubElement(parent, f"{{{ns}}}{tag}")
        if value is not None:
            child.text = value
        return child

    build(event, add)
    pfx, password = KEY
    key, cert, _ = pkcs12.load_key_and_certificates(pfx, password)
    append_nfse_signature(root, root, key, cert, legacy_abrasf=False, whole_document=True)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True).decode()


def employer(event, add):
    ide = add(event, "ideEmpregador")
    add(ide, "tpInsc", "1")
    add(ide, "nrInsc", ISSUER[:8])


def s5001(period, base, withheld, *, matricula="C1", category="101", revenue="108201"):
    def build(event, add):
        ide = add(event, "ideEvento")
        add(ide, "nrRecArqBase", RECEIPT)
        add(ide, "indApuracao", "1")
        add(ide, "perApur", period)
        employer(event, add)
        add(add(event, "ideTrabalhador"), "cpfTrab", CPF)
        calc = add(event, "infoCpCalc")
        add(calc, "tpCR", revenue)
        add(calc, "vrCpSeg", money(withheld))
        add(calc, "vrDescSeg", money(withheld))
        cp = add(event, "infoCp")
        add(cp, "classTrib", "99")
        lot = add(cp, "ideEstabLot")
        add(lot, "tpInsc", "1")
        add(lot, "nrInsc", ISSUER)
        add(lot, "codLotacao", "L1")
        incid = add(lot, "infoCategIncid")
        if matricula is not None:
            add(incid, "matricula", matricula)
        add(incid, "codCateg", category)
        for kind, value in (("11", base), ("21", withheld)):
            cs = add(incid, "infoBaseCS")
            add(cs, "ind13", "0")
            add(cs, "tpValor", kind)
            add(cs, "valor", money(value))

    return envelope("evtBasesTrab", build)


def s5003(period, base, deposit, matricula="C1"):
    def build(event, add):
        ide = add(event, "ideEvento")
        add(ide, "nrRecArqBase", RECEIPT)
        add(ide, "indApuracao", "1")
        add(ide, "perApur", period)
        employer(event, add)
        add(add(event, "ideTrabalhador"), "cpfTrab", CPF)
        lot = add(add(add(event, "infoFGTS"), "ideEstab"), "ideLotacao")
        trab = add(lot, "infoTrabFGTS")
        add(trab, "matricula", matricula)
        add(trab, "codCateg", "101")
        value = add(add(trab, "infoBaseFGTS"), "basePerApur")
        add(value, "tpValor", "11")
        add(value, "indIncid", "1")
        add(value, "remFGTS", money(base))
        add(value, "dpsFGTS", money(deposit))

    return envelope("evtBasesFGTS", build)


def s5002(paid, competence, income, social, tax, category="101", revenue="056107"):
    def build(event, add):
        ide = add(event, "ideEvento")
        add(ide, "nrRecArqBase", RECEIPT)
        add(ide, "perApur", paid)
        employer(event, add)
        trab = add(event, "ideTrabalhador")
        add(trab, "cpfBenef", CPF)
        dm = add(trab, "dmDev")
        add(dm, "perRef", competence)
        add(dm, "ideDmDev", "M1")
        add(dm, "tpPgto", "1")
        add(dm, "dtPgto", paid + "-05")
        add(dm, "codCateg", category)
        total = add(dm, "totApurMen")
        add(total, "CRMen", revenue)
        values = dict(vlrRendTrib=income, vlrPrevOficial=social, vlrCRMen=tax)
        for tag in (
            "vlrRendTrib vlrRendTrib13 vlrPrevOficial vlrPrevOficial13 vlrCRMen vlrCR13Men "
            "vlrParcIsenta65 vlrParcIsenta65Dec vlrDiarias vlrAjudaCusto vlrIndResContrato "
            "vlrAbonoPec vlrRendMoleGrave vlrRendMoleGrave13 vlrAuxMoradia vlrBolsaMedico "
            "vlrBolsaMedico13 vlrJurosMora vlrIsenOutros"
        ).split():
            add(total, tag, money(values.get(tag, 0)))

    return envelope("evtIrrfBenef", build)


def s5011(period, withheld):
    def build(event, add):
        ide = add(event, "ideEvento")
        add(ide, "indApuracao", "1")
        add(ide, "perApur", period)
        employer(event, add)
        info = add(event, "infoCS")
        add(info, "nrRecArqBase", RECEIPT)
        add(info, "indExistInfo", "1")
        seg = add(info, "infoCPSeg")
        add(seg, "vrDescCP", money(withheld))
        add(seg, "vrCpSeg", money(withheld))
        add(add(info, "infoContrib"), "classTrib", "99")

    return envelope("evtCS", build)


def s5013(period, base, deposit):
    def build(event, add):
        ide = add(event, "ideEvento")
        add(ide, "indApuracao", "1")
        add(ide, "perApur", period)
        employer(event, add)
        info = add(event, "infoFGTS")
        add(info, "nrRecArqBase", RECEIPT)
        add(info, "indExistInfo", "1")
        estab = add(info, "ideEstab")
        add(estab, "tpInsc", "1")
        add(estab, "nrInsc", ISSUER)
        lot = add(estab, "ideLotacao")
        add(lot, "codLotacao", "L1")
        add(lot, "tpLotacao", "01")
        value = add(add(lot, "infoBaseFGTS"), "basePerApur")
        add(value, "tpValor", "11")
        add(value, "indIncid", "1")
        add(value, "baseFGTS", money(base))
        add(value, "vrFGTS", money(deposit))

    return envelope("evtFGTS", build)


@pytest.fixture
def month(database, tmp_path):
    c = client_for(tmp_path / "owner", database)
    for record in (WORKER, LINK, ITEM):
        assert send(c, record).status_code == 200
    view = c.get(URL).json()
    (src,) = view["personnel_sources"]
    facts = command()
    with database.payroll(scope(), "operator") as store:
        row = close(store, Close.model_validate(facts))
    bound = {k: v for k, v in src.items() if k not in ("contract", "worker", "kind")}
    common = dict(
        profile_sha256=view["profile_sha256"],
        review="review-1",
        approved=True,
        competence=facts["competence"],
        payroll_digest=row["digest"],
    )
    return row, common, bound


def run(database, payload, profile):
    model = WorkerTotalizers if payload["scope"] == "worker" else EmployerTotalizers
    with database.payroll(scope(), "operator") as store:
        return reconcile_totalizers(
            store,
            model.model_validate(payload),
            employer=EMPLOYER,
            profile=profile,
            schemas=NoSchema(),
            now=NOW,
        )


def test_worker_totalizers_reconcile_with_the_close(month, database, tmp_path):
    row, common, bound = month
    period = common["competence"][:7]
    worker = next(iter(row["result"]["workers"].values()))
    (line,) = row["result"]["lines"].values()
    contract = next(iter(row["result"]["lines"]))
    documents = {
        "S-5001": s5001(period, line["gross"], worker["employee_inss"], matricula=contract),
        "S-5003": s5003(period, line["gross"], line["fgts"], contract),
        "S-5002": s5002(period, period, worker["gross"], worker["inss"], worker["irrf"]),
    }
    payload = dict(common, **bound, cpf=CPF, scope="worker", documents=documents)
    result = run(database, payload, common["profile_sha256"])
    assert result["status"] == "reconciled", [i for i in result["items"] if i["status"] != "match"]
    assert len(result["items"]) == 9
    assert {i["status"] for i in result["items"]} == {"match"}
    # A divergent base is reported, never corrected.
    documents["S-5003"] = s5003(period, line["gross"] + 1, line["fgts"], contract)
    result = run(database, dict(payload, documents=documents), common["profile_sha256"])
    assert result["status"] == "divergent"
    (wrong,) = [i for i in result["items"] if i["status"] == "divergent"]
    assert wrong["item"] == "base do FGTS mensal" and wrong["esocial"] == line["gross"] + 1
    # Another worker's CPF, another period or a stale close are refused.
    with pytest.raises(Conflict):
        run(database, dict(payload, cpf="11144477735"), common["profile_sha256"])
    with pytest.raises(Conflict):
        bad = dict(documents, **{"S-5001": s5001("2026-02", 1, 1, matricula=contract)})
        run(database, dict(payload, documents=bad), common["profile_sha256"])
    with pytest.raises(Conflict):
        run(database, dict(payload, payroll_digest="0" * 64), common["profile_sha256"])
    if ARCHIVE:
        c = client_for(tmp_path / "http", database)
        headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
        documents["S-5003"] = s5003(period, line["gross"], line["fgts"], contract)
        response = c.post(ROUTE, json=dict(payload, documents=documents), headers=headers)
        assert response.status_code == 200, response.text[:300]
        assert response.json()["status"] == "reconciled"
        assert response.headers["Cache-Control"] == "no-store"
        broken = documents["S-5001"].replace("<codCateg>", "<codCategX>", 1)
        response = c.post(ROUTE, json=dict(payload, documents={"S-5001": broken}), headers=headers)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "TOTALIZER_SCHEMA_INVALID"


def test_employer_totalizers_and_unsupported_amounts(month, database, tmp_path):
    row, common, _ = month
    period = common["competence"][:7]
    totals = row["result"]["totals"]
    documents = {
        "S-5011": s5011(period, totals["inss"]),
        "S-5013": s5013(period, totals["gross"], totals["fgts"]),
    }
    payload = dict(common, scope="employer", documents=documents)
    result = run(database, payload, common["profile_sha256"])
    assert result["status"] == "reconciled", result["items"]
    assert result["subject"] == "employer"
    # A 13th-salary FGTS line is outside the monthly scope: reported, not assumed equal.
    thirteenth = documents["S-5013"].replace("<tpValor>11</tpValor>", "<tpValor>12</tpValor>")
    result = run(
        database, dict(payload, documents={"S-5013": thirteenth}), common["profile_sha256"]
    )
    assert result["status"] == "divergent"
    assert any(i["status"] == "unsupported" for i in result["items"])
    if ARCHIVE:
        c = client_for(tmp_path / "http", database)
        headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
        response = c.post(ROUTE, json=payload, headers=headers)
        assert response.status_code == 200, response.text[:300]
        assert response.json()["status"] == "reconciled"


@pytest.mark.parametrize(
    "kind,category,nature,irrf",
    [("pro_labore", "723", "3508", "056107"), ("rpa", "701", "3501", "058806")],
)
def test_contribuinte_individual_totalizers(database, tmp_path, kind, category, nature, irrf):
    """R1-FOLHA-041: 109901 for the 11% withheld, no {matricula}, IRRF by category."""
    c = client_for(tmp_path / "owner", database)
    for record in (WORKER, dict(LINK, kind=kind), dict(ITEM, nature=nature)):
        assert send(c, record).status_code == 200
    view = c.get(URL).json()
    (src,) = [s for s in view["category_sources"] if s["contract"] == "C"]
    facts = command()
    with database.payroll(scope(), "operator") as store:
        row = close(store, Close.model_validate(facts))
    worker = row["result"]["workers"]["W"]
    # Pró-labore/RPA R$ 2.000,00: 11% retido = R$ 220,00, nada de FGTS.
    assert (worker["gross"], worker["individual_inss"], worker["employee_inss"]) == (
        200000, 22000, 0,
    )
    period = facts["competence"][:7]
    documents = {
        "S-5001": s5001(
            period, 200000, 22000, matricula=None, category=category, revenue="109901"
        ),
        "S-5002": s5002(
            period, period, 200000, 22000, worker["irrf"], category=category, revenue=irrf
        ),
    }
    bound = {k: v for k, v in src.items() if k not in ("contract", "worker", "kind")}
    payload = dict(
        profile_sha256=view["profile_sha256"], review="review-1", approved=True,
        competence=facts["competence"], payroll_digest=row["digest"],
        **bound, cpf=CPF, scope="worker", documents=documents,
    )
    result = run(database, payload, view["profile_sha256"])
    assert result["status"] == "reconciled", [i for i in result["items"] if i["status"] != "match"]
    assert len(result["items"]) == 7
    # An employee category, or the employee revenue code, is not this worker's.
    wrong = dict(documents, **{"S-5001": s5001(period, 200000, 22000, matricula=None)})
    assert run(database, dict(payload, documents=wrong), view["profile_sha256"])["status"] != (
        "reconciled"
    )
    other = "058806" if irrf == "056107" else "056107"
    wrong = dict(documents, **{"S-5002": s5002(
        period, period, 200000, 22000, worker["irrf"], category=category, revenue=other
    )})
    assert run(database, dict(payload, documents=wrong), view["profile_sha256"])["status"] != (
        "reconciled"
    )
    if ARCHIVE:
        headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
        response = c.post(ROUTE, json=payload, headers=headers)
        assert response.status_code == 200, response.text[:300]
        assert response.json()["status"] == "reconciled"
