"""Documentary-only coverage availability and cross-reference invariants."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_sp_mg_consolidated_availability() -> None:
    lot = json.loads(
        (ROOT / "contracts/official/drive_sp_mg_20261221/availability_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    source = json.loads((ROOT / lot["source_manifest"]).read_text(encoding="utf-8"))
    catalog = json.loads(
        (ROOT / "src/kordena_fiscal/runtime/official/national_municipal_evidence_20261221.json")
        .read_text(encoding="utf-8")
    )
    assert lot["is_runtime_authority"] is False
    rows = lot["municipalities"]
    expected = {
        row["ibge"]: row for row in catalog["municipalities"] if row["uf"] in {"SP", "MG"}
    }
    assert len(rows) == len(expected) == 43
    assert {row["ibge"] for row in rows} == set(expected)
    assert len({row["ibge"] for row in rows}) == 43
    pending = [r for r in rows if r["drive_declared_status"] == "pending"]
    assert len(pending) == 24
    assert all(r["external_gap"] for r in pending)
    assert sum(not r["visible_file_count"] for r in rows) == 21
    assert sum(not r["visible_file_count"] for r in pending) == 10
    assert lot["counts"]["promotions"] == 0
    valid_hashes = set(source["other_original_hashes"])
    valid_hashes.update(r["sha256"] for r in source["municipal_sources"])
    valid_hashes.add(source["national_archive"]["sha256"])
    primary_entries = 0
    shared_entries = 0
    all_entries = []
    for record in rows:
        assert record["is_runtime_authority"] is False
        assert record["catalog_document_status"] == expected[record["ibge"]]["document_status"]
        assert record["visible_file_count"] == len(record["files"])
        primary_entries += len(record["files"])
        all_entries.extend(record["files"])
        for reference in record["cross_references"]:
            entries = reference.get("files", [])
            shared_entries += len(entries)
            all_entries.extend(entries)
    for folder in lot["common_folders"]:
        primary_entries += len(folder["files"])
        all_entries.extend(folder["files"])
    assert primary_entries == lot["counts"]["primary_folder_entries"] == 140
    assert shared_entries == lot["counts"]["shared_dossier_entries"] == 30
    assert len(all_entries) == 170
    for entry in all_entries:
        assert entry["is_runtime_authority"] is False
        assert entry["match_scope"] == "filename_only_not_rehashed"
        assert set(entry["matching_manifest_sha256"]) <= valid_hashes
    assert sum(bool(x["matching_manifest_sha256"]) for x in all_entries) == 160
