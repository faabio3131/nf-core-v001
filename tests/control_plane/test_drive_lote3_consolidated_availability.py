import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "contracts/official/drive_lote3_20261222/availability_manifest.json"
CATALOG = ROOT / "src/kordena_fiscal/runtime/official/national_expansion_20261221.json"
PRIOR = ROOT / "contracts/official/drive_20261221/manifest.json"


def test_lote3_reconciles_catalog_without_promoting_authority():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    groups = json.loads(CATALOG.read_text(encoding="utf-8"))["groups"]
    expected = {
        (group["uf"], group["wave"], code): group["document_status"]
        for group in groups
        if group["uf"] in {"GO", "MT", "MS", "DF"}
        for code in group["municipality_codes"]
    }
    rows = data["municipalities"]
    actual = {
        (row["uf"], row["wave"], row["ibge"]): row["document_status"]
        for row in rows
    }
    assert len(rows) == len(actual) == 49
    assert actual == expected
    assert data["is_runtime_authority"] is False
    assert all(row["is_runtime_authority"] is False for row in rows)
    assert all(len(row["source_reports"]) == 2 for row in rows)
    assert all(
        report["ibge_mentioned"] or report["municipality_name_mentioned"]
        for row in rows
        for report in row["source_reports"]
    )
    assert data["summary"]["docs_ready_audit_pending"] == 48
    assert data["summary"]["requires_br_network_check"] == 1
    assert data["summary"]["newly_closed"] == 0
    assert len({code for group in groups for code in group["municipality_codes"]}) == 298
    assert len({group["uf"] for group in groups}) == 27
    assert len(groups) == 38


def test_lote3_direct_listing_and_prior_hashes():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prior = json.loads(PRIOR.read_text(encoding="utf-8"))["other_original_records"]
    folders = [f for row in data["municipalities"] for f in row["folders"]]
    files = [f for folder in folders for f in folder["visible_files"]]
    assert len(folders) + len(data["common_folders"]) == 54
    empty = sum(not folder["visible_files"] for folder in folders)
    empty += sum(not folder["visible_files"] for folder in data["common_folders"])
    assert empty == data["summary"]["folders_no_direct_files"] == 49
    assert len(files) == 6
    originals = [f for f in files if f["sha256"] is not None]
    assert len(originals) == 2
    assert all(
        f["status"] == "prior_manifest_hash_revalidated_original_not_materialized"
        for f in originals
    )
    assert all(
        any(r["filename"] == f["filename"] and r["sha256"] == f["sha256"] for r in prior)
        for f in originals
    )
    assert sum(f["doc_type"] == "native_report_reference" for f in files) == 4


def test_lote3_reuses_campo_grande_original_from_lote2():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    reference = data["cross_lot_reference"]
    path = ROOT / reference["path"]
    assert reference["ibge"] == "5002704"
    assert reference["is_runtime_authority"] is False
    assert path.is_file()
    assert path.stat().st_size == reference["size_bytes"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == reference["sha256"]
