"""Cross-check documentary queue dispositions against immutable source manifests."""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL = ROOT / "contracts/official"


def test_consolidated_drive_curation() -> None:
    base = json.loads((OFFICIAL / "drive_20261221/manifest.json").read_text(encoding="utf-8"))
    priority = json.loads(
        (OFFICIAL / "drive_sp_mg_20261221/giss_servicos_tomados/manifest.json").read_text(
            encoding="utf-8"
        )
    )
    remaining = json.loads(
        (OFFICIAL / "drive_20261221_remaining/manifest.json").read_text(encoding="utf-8")
    )
    records = base["other_original_records"]
    hashes = {row["sha256"] for row in records}
    assert len(records) == len(hashes) == 101
    assert hashes == set(base["other_original_hashes"])
    p = {r["sha256"]: r for r in priority["records"]}
    q = {r["sha256"]: r for r in remaining["records"]}
    assert len(p) == 24 and len(q) == 54
    assert not p.keys() & q.keys()
    assert p.keys() | q.keys() <= hashes
    assert all(row["is_runtime_authority"] is False for row in records)
    for row in records:
        sha = row["sha256"]
        assert row["curation_evidence"]["sha256"] == sha
        assert row["curation_status"] != "awaiting_curation"
        if sha == remaining["priority_decree"]["sha256"]:
            assert row["curation_status"] == remaining["priority_decree"]["status"]
            assert row["curation_evidence"]["source_pr"] == 724
        elif sha in q:
            assert row["curation_status"] == q[sha]["status"]
            assert row["curation_evidence"]["source_pr"] == 724
        elif sha in p:
            assert row["curation_status"] == p[sha]["status"]
            assert row["curation_evidence"]["source_pr"] == 723
        else:
            assert row["curation_evidence"]["source_pr"] == 722
        assert (row["status"] == "excluido_sensivel") == (
            row["curation_status"] == "quarantine_potential_pii"
        )

    summary = base["other_original_records_summary"]
    assert Counter(r["curation_status"] for r in records) == summary["by_curation_status"]
    assert Counter(r["status"] for r in records) == summary["by_status"]
    assert summary["by_curation_status"]["quarantine_potential_pii"] == 10
    assert summary["documentary_reviewed_priority"] == 42
    assert summary["quarantined_priority"] == 5
    assert summary["unclassified"] == 0
    assert base["curation_reconciliation"]["is_runtime_authority"] is False
    assert base["curation_reconciliation"]["municipal_promotions"] == 0
