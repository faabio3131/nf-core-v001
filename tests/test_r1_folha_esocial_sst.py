"""R1-FOLHA-037: reviewed SST previews (S-2210, S-2220, S-2240).

Synthetic data only: the codes below are format samples or the codes named in
the XSD annotations themselves; they are not health data of anyone. With
NFCORE_ESOCIAL_SCHEMA_ARCHIVE set, every preview is signed with a synthetic A1
and validated against the hash-pinned official XSD by the Portal endpoint.
"""

import pytest
from test_r1_folha_esocial_dp import ADDRESS, CPF, identity, portal, project, schema_ok, text
from test_t23_department import LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t28_portal import URL
from test_t28_reviewed_events import body

from kordena_fiscal.application.payroll import Conflict

database = db_fixture


def bound(c, event, **fields):
    view = c.get(URL).json()
    (src,) = view["sst_sources"]
    assert "cpf" not in src
    return body(view["profile_sha256"], event, **identity(src), **fields)


EXAM = dict(date="2026-02-10", procedure="0281", order="1", result="1")
ASO = dict(
    exam_type="1",
    aso_date="2026-02-12",
    aso_result="1",
    exams=[EXAM],
    doctor="Médica Sintética",
    doctor_crm="123456",
    doctor_uf="SP",
)


def test_s2220_occupational_exam(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    req = bound(c, "S-2220", **ASO)
    xml = project(database, req)
    assert text(xml, "tpExameOcup") == ["1"] and text(xml, "dtAso") == ["2026-02-12"]
    assert text(xml, "procRealizado") == ["0281"] and text(xml, "ordExame") == ["1"]
    assert text(xml, "nrCRM") == ["123456"] and text(xml, "cpfTrab") == [CPF]
    for bad in (
        dict(aso_date="2026-12-17"),  # after today
        dict(aso_date="2025-12-20", exams=[dict(EXAM, date="2025-12-20")]),  # not admission
        dict(exams=[dict(EXAM, date="2026-02-13")]),  # exam after the ASO
        dict(exams=[dict(EXAM, order=None)]),  # 0281 requires ordExame
        dict(exams=[dict(EXAM, procedure="0999", order=None)]),  # 0999 requires obsProc
        dict(receipt_sha256="0" * 64),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)
    admission = req | dict(
        exam_type="0",
        aso_date="2025-12-20",
        exams=[dict(EXAM, date="2025-12-20", procedure="0999", order=None, note="Avaliação")],
        coordinator=dict(cpf="11144477735", name="Coordenador Sintético", crm="654321", uf="RJ"),
    )
    xml = project(database, admission)
    assert text(xml, "obsProc") == ["Avaliação"] and text(xml, "nmResp") == [
        "Coordenador Sintético"
    ]
    schema_ok(c, admission)


AGENT = dict(
    code="02.01.014",
    assessment="1",
    intensity="85.5",
    tolerance="85",
    unit=5,
    technique="Dosimetria sintética",
    epc="2",
    epc_effective="S",
    epi="2",
    epi_effective="S",
    epi_evaluation="Avaliação sintética do EPI",
    epi_checks=dict(
        protection="S",
        working="S",
        uninterrupted="S",
        valid_certificate="S",
        periodic_replacement="S",
        hygiene="S",
    ),
)
RESPONSIBLE = dict(cpf="11144477735", council="4", number="123456", uf="SP")
EXPOSURE = dict(
    start="2026-03-01",
    sector="Produção sintética",
    establishment_cnpj="12345678000195",
    activities="Operação sintética de máquina",
    agents=[AGENT],
    responsible=[RESPONSIBLE],
)


def test_s2240_working_conditions(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    req = bound(c, "S-2240", **EXPOSURE)
    xml = project(database, req)
    assert text(xml, "codAgNoc") == ["02.01.014"] and text(xml, "limTol") == ["85"]
    assert text(xml, "utilizEPI") == ["2"] and text(xml, "docAval") == [
        "Avaliação sintética do EPI"
    ]
    assert text(xml, "nrInsc") == ["12345678", "12345678000195"]
    for bad in (
        dict(establishment_cnpj="11222333000181"),  # another company: not localAmb 1
        dict(start="2025-12-31"),
        dict(start="2027-01-16"),  # beyond today + 30 days
        dict(agents=[dict(AGENT, tolerance=None)]),
        dict(agents=[dict(AGENT, unit=None)]),
        dict(agents=[dict(AGENT, epi_checks=None)]),
        dict(agents=[dict(AGENT, epc="1")]),  # eficEpc only with utilizEPC 2
        dict(agents=[AGENT, dict(code="09.01.001")]),  # 09.01.001 is exclusive
        dict(agents=[dict(code="01.01.001", assessment="2", epc="0", epi="0")]),  # needs dsc
        dict(responsible=[dict(cpf="11144477735")]),  # council data while exposed
        dict(responsible=[dict(RESPONSIBLE, council="9")]),  # dscOC with ideOC 9
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)
    qualitative = req | dict(
        agents=[
            dict(code="01.01.001", description="Agente sintético", assessment="2", epc="0", epi="1")
        ],
        responsible=[dict(RESPONSIBLE, council="9", council_name="Conselho X")],
        note="Observação sintética",
    )
    xml = project(database, qualitative)
    assert text(xml, "tpAval") == ["2"] and not text(xml, "epiCompl")
    schema_ok(c, qualitative)
    absent = req | dict(agents=[dict(code="09.01.001")], responsible=[dict(cpf="11144477735")])
    xml = project(database, absent)
    assert not text(xml, "epcEpi") and not text(xml, "tpAval")
    schema_ok(c, absent)
    with pytest.raises(Conflict):  # no description for 09.01.001 after 2024-04-22
        project(database, absent | dict(agents=[dict(code="09.01.001", description="x")]))


CAT = dict(
    date="2026-05-04",
    type="1",
    hour="0930",
    hours_before="0230",
    death=False,
    police="N",
    situation="123456789",
    initiative="1",
    last_day="2026-05-04",
    leave="S",
    place_type="1",
    place_description="Posto de trabalho sintético",
    address=ADDRESS,
    place_cnpj="12345678000195",
    body_part="123456789",
    laterality="1",
    cause="123456789",
    care_date="2026-05-04",
    care_hour="1015",
    hospitalized="N",
    treatment_days=15,
    away="S",
    injury="123456789",
    cid="S000",
    issuer_name="Médica Sintética",
    issuer_council="1",
    issuer_number="123456",
    issuer_uf="SP",
)


def test_s2210_initial_cat(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    req = bound(c, "S-2210", **CAT)
    xml = project(database, req)
    assert text(xml, "tpCat") == ["1"] and text(xml, "indCatObito") == ["N"]
    assert text(xml, "hrAcid") == ["0930"] and text(xml, "codCID") == ["S000"]
    assert text(xml, "nrInsc") == ["12345678", "12345678000195"]
    for bad in (
        dict(date="2025-12-31"),
        dict(date="2026-12-17"),
        dict(hour=None),  # typical accident needs the hour
        dict(type="2"),  # commuting accident takes no hour
        dict(death=True),  # death needs its date
        dict(death=True, death_date="2026-05-05"),  # death needs indAfast N
        dict(care_date="2026-05-03"),
        dict(issuer_uf=None),  # CRM needs the UF
        dict(place_cnpj=None),  # own establishment needs ideLocalAcid
        dict(place_cnpj="11222333000181"),  # own establishment: same root
        dict(place_type="3", place_cnpj="12345678000195"),  # third party: other root
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    with pytest.raises(ValueError):  # abroad (tpLocal 2) is not supported
        project(database, req | dict(place_type="2"))
    schema_ok(c, req)
    commuting = req | dict(
        type="2",
        hour=None,
        hours_before=None,
        place_type="4",
        place_cnpj=None,
        death=True,
        death_date="2026-05-05",
        away="N",
        issuer_council="3",
        issuer_uf=None,
    )
    xml = project(database, commuting)
    assert text(xml, "dtObito") == ["2026-05-05"] and not text(xml, "hrAcid")
    schema_ok(c, commuting)


def test_sst_needs_an_active_employee_contract(database, tmp_path):
    c = portal(database, tmp_path, WORKER, dict(LINK, kind="intern"))
    assert not c.get(URL).json()["sst_sources"]
    assert send(c, dict(LINK, code="D")).status_code == 200
    view = c.get(URL).json()
    (src,) = view["sst_sources"]
    assert src["contract"] == "D"
    assert send(c, dict(LINK, code="D", end="2026-11-30"), revision=1).status_code == 200
    assert not c.get(URL).json()["sst_sources"]
