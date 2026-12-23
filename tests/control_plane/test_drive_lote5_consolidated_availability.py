import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "contracts/official/drive_lote5_20261222/availability_manifest.json"
CATALOG = ROOT / "src/kordena_fiscal/runtime/official/national_expansion_20261221.json"
EVIDENCE = ROOT / "src/kordena_fiscal/runtime/official/national_municipal_evidence_20261221.json"


def test_lote5_catalog_and_no_runtime_authority():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    groups = json.loads(CATALOG.read_text(encoding="utf-8"))["groups"]
    expected = {
        (g["uf"], g["wave"], code): g["document_status"]
        for g in groups
        if g["uf"] in {"AC", "AM", "AP", "PA", "RO", "RR", "TO"}
        for code in g["municipality_codes"]
    }
    rows = data["municipalities"]
    actual = {
        (r["uf"], r["wave"], r["ibge"]): r["document_status"]
        for r in rows
    }
    assert len(rows) == len(actual) == 42
    assert actual == expected
    assert data["is_runtime_authority"] is False
    assert all(r["is_runtime_authority"] is False for r in rows)
    assert all(len(r["source_reports"]) == 2 for r in rows)
    assert all(
        s["ibge_mentioned"] or s["municipality_name_mentioned"]
        for r in rows
        for s in r["source_reports"]
    )
    assert sum(r["document_status"] == "docs_audited" for r in rows) == 6
    assert sum(r["document_status"] == "docs_ready_audit_pending" for r in rows) == 12
    assert sum(r["document_status"] == "requires_br_network_check" for r in rows) == 24
    assert all(
        r["uf"] in {"AC", "AP", "RO", "RR"}
        for r in rows
        if r["document_status"] == "requires_br_network_check"
    )
    assert len({code for g in groups for code in g["municipality_codes"]}) == 298
    assert len({g["uf"] for g in groups}) == 27
    assert len(groups) == 38


def test_lote5_review_does_not_invent_originals_or_operational_fields():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    evidence = {
        r["ibge"]: r
        for r in json.loads(EVIDENCE.read_text(encoding="utf-8"))["municipalities"]
    }
    assert len(data["common_folders"]) == 7
    assert all(not r["direct_files"] for r in data["municipalities"])
    assert all(r["visible_files"] == 0 for r in data["common_folders"])
    assert data["summary"]["folders"] == 49
    assert data["summary"]["source_native_reports"] == 14
    assert data["summary"]["visible_original_occurrences"] == 0
    assert data["summary"]["newly_closed"] == 0
    for row in data["municipalities"]:
        existing = evidence[row["ibge"]]
        assert row["primary_evidence_count_existing"] == len(existing["primary_evidence"])
        assert row["verified_operational_fields_at_existing_catalog"] == {
            field: existing[field] is not None
            for field in ("provider_nfse", "rps_series", "rps_type", "rounding_rule",
                          "cancellation_window", "dual_routing")
        }
