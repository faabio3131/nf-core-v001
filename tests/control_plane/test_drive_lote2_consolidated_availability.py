import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "contracts/official/drive_lote2_20261221/availability_manifest.json"
CATALOG = ROOT / "src/kordena_fiscal/runtime/official/national_expansion_20261221.json"


def test_lote2_documentary_catalog_reconciliation():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    groups = catalog["groups"]
    expected = {
        (group["uf"], group["wave"], code): group["document_status"]
        for group in groups
        if group["uf"] in {"ES", "RJ", "PR", "SC", "RS"}
        for code in group["municipality_codes"]
    }
    rows = data["municipalities"]
    actual = {
        (row["uf"], row["wave"], row["ibge"]): row["document_status"]
        for row in rows
    }
    assert len(rows) == len(actual) == 80
    assert actual == expected
    assert data["is_runtime_authority"] is False
    assert all(row["is_runtime_authority"] is False for row in rows)
    assert all(len(row["source_reports"]) == 2 for row in rows)
    assert all(
        report["ibge_mentioned"] or report["municipality_name_mentioned"]
        for row in rows
        for report in row["source_reports"]
    )
    assert data["summary"]["municipalities_newly_closed"] == 0
    assert len({code for group in groups for code in group["municipality_codes"]}) == 298
    assert len({group["uf"] for group in groups}) == 27
    assert len(groups) == 38


def test_lote2_residual_materialization_and_quarantine():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = data["residual_evidences"]
    assert len(rows) == len({row["sha256"] for row in rows}) == 11
    for row in rows:
        assert row["is_runtime_authority"] is False
        if row["status"] == "materialized_documentary":
            path = ROOT / row["path"]
            assert path.is_file()
            assert path.stat().st_size == row["size_bytes"]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        else:
            assert row["status"] == "pending_original_materialization"
            assert row["path"] is None
    materialized = sum(row["path"] is not None for row in rows)
    assert data["summary"]["residual_materialized"] == materialized
    assert data["summary"]["residual_pending"] == 11 - materialized
    assert materialized == 11
    assert data["summary"]["residual_pending"] == 0
    assert all(row["hash_basis"] == "recomputed_current_bytes" for row in rows)
    assert all(item["status"] == "revalidated_bytes" for item in data["source_archives"])
    assert any(
        item["filename"] == "NFSe_XSD_RTC_v1-00-20251210.zip"
        for item in data["quarantine"]
    )
