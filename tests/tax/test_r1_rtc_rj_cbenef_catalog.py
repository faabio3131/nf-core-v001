"""Índice cBenef do RJ (tabela da SEFAZ-RJ atualizada em 04/12/2026).

O índice é só documental: confere se o código existe na tabela estadual.
Não confere CST nem vigência, e não autoriza emissão.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from pypdf import PdfReader

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax import rtc_cbenef_catalog
from kordena_fiscal.tax.rtc_cbenef_catalog import (
    load_official_cbenef_codes,
    validate_cbenef_for_uf,
)
from kordena_fiscal.tax.rtc_official_artifacts import require_artifact_verified

_TAX_DIR = Path(rtc_cbenef_catalog.__file__).resolve().parent
_PDF = _TAX_DIR / "official" / "rtc_tables" / "cBenef_RJ_20261204.pdf"
_INDEX = _TAX_DIR / "official" / "cbenef_rj_20261204.json"

# Constam da Portaria SUCIEF 65/2019 (tabela 5.2 da EFD), mas não da tabela de 04/12/2026.
_PORTARIA_ONLY = (
    "RJ801468", "RJ801469", "RJ805460", "RJ805461", "RJ805462", "RJ805463",
    "RJ808466", "RJ818468", "RJ818469",
)


def _pdf_lines() -> list[str]:
    reader = PdfReader(_PDF)
    return [line for page in reader.pages for line in (page.extract_text() or "").splitlines()]


def test_rj_bundled_pdf_is_the_verified_copy() -> None:
    artifact = require_artifact_verified("sefaz_rj_cbenef_20261204")
    assert artifact.verify_file(_PDF)
    assert artifact.transmission_ready is False
    assert artifact.source_url == "https://portal.fazenda.rj.gov.br/dfe/beneficios-fiscais/"
    with pytest.raises(FiscalValidationError, match="indisponivel"):
        require_artifact_verified("sefaz_rj_cbenef")


def test_rj_index_is_exactly_what_the_pdf_lists() -> None:
    lines = _pdf_lines()
    assert lines[0].strip() == "Tabela atualizada em 04 de dezembro de 2026"
    rows = [m[1] for line in lines if (m := re.match(r"^(RJ[0-9]{6})\b", line))]
    # Nenhum código aparece fora do início de linha (não há código perdido no meio do texto).
    assert len(re.findall(r"RJ[0-9]{6}", "\n".join(lines))) == len(rows) == 652
    index = json.loads(_INDEX.read_bytes())
    assert index["codes"] == sorted(set(rows))
    assert index["codes_count"] == 650
    assert index["source_sha256"] == hashlib.sha256(_PDF.read_bytes()).hexdigest()


def test_rj_validates_listed_codes_and_refuses_unlisted() -> None:
    codes = load_official_cbenef_codes("RJ")
    assert len(codes) == 649
    assert validate_cbenef_for_uf("RJ", "RJ801137") == "RJ801137"
    assert validate_cbenef_for_uf("rj", " RJ801001 ") == "RJ801001"
    with pytest.raises(FiscalValidationError, match="nao consta"):
        validate_cbenef_for_uf("RJ", "RJ999999")
    with pytest.raises(FiscalValidationError, match="nao consta"):
        validate_cbenef_for_uf("RJ", "GO800001")


@pytest.mark.parametrize("code", _PORTARIA_ONLY)
def test_rj_codes_only_in_portaria_65_stay_out(code: str) -> None:
    with pytest.raises(FiscalValidationError, match="nao consta"):
        validate_cbenef_for_uf("RJ", code)


def test_rj805216_is_blocked_because_its_source_date_does_not_exist() -> None:
    line = next(line for line in _pdf_lines() if line.startswith("RJ805216"))
    assert "31/02/2021" in line
    assert "RJ805216" not in load_official_cbenef_codes("RJ")
    with pytest.raises(FiscalValidationError, match="bloqueado para revisao"):
        validate_cbenef_for_uf("RJ", "RJ805216")


def _swap_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: dict) -> None:
    raw = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode()
    replacement = tmp_path / "rj.json"
    replacement.write_bytes(raw)
    artifact_id, _, _ = rtc_cbenef_catalog._UF_CATALOG_FILES["RJ"]
    monkeypatch.setitem(
        rtc_cbenef_catalog._UF_CATALOG_FILES, "RJ",
        (artifact_id, replacement, hashlib.sha256(raw).hexdigest()),
    )


def test_rj_index_rejects_tampered_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    artifact_id, original, digest = rtc_cbenef_catalog._UF_CATALOG_FILES["RJ"]
    replacement = tmp_path / "rj.json"
    replacement.write_bytes(original.read_bytes().replace(b"RJ801137", b"RJ999999", 1))
    monkeypatch.setitem(
        rtc_cbenef_catalog._UF_CATALOG_FILES, "RJ", (artifact_id, replacement, digest),
    )
    with pytest.raises(FiscalValidationError, match="integridade"):
        load_official_cbenef_codes("RJ")


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p["review_blocked"].update({"RJ999999": "fora da fonte"}),
        lambda p: p["review_blocked"].update({"RJ805216": " "}),
        lambda p: p.update({"review_blocked": ["RJ805216"]}),
        lambda p: p.update({"source_sha256": "0" * 64}),
        lambda p: p["codes"].append("RJ999999"),
    ],
    ids=["blocked-outside-source", "blocked-without-reason", "blocked-not-mapping",
         "other-source", "extra-code"],
)
def test_rj_index_structure_is_checked_even_with_a_matching_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change,
) -> None:
    payload = json.loads(_INDEX.read_bytes())
    change(payload)
    _swap_index(tmp_path, monkeypatch, payload)
    with pytest.raises(FiscalValidationError, match="estrutura"):
        validate_cbenef_for_uf("RJ", "RJ801137")
