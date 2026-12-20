"""Testes V4 de fechamento normativo oficial: A9 (cCredPres), A13/A14 e A15/C2 (cBenef GO/RJ)."""

from __future__ import annotations

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.federal_benefits import _PIS_COFINS_AFTER_2026
from kordena_fiscal.tax.rtc_cbenef_catalog import (
    load_official_cbenef_codes,
    validate_cbenef_for_uf,
)
from kordena_fiscal.tax.rtc_presumed_credits import (
    load_official_ccredpres_catalog,
    validate_official_ccredpres_eligibility,
)


def test_a9_official_ccredpres_catalog_has_all_13_svrs_codes() -> None:
    catalog = load_official_ccredpres_catalog()
    assert len(catalog) == 13
    assert set(catalog.keys()) == {f"{i:02d}" for i in range(1, 14)}
    e01 = validate_official_ccredpres_eligibility("01", "CBS")
    assert e01.via_event is True and e01.via_nf is False
    e04 = validate_official_ccredpres_eligibility("04", "IBS")
    assert e04.via_nf is True and e04.via_event is False
    with pytest.raises(FiscalValidationError, match="tributo"):
        validate_official_ccredpres_eligibility("01", "IPI")  # type: ignore[arg-type]
    with pytest.raises(FiscalValidationError, match="nao consta"):
        validate_official_ccredpres_eligibility("99", "CBS")
    with pytest.raises(FiscalValidationError, match="nao admite apropriacao de CBS"):
        validate_official_ccredpres_eligibility("07", "CBS")


def test_a13_a14_primary_source_proofs_are_recorded_without_auto_migration() -> None:
    for code in ("REIDI", "RECAP"):
        _, meta = _PIS_COFINS_AFTER_2026[code]
        assert meta["primary_source_verified"] is True
        assert meta["primary_source_sha256"] == (
            "3231d65e25816c6236a304acf3cd97c23c0d5a655166746e943f97179d9985ea"
        )
        assert meta["automatic_migration"] is False
    assert "XXXIV" in _PIS_COFINS_AFTER_2026["RECAP"][1]["revocation_provision"]
    _, reintegra = _PIS_COFINS_AFTER_2026["REINTEGRA"]
    assert "28-A" in reintegra["legal_act"]
    assert "lcp216" in reintegra["source"]
    assert "Lei 12.546/2011" in reintegra["revocation_provision"]
    assert reintegra["automatic_migration"] is False


def test_a15_c2_go_cbenef_validates_official_codes_and_unloaded_uf_fails_closed() -> None:
    go_codes = load_official_cbenef_codes("GO")
    assert len(go_codes) == 303
    assert validate_cbenef_for_uf("GO", "GO800001") == "GO800001"
    with pytest.raises(FiscalValidationError, match="nao consta"):
        validate_cbenef_for_uf("GO", "GO999999")
    # RJ tem índice próprio (test_r1_rtc_rj_cbenef_catalog.py); UF sem índice segue fechada.
    with pytest.raises(FiscalValidationError, match="fail-closed"):
        validate_cbenef_for_uf("MG", "MG000001")


def test_go_derived_index_rejects_tampered_bytes(tmp_path, monkeypatch) -> None:
    from kordena_fiscal.tax import rtc_cbenef_catalog

    artifact_id, original, digest = rtc_cbenef_catalog._UF_CATALOG_FILES["GO"]
    replacement = tmp_path / "go.json"
    replacement.write_bytes(original.read_bytes().replace(b"GO800001", b"GO999999", 1))
    monkeypatch.setitem(
        rtc_cbenef_catalog._UF_CATALOG_FILES, "GO", (artifact_id, replacement, digest),
    )
    with pytest.raises(FiscalValidationError, match="integridade"):
        load_official_cbenef_codes("GO")
