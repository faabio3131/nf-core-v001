"""R1-FOLHA-020/021: reviewed eSocial previews for the remaining DP events.

Synthetic data only. With NFCORE_ESOCIAL_SCHEMA_ARCHIVE set (hash-pinned
official S-1.3 package), every preview is signed with a synthetic A1 and
validated against the official XSD by the Portal endpoint.
"""

import os

import pytest
from lxml import etree
from test_r1_folha_intermittent import CALL
from test_t23_department import ITEM, LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t24_payroll import action, command
from test_t25_events import TERM, call, issue
from test_t27_provisions import close
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1
from test_t28_reviewed_events import EMPLOYER, NOW, PREVIEW, body

from kordena_fiscal.application.esocial_reviewed import REVIEW_ADAPTER, reviewed_xml
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture
CPF = "52998224725"
ADDRESS = dict(
    street="Rua Sintética",
    number="10",
    district="Centro",
    cep="01001000",
    city="3550308",
    uf="SP",
)
PERSON = dict(sex="F", race=1, education="07", born_in_brazil_and_brazilian=True)
ARCHIVE = bool(os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"))


def portal(database, tmp_path, *records):
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    for record in records:
        assert send(c, record).status_code == 200
    return c


def project(database, payload):
    with database.payroll(scope(), "operator") as store:
        xml, _ = reviewed_xml(
            store, REVIEW_ADAPTER.validate_python(payload), employer=EMPLOYER, now=NOW
        )
    return etree.fromstring(xml)


def text(xml, name):
    return xml.xpath(f"//*[local-name()='{name}']/text()")


def schema_ok(c, payload):
    if ARCHIVE:
        response = c.post(
            PREVIEW, json=payload, headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
        )
        assert response.status_code == 200, response.text[:200]


def identity(src):
    return {
        k: v
        for k, v in src.items()
        if k in ("event_key", "receipt_sha256", "contract_revision", "worker_revision")
    } | dict(cpf=CPF)


@pytest.mark.parametrize(
    "kind,category",
    [
        ("clt", "101"),
        ("apprentice", "103"),
        ("intermittent", "111"),
    ],
)
def test_s2190_preliminary_registration(database, tmp_path, kind, category):
    c = portal(database, tmp_path, WORKER, dict(LINK, kind=kind))
    view = c.get(URL).json()
    (src,) = [s for s in view["category_sources"] if s["kind"] == "admission"]
    req = body(
        view["profile_sha256"], "S-2190", **identity(src), birth="1990-02-02", category=category
    )
    xml = project(database, req)
    assert text(xml, "codCateg") == [category]
    assert text(xml, "dtAdm") == ["2026-01-01"]
    assert text(xml, "matricula") == ["C"]
    for bad in (
        dict(category="101" if category != "101" else "103"),
        dict(birth="2026-01-01"),
        dict(receipt_sha256="0" * 64),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)


def test_s2300_and_s2399_for_an_intern(database, tmp_path):
    intern = dict(LINK, kind="intern", start="2026-02-02")
    c = portal(database, tmp_path, WORKER, intern)
    view = c.get(URL).json()
    (src,) = [s for s in view["category_sources"] if s["kind"] == "admission"]
    start = body(
        view["profile_sha256"],
        "S-2300",
        **identity(src),
        **PERSON,
        birth="2004-05-06",
        address=ADDRESS,
        mandatory="N",
        level="2",
        expected_end="2027-02-01",
        school_cnpj="11222333000181",
    )
    xml = project(database, start)
    assert text(xml, "codCateg") == ["901"]
    assert text(xml, "nivEstagio") == ["2"] and text(xml, "dtPrevTerm") == ["2027-02-01"]
    assert text(xml, "cnpjInstEnsino") == ["11222333000181"]
    assert text(xml, "nmTrab") == ["Nome sintético"]
    for bad in (
        dict(expected_end="2026-02-02"),
        dict(birth="2026-03-01"),
        dict(school_cnpj="11222333000180"),
    ):
        with pytest.raises((Conflict, ValueError)):
            project(database, start | bad)
    schema_ok(c, start)
    # A CLT contract never takes the 901 intern start.
    assert not view["tsv_end_sources"]

    assert send(c, dict(intern, end="2026-11-30"), revision=1).status_code == 200
    view = c.get(URL).json()
    (src,) = view["tsv_end_sources"]
    end = body(view["profile_sha256"], "S-2399", **identity(src))
    xml = project(database, end)
    assert text(xml, "dtTerm") == ["2026-11-30"]
    assert text(xml, "cpfTrab") == [CPF]
    with pytest.raises(Conflict):
        project(database, end | dict(contract_revision=1))
    schema_ok(c, end)


def test_s2300_is_only_for_interns(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    view = c.get(URL).json()
    (src,) = [s for s in view["category_sources"] if s["kind"] == "admission"]
    req = body(
        view["profile_sha256"],
        "S-2300",
        **identity(src),
        **PERSON,
        birth="2004-05-06",
        address=ADDRESS,
        mandatory="O",
        level="1",
        expected_end="2027-02-01",
        school_cnpj="11222333000181",
    )
    with pytest.raises(Conflict):
        project(database, req)


def test_s2205_after_a_worker_revision(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    assert not c.get(URL).json()["registry_sources"]
    assert send(c, dict(WORKER, name="Nome sintético alterado"), revision=1).status_code == 200
    view = c.get(URL).json()
    (src,) = view["registry_sources"]
    req = body(
        view["profile_sha256"],
        "S-2205",
        **identity(src),
        **PERSON,
        effective="2026-06-01",
        address=ADDRESS,
    )
    xml = project(database, req)
    assert text(xml, "nmTrab") == ["Nome sintético alterado"]
    assert text(xml, "dtAlteracao") == ["2026-06-01"]
    assert text(xml, "codMunic") == ["3550308"]
    for bad in (dict(effective="2025-12-31"), dict(effective="2026-12-17")):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)


def test_s1005_establishment(database, tmp_path):
    c = portal(database, tmp_path)
    view = c.get(URL).json()
    req = body(
        view["profile_sha256"],
        "S-1005",
        valid_from="2026-01",
        establishment_cnpj="12345678000276",
        cnae="6201501",
        fap="1.0000",
    )
    xml = project(database, req)
    assert text(xml, "nrInsc") == ["12345678", "12345678000276"]  # employer root, establishment
    assert text(xml, "cnaePrep") == ["6201501"] and text(xml, "fap") == ["1.0000"]
    for bad in (
        dict(establishment_cnpj="11222333000181"),  # another CNPJ root
        dict(fap="2.5000"),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)
    schema_ok(c, {k: v for k, v in req.items() if k != "fap"})


def earnings(c, *, provisions=False, **fields):
    view = c.get(URL).json()
    sources = [s for s in view["category_sources"] if s["contract"] == "C"]
    src = sources[0]
    row = action(c, command()).json()
    if provisions:  # T27 must reconcile the T25 receipts of the competence first
        close(c)
    common = identity(src) | dict(
        statement="M1",
        ordinary_clt_101_single_contract=True,
        payroll_digest=row["digest"],
        competence="2026-01-01",
    )
    return body(
        view["profile_sha256"],
        "S-1200",
        **common,
        lotation="L1",
        table="DP",
        income_assessment=0,
        **fields,
    )


@pytest.mark.parametrize(
    "kind,category,exposure",
    [
        ("apprentice", "103", 1),
        ("intern", "901", None),
    ],
)
def test_s1200_for_other_categories(database, tmp_path, kind, category, exposure):
    c = portal(
        database,
        tmp_path,
        WORKER,
        dict(LINK, kind=kind),
        ITEM,
        dict(ITEM, code="D", nature="9201", name="INSS teste"),
    )
    extra = dict(inss_rubric="D") if category == "103" else {}
    req = earnings(c, category=category, exposure=exposure, **extra)
    xml = project(database, req)
    assert text(xml, "codCateg") == [category]
    assert text(xml, "grauExp") == ([str(exposure)] if exposure else [])
    for bad in (
        dict(category="101"),
        dict(exposure=None if exposure else 1),
        dict(worked_days=[3]),
        dict(basis="retroactive") if category == "901" else dict(exposure=None),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)


def test_s1200_intermittent_days_follow_the_convocations(database, tmp_path):
    c = portal(
        database,
        tmp_path,
        WORKER,
        dict(LINK, kind="intermittent", start="2025-06-02"),
        ITEM,
        dict(ITEM, code="D", nature="9201", name="INSS teste"),
    )
    call_jan = dict(CALL, start="2026-01-12", end="2026-01-16")
    assert call(c, issue(call_jan, key="conv-1")).status_code == 200
    req = earnings(
        c,
        provisions=True,
        category="111",
        exposure=1,
        worked_days=[12, 13, 16],
        inss_rubric="D",
    )
    xml = project(database, req)
    assert text(xml, "dia") == ["12", "13", "16"]
    assert text(xml, "codCateg") == ["111"]
    for bad in ([], [17], [12, 12], [0, 12]):
        with pytest.raises(Conflict):
            project(database, req | dict(worked_days=bad))
    schema_ok(c, req)


def test_s1298_reopens_a_closed_period(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK, ITEM)
    view = c.get(URL).json()
    req = body(view["profile_sha256"], "S-1298", period="2026-01")
    with pytest.raises(Conflict):  # nothing closed yet
        project(database, req)
    assert action(c, command()).status_code == 200
    xml = project(database, req)
    assert text(xml, "indApuracao") == ["1"] and text(xml, "perApur") == ["2026-01"]
    annual = req | dict(period="2026")  # the 13º of the current year is not past yet
    with pytest.raises(Conflict):
        project(database, annual)
    with pytest.raises(Conflict):
        project(database, req | dict(period="2026-12"))
    schema_ok(c, req)


# R1-FOLHA-036: cessão (S-2231), reintegração (S-2298) e alteração de estágio (S-2306).


def test_s2231_cession_start_and_end(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    view = c.get(URL).json()
    (src,) = view["cession_sources"]
    start = body(
        view["profile_sha256"],
        "S-2231",
        **identity(src),
        phase="start",
        start="2026-03-01",
        cessionary_cnpj="11222333000181",
        employer_keeps_paying=True,
    )
    xml = project(database, start)
    assert text(xml, "dtIniCessao") == ["2026-03-01"]
    assert text(xml, "cnpjCess") == ["11222333000181"]
    assert text(xml, "respRemun") == ["S"]
    assert text(xml, "matricula") == ["C"] and text(xml, "cpfTrab") == [CPF]
    for bad in (
        dict(cessionary_cnpj="12345678000276"),  # same root as the employer
        dict(start="2025-12-31"),  # before the admission
        dict(start="2026-12-17"),  # after today
        dict(employer_keeps_paying=None),
        dict(end="2026-04-01"),
        dict(receipt_sha256="0" * 64),
    ):
        with pytest.raises(Conflict):
            project(database, start | bad)
    with pytest.raises(Conflict):  # respRemun N needs the T25 cession receipt (R1-FOLHA-042)
        project(database, start | dict(employer_keeps_paying=False))
    schema_ok(c, start)
    end = {k: v for k, v in start.items() if k not in ("cessionary_cnpj", "employer_keeps_paying")}
    end |= dict(phase="end", end="2026-09-30")
    xml = project(database, end)
    assert text(xml, "dtTermCessao") == ["2026-09-30"]
    assert not text(xml, "dtIniCessao")
    for bad in (dict(end="2026-02-28"), dict(end="2026-12-17"), dict(end=None)):
        with pytest.raises(Conflict):
            project(database, end | bad)
    schema_ok(c, end)
    # A contract with an end date is not active: no cession source.
    assert send(c, dict(LINK, end="2026-11-30"), revision=1).status_code == 200
    assert not c.get(URL).json()["cession_sources"]
    with pytest.raises(Conflict):
        project(database, end)


def test_s2298_reinstatement_after_a_reverted_termination(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    assert not c.get(URL).json()["reinstatement_sources"]
    termination = issue(TERM, key="exit")
    assert call(c, termination).status_code == 200
    # T25 wrote the end date; the termination stands while the contract has it.
    assert not c.get(URL).json()["reinstatement_sources"]
    assert send(c, LINK, revision=2).status_code == 200  # DP reverts the end date
    view = c.get(URL).json()
    (src,) = view["reinstatement_sources"]
    assert "cpf" not in src and src["event_key"] == "exit"
    req = body(
        view["profile_sha256"],
        "S-2298",
        **identity(src),
        type="1",
        court_case="0" * 19 + "1",
        returned="2026-11-03",
        effective="2026-11-03",
    )
    xml = project(database, req)
    assert text(xml, "tpReint") == ["1"] and text(xml, "nrProcJud") == ["0" * 19 + "1"]
    assert text(xml, "dtEfetRetorno") == ["2026-11-03"] and text(xml, "dtEfeito") == ["2026-11-03"]
    assert not text(xml, "nrLeiAnistia")
    for bad in (
        dict(court_case=None),
        dict(type="9"),  # the court case is exclusive to type 1
        dict(type="2", court_case=None),  # the amnesty law is mandatory for type 2
        dict(effective="2026-06-15"),  # not after the termination
        dict(effective="2026-11-04"),  # after the effective return
        dict(returned="2027-01-16", effective="2027-01-16"),  # beyond today + 30 days
        dict(cpf="11144477735"),
        dict(contract_revision=2),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)
    amnesty = req | dict(type="2", court_case=None, amnesty_law="L8878de1994")
    assert text(project(database, amnesty), "nrLeiAnistia") == ["L8878de1994"]
    schema_ok(c, amnesty)
    other = req | dict(type="9", court_case=None)
    schema_ok(c, other)
    for public in ("3", "4", "5", "6"):  # public administration only
        with pytest.raises(ValueError):
            project(database, other | dict(type=public))


def test_s2306_intern_contract_change(database, tmp_path):
    intern = dict(LINK, kind="intern", start="2026-02-02")
    c = portal(database, tmp_path, WORKER, intern)
    assert not c.get(URL).json()["intern_change_sources"]
    assert send(c, dict(intern, name="Estágio revisado"), revision=1).status_code == 200
    view = c.get(URL).json()
    (src,) = view["intern_change_sources"]
    req = body(
        view["profile_sha256"],
        "S-2306",
        **identity(src),
        effective="2026-08-01",
        mandatory="O",
        level="3",
        expected_end="2027-07-31",
        school_cnpj="11222333000181",
        supervisor_cpf="11144477735",
    )
    xml = project(database, req)
    assert text(xml, "dtAlteracao") == ["2026-08-01"]
    assert text(xml, "natEstagio") == ["O"] and text(xml, "nivEstagio") == ["3"]
    assert text(xml, "cpfSupervisor") == ["11144477735"]
    for bad in (
        dict(effective="2026-02-01"),
        dict(effective="2026-12-17"),
        dict(expected_end="2026-08-01"),
        dict(contract_revision=1),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    with pytest.raises((Conflict, ValueError)):
        project(database, req | dict(school_cnpj="11222333000180"))
    schema_ok(c, req)
    # A CLT contract never takes the 901 change, even after revisions.
    assert all(s["contract"] == "C" for s in view["intern_change_sources"])
