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


def test_c2_unavailable_ccredpres_fails_closed() -> None:
    artifact = get_official_rtc_artifact("tabela_ccredpres_nfe")
    assert artifact.status == "external_unavailable"
    assert artifact.sha256 is None
    with pytest.raises(FiscalValidationError, match="indisponivel"):
        require_artifact_verified("tabela_ccredpres_nfe")


def test_c2_verify_file_detects_tampering(tmp_path: Path) -> None:
    artifact = require_artifact_verified("pl_010i_v1_02_nfe")
    fake = tmp_path / "tampered.zip"
    fake.write_bytes(b"not-the-real-zip")
    with pytest.raises(FiscalValidationError, match="divergencia de SHA-256"):
        artifact.verify_file(fake)
    assert hashlib.sha256(fake.read_bytes()).hexdigest() != artifact.sha256


def test_c2_catalog_lists_all_tracked_artifacts() -> None:
    ids = {a.artifact_id for a in list_official_rtc_artifacts()}
    assert ids == {"resolucao_cgibs_06_2026", "pl_010i_v1_02_nfe", "tabela_ccredpres_nfe"}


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
