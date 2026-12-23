"""Testes V3 para A13/A14 (benefícios federais) e C2 (catálogo oficial RTC)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from zipfile import ZipFile

import pytest
from lxml import etree

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.federal_benefits import PROGRAMS
from kordena_fiscal.tax.rtc_official_artifacts import (
    get_official_rtc_artifact,
    list_official_rtc_artifacts,
    require_artifact_verified,
)


def test_c2_catalog_has_real_verified_sha256_for_downloaded_official_artifacts() -> None:
    cgibs = require_artifact_verified("resolucao_cgibs_06_2026")
    assert cgibs.sha256 == "9ed7032ef9c25bbee51bdb5e90f60e1ad01a2bf56cb41a28221c3db7f61d419a"
    assert cgibs.size_bytes == 2_896_452
    assert cgibs.transmission_ready is False

    pl_zip = require_artifact_verified("pl_010i_v1_02_nfe")
    assert pl_zip.sha256 == "47816c411efac8b585e98d2f7526e9ccf30c96aa4824599f3684270adaf5f25b"
    assert pl_zip.size_bytes == 74_509
    assert pl_zip.bundled_entries_count == 29
    assert pl_zip.transmission_ready is False


def test_c2_ccredpres_original_does_not_grant_transmission() -> None:
    artifact = require_artifact_verified("tabela_ccredpres_nfe")
    assert artifact.status == "downloaded_verified"
    assert artifact.size_bytes == 32_574
    assert artifact.transmission_ready is False
    with pytest.raises(FiscalValidationError, match="desconhecido"):
        get_official_rtc_artifact("artefato-ausente")


def test_c2_verify_file_detects_tampering(tmp_path: Path) -> None:
    artifact = require_artifact_verified("pl_010i_v1_02_nfe")
    fake = tmp_path / "tampered.zip"
    fake.write_bytes(b"not-the-real-zip")
    with pytest.raises(FiscalValidationError, match="divergencia de SHA-256"):
        artifact.verify_file(fake)
    assert hashlib.sha256(fake.read_bytes()).hexdigest() != artifact.sha256


def test_c2_catalog_lists_all_tracked_artifacts() -> None:
    ids = {a.artifact_id for a in list_official_rtc_artifacts()}
    assert ids == {
        "resolucao_cgibs_06_2026", "pl_010i_v1_02_nfe",
        "tabela_ccredpres_nfe", "tabela_cclasstrib_ibs_cbs",
        "lc_214_2025_planalto", "decreto_12955_2026_cbs", "lei_15588_2026_is",
        "nt_2025_002_v1_61_cgibs", "ec_132_2023_planalto", "lc_227_2026_planalto",
        "portaria_rfb_635_2025_dou", "sefaz_go_in_1518_2022_cbenef",
        "nt_2026_013_rtc_is", "it_2026_004_is", "tabela_cclasstribis_nfe",
        "tabela_ncmis_nfe", "sefaz_rj_cbenef", "it_2025_002_v1_70_pdf",
        "sefaz_es_cbenef_20261112", "sefaz_rs_cbenef_20261214", "sefaz_rj_cbenef_20261204",
    }


def test_a13_a14_federal_benefits_present_and_non_transmissive() -> None:
    assert "RECAP" in PROGRAMS and "REINTEGRA" in PROGRAMS


def test_c2_packaged_original_compiles_without_switching_the_runtime(
    tmp_path: Path,
) -> None:
    from kordena_fiscal.xml import official_nfe_schema

    path = Path(official_nfe_schema.__file__).parent / "official" / "PL_010i_v1.02"
    original = path / "PL_010i_v1.02.zip"
    artifact = require_artifact_verified("pl_010i_v1_02_nfe")
    assert artifact.verify_file(original)
    with ZipFile(original) as archive:
        assert len(archive.infolist()) == artifact.bundled_entries_count
        archive.extractall(tmp_path)
    schema_root = tmp_path / "PL_010i_v1.02"
    events = sorted((schema_root / "Evento").glob("e[0-9]*.xsd"))
    assert len(events) == 20
    parser = etree.XMLParser(no_network=True, resolve_entities=False)
    for entry in [schema_root / "NFe/nfe_v4.00.xsd", *events]:
        etree.XMLSchema(etree.parse(str(entry), parser))
    assert not artifact.transmission_ready


def test_current_event_211110_validates_shape_not_payment(tmp_path: Path) -> None:
    from kordena_fiscal.xml import official_nfe_schema

    ns = "http://www.portalfiscal.inf.br/nfe"
    original = (
        Path(official_nfe_schema.__file__).parent / "official/PL_010i_v1.02/PL_010i_v1.02.zip"
    )
    assert require_artifact_verified("pl_010i_v1_02_nfe").verify_file(original)
    event_dir = "PL_010i_v1.02/Evento/"
    names = ["e211110_v1.00.xsd", "tiposBasico_v1.03.xsd"]
    with ZipFile(original) as archive:
        for name in names:
            (tmp_path / name).write_bytes(archive.read(event_dir + name))
    path = tmp_path / names[0]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        "b74f8949efdca0fcc20d0807f182686e81ba4bce065aaaafa6272752d528ba3f"
    )
    parser = etree.XMLParser(no_network=True, resolve_entities=False)
    schema = etree.XMLSchema(etree.parse(str(path), parser))
    detail = etree.fromstring(f"""
      <detEvento xmlns="{ns}" versao="1.00">
        <descEvento>Solicitação de Apropriação de crédito presumido</descEvento>
        <cOrgaoAutor>35</cOrgaoAutor><tpAutor>2</tpAutor><verAplic>teste</verAplic>
        <gCredPresOper nItem="1">
          <vBCCredPres>100.00</vBCCredPres><cCredPres>01</cCredPres>
          <gCBSCredPres><pCredPres>1.0000</pCredPres><vCredPres>1.00</vCredPres></gCBSCredPres>
        </gCredPresOper>
      </detEvento>
    """.encode(), parser)
    schema.assertValid(detail)
    detail.attrib.pop("versao")
    assert not schema.validate(detail)
    detail.set("versao", "1.00")
    # A declaração do catálogo não é um elemento inventável neste leiaute.
    etree.SubElement(detail, f"{{{ns}}}indDecPag").text = "1"
    assert not schema.validate(detail)


@pytest.mark.parametrize("author", ["1", "2"])
def test_event_211122_schema_accepts_cbs_per_return_item_but_not_duplicates(
    tmp_path: Path, author: str,
) -> None:
    """O detalhe XSD não prova autoria da NF-e nem autoriza crédito ou transporte."""
    from kordena_fiscal.xml import official_nfe_schema

    ns = "http://www.portalfiscal.inf.br/nfe"
    original = (
        Path(official_nfe_schema.__file__).parent / "official/PL_010i_v1.02/PL_010i_v1.02.zip"
    )
    assert require_artifact_verified("pl_010i_v1_02_nfe").verify_file(original)
    archive_dir = "PL_010i_v1.02/Evento/"
    event = "e211122_v1.00.xsd"
    with ZipFile(original) as archive:
        for name in (event, "tiposBasico_v1.03.xsd"):
            (tmp_path / name).write_bytes(archive.read(archive_dir + name))
    event_path = tmp_path / event
    assert hashlib.sha256(event_path.read_bytes()).hexdigest() == (
        "e78c362c9154319cd15550cd236bb35242a24c80268be3161507dd2e916c8568"
    )
    parser = etree.XMLParser(no_network=True, resolve_entities=False)
    schema = etree.XMLSchema(etree.parse(str(event_path), parser))
    description = (
        "Solicitação de Apropriação de Crédito de CBS relativo a bens recebidos "
        "em devolução de vendas anteriores a janeiro/2027"
    )
    detail = etree.fromstring(f"""
      <detEvento xmlns="{ns}" versao="1.00">
        <descEvento>{description}</descEvento>
        <cOrgaoAutor>35</cOrgaoAutor><tpAutor>{author}</tpAutor><verAplic>teste</verAplic>
        <gCreditoCBS nItem="2"><vCredCBS>12.50</vCredCBS></gCreditoCBS>
        <gCreditoCBS nItem="4"><vCredCBS>3.25</vCredCBS></gCreditoCBS>
      </detEvento>
    """.encode(), parser)
    schema.assertValid(detail)
    items = detail.findall(f"{{{ns}}}gCreditoCBS")
    items[1].set("nItem", "2")
    assert not schema.validate(detail)
    items[1].set("nItem", "4")
    amount = items[0][0]
    amount.text = "-0.01"
    assert not schema.validate(detail)
    amount.text = "12.50"
    amount.tag = f"{{{ns}}}vCredIBS"
    assert not schema.validate(detail)
    amount.tag = f"{{{ns}}}vCredCBS"
    detail.attrib.pop("versao")
    assert not schema.validate(detail)


def test_c2_received_is_artifacts_do_not_authorize_emission() -> None:
    for key in (
        "nt_2026_013_rtc_is", "it_2026_004_is", "tabela_cclasstribis_nfe",
        "tabela_ncmis_nfe", "it_2025_002_v1_70_pdf",
    ):
        artifact = require_artifact_verified(key)
        assert artifact.sha256 is not None
        assert artifact.transmission_ready is False
    with pytest.raises(FiscalValidationError, match="indisponivel"):
        require_artifact_verified("sefaz_rj_cbenef")
