"""R1-FOLHA-040: S-2230 das licenças do R1-FOLHA-012 (Tabela 18 do eSocial).

Códigos conferidos no Anexo I dos leiautes S-1.3 (cons. até NT 08/2026, Tabela 18):
17 licença-maternidade, 18 prorrogação Empresa Cidadã (afastamento separado, depois
do 17), 19 aborto não criminoso, 21 licença não remunerada (observação obrigatória
pelo XSD). Licença-paternidade só tem código a partir de 01/01/2027 (46 e 47, ver
tests/test_r1_folha_paternity_2027.py, R1-FOLHA-046). Dados sintéticos.
"""

import os
from datetime import UTC, datetime

import pytest
from lxml import etree
from test_t23_department import LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t25_events import ILL, call, issue
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1

from kordena_fiscal.application.esocial_reviewed import REVIEW_ADAPTER, reviewed_xml
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture
EMPLOYER = (ISSUER, "Empresa de teste", "1234567")
PREVIEW = "/v1/portal/payroll/esocial/reviewed-preview?unit_id=unit"
NOW = datetime(2026, 12, 16, 12, tzinfo=UTC)
CPF = "52998224725"

MATERNITY = dict(kind="maternity", start="2026-04-01", days=120, evidence="certidao")
EXTENDED = dict(MATERNITY, days=180, extension="adesao-empresa-cidada")
MISCARRIAGE = dict(kind="miscarriage", start="2026-04-01", days=14, evidence="atestado")
UNPAID = dict(kind="unpaid", start="2026-04-01", days=10, evidence="pedido")
PATERNITY = dict(kind="paternity", start="2026-04-01", days=5, evidence="certidao")


def prepared(database, tmp_path, event, vault=None):
    c = client_for(tmp_path / "owner", database, vault)
    assert send(c, WORKER).status_code == 200
    assert send(c, LINK).status_code == 200
    assert call(c, issue(event, key="absence")).status_code == 200
    data = c.get(URL).json()
    (row,) = data["leave_sources"]
    assert row["kind"] == event["kind"] and "cpf" not in row
    return c, data["profile_sha256"], row


def review(profile, row, reason, **fields):
    return dict(
        profile_sha256=profile, review="review-1", approved=True, event="S-2230",
        event_key=row["key"], receipt_sha256=row["digest"], cpf=CPF, reason=reason, **fields,
    )


def xml_for(database, data, now=NOW):
    with database.payroll(scope(), "operator") as store:
        xml, _ = reviewed_xml(
            store, REVIEW_ADAPTER.validate_python(data), employer=EMPLOYER, now=now
        )
    root = etree.fromstring(xml)
    return {
        name: root.xpath(f"string(//*[local-name()='{name}'])")
        for name in ("dtIniAfast", "codMotAfast", "observacao", "dtTermAfast", "infoMesmoMtv")
    }


def refused(database, data, code="ESOCIAL_LEAVE_REVIEW_REQUIRED", now=NOW):
    with database.payroll(scope(), "operator") as store:
        with pytest.raises(Conflict, match=code):
            reviewed_xml(store, REVIEW_ADAPTER.validate_python(data), employer=EMPLOYER, now=now)


def test_maternity_is_code_17_with_120_days(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, MATERNITY)
    # 01/04/2026 + 119 dias = 29/07/2026.
    got = xml_for(database, review(profile, row, "17", last_day="2026-07-29",
                                   return_evidence="retorno"))
    assert (got["dtIniAfast"], got["codMotAfast"], got["dtTermAfast"]) == (
        "2026-04-01", "17", "2026-07-29",
    )
    assert got["observacao"] == "" and got["infoMesmoMtv"] == ""
    refused(database, review(profile, row, "18"))  # sem adesão à Empresa Cidadã
    for wrong in ("19", "21", "03", "01", "15"):
        refused(database, review(profile, row, wrong, **({"note": "pedido"} if wrong == "21"
                                                         else {})))
    refused(database, review(profile, row, "17", last_day="2026-07-30",
                             return_evidence="retorno"))
    refused(database, review(profile, row, "17", note="nao cabe"))


def test_empresa_cidada_extension_is_a_second_afastamento_18(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, EXTENDED)
    first = xml_for(database, review(profile, row, "17", last_day="2026-07-29",
                                     return_evidence="fim-maternidade"))
    assert (first["dtIniAfast"], first["dtTermAfast"]) == ("2026-04-01", "2026-07-29")
    # 30/07/2026 + 59 dias = 27/09/2026.
    second = xml_for(database, review(profile, row, "18", last_day="2026-09-27",
                                      return_evidence="retorno"))
    assert (second["dtIniAfast"], second["codMotAfast"], second["dtTermAfast"]) == (
        "2026-07-30", "18", "2026-09-27",
    )


def test_future_rules_follow_the_xsd(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, dict(EXTENDED, start="2026-12-10"))
    # 17 não pode ser informado antes do início; 18 até 120 dias à frente (XSD).
    assert xml_for(database, review(profile, row, "17"))["dtIniAfast"] == "2026-12-10"
    early = datetime(2026, 12, 9, 12, tzinfo=UTC)
    refused(database, review(profile, row, "17"), now=early)
    assert xml_for(database, review(profile, row, "18"))["dtIniAfast"] == "2027-04-09"
    refused(database, review(profile, row, "18"), now=datetime(2026, 12, 8, 12, tzinfo=UTC))


def test_miscarriage_is_code_19(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, MISCARRIAGE)
    got = xml_for(database, review(profile, row, "19"))
    assert (got["dtIniAfast"], got["codMotAfast"]) == ("2026-04-01", "19")
    refused(database, review(profile, row, "17"))


def test_unpaid_leave_is_code_21_with_mandatory_note(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, UNPAID)
    got = xml_for(database, review(profile, row, "21", note="Licença sem vencimentos a pedido"))
    assert (got["codMotAfast"], got["observacao"]) == ("21", "Licença sem vencimentos a pedido")
    refused(database, review(profile, row, "21"))
    with pytest.raises(ValueError):
        REVIEW_ADAPTER.validate_python(review(profile, row, "21", note="<script>"))


def test_paternity_has_no_code_before_2027(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, PATERNITY)
    # R1-FOLHA-046: 46 e 47 existem só a partir de 01/01/2027 (Tabela 18).
    refused(database, review(profile, row, "46"), "ESOCIAL_LEAVE_CODE_UNAVAILABLE")
    refused(database, review(profile, row, "47"))  # sem adesão à Empresa Cidadã
    for reason in ("17", "18", "19", "21"):
        extra = {"note": "licenca"} if reason == "21" else {}
        refused(database, review(profile, row, reason, **extra))


def test_extended_paternity_has_no_code_47_before_2027(database, tmp_path):
    event = dict(PATERNITY, days=20, extension="adesao-empresa-cidada")
    _, profile, row = prepared(database, tmp_path, event)
    for reason in ("46", "47"):
        refused(database, review(profile, row, reason), "ESOCIAL_LEAVE_CODE_UNAVAILABLE")


def test_new_codes_do_not_apply_to_illness(database, tmp_path):
    _, profile, row = prepared(database, tmp_path, ILL)
    for reason in ("17", "19"):
        refused(database, review(profile, row, reason))
    # Certified previews keep the same request shape (no note key in the digest source).
    assert xml_for(database, review(profile, row, "03"))["codMotAfast"] == "03"


@pytest.mark.parametrize(
    "event,reason,extra",
    [
        (MATERNITY, "17", {}),
        (EXTENDED, "18", {}),
        (MISCARRIAGE, "19", {}),
        (UNPAID, "21", {"note": "Licença sem vencimentos a pedido"}),
        # R1-FOLHA-033: licença-adotante, motivo 20 (pago diretamente pela Previdência).
        (dict(MATERNITY, kind="adoption", evidence="termo-de-guarda"), "20", {}),
    ],
)
def test_official_xsd_accepts_the_new_codes(database, tmp_path, event, reason, extra):
    if not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        if os.getenv("NFCORE_REQUIRE_T33_XSD") == "1":
            pytest.fail("NFCORE_REQUIRE_T33_XSD=1 requires the official eSocial XSD archive")
        pytest.skip("official eSocial XSD archive not configured")
    from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c, profile, row = prepared(database, tmp_path, event, vault)
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
    response = c.post(PREVIEW, json=review(profile, row, reason, **extra), headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers["X-NFCore-Mode"] == "simulation-preview-no-dispatch"
    checked = configured_esocial_schemas().validate(
        "S-2230", response.content, employer=("1", ISSUER[:8])
    )
    assert checked.xml_sha256
