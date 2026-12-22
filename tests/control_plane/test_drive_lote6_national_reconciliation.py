import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "contracts/official/drive_lote6_20261222/reconciliation_manifest.json"
CATALOG = "src/kordena_fiscal/runtime/official/national_expansion_20261221.json"
EVIDENCE = "src/kordena_fiscal/runtime/official/national_municipal_evidence_20261221.json"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_lote6_exact_partition_and_no_authority():
    summary = read_json(MANIFEST)
    catalog = read_json(CATALOG)
    evidence = read_json(EVIDENCE)
    expected = {
        code: (g["uf"], g["document_status"])
        for g in catalog["groups"]
        for code in g["municipality_codes"]
    }
    actual = {}
    for lot in summary["source_lots"]:
        manifest = read_json(lot["manifest"])
        assert manifest["is_runtime_authority"] is False
        assert len(manifest["municipalities"]) == lot["municipalities"]
        for row in manifest["municipalities"]:
            assert row["ibge"] not in actual
            assert row["is_runtime_authority"] is False
            status = row.get("document_status", row.get("catalog_document_status"))
            actual[row["ibge"]] = (row["uf"], status)
    assert actual == expected
    assert len(actual) == len(evidence["municipalities"]) == 298
    assert {r["ibge"] for r in evidence["municipalities"]} == actual.keys()
    assert all(
        (r["uf"], r["document_status"]) == actual[r["ibge"]]
        and r["is_runtime_authority"] is False
        for r in evidence["municipalities"]
    )
    assert all(x["is_runtime_authority"] is False for x in (summary, catalog, evidence))
    assert summary["document_status_counts"] == Counter(s for _, s in actual.values())
    assert summary["catalog_counts"] == {
        "municipalities": len(actual),
        "ufs": len({uf for uf, _ in actual.values()}),
        "groups": len(catalog["groups"]),
    }
    for uf, counts in summary["by_uf"].items():
        assert counts["total"] == sum(u == uf for u, _ in actual.values())
        for status in summary["document_status_counts"]:
            assert counts[status] == sum(
                (u, s) == (uf, status) for u, s in actual.values()
            )
    assert set(summary["by_uf"]) == {uf for uf, _ in actual.values()}


def test_lote6_evidence_and_inventory_counts():
    summary = read_json(MANIFEST)
    evidence = read_json(EVIDENCE)["municipalities"]
    fields = summary["operational_fields_present"]
    assert fields == {
        field: sum(r[field] is not None for r in evidence) for field in fields
    }
    assert summary["municipalities_with_primary_evidence"] == sum(
        bool(r["primary_evidence"]) for r in evidence
    )
    assert summary["primary_evidence_occurrences"] == sum(
        len(r["primary_evidence"]) for r in evidence
    )
    assert summary["all_six_fields_present"] == sum(
        all(r[f] is not None for f in fields) for r in evidence
    )
    inventory = read_json(summary["original_inventory"]["manifest"])
    records = inventory["other_original_records"]
    assert len(records) == len({r["sha256"] for r in records}) == 101
    assert {r["sha256"] for r in records} == set(inventory["other_original_hashes"])
    assert all(r["is_runtime_authority"] is False for r in records)
    assert inventory["curation_reconciliation"]["reviewed_or_inventoried"] == 91
    assert inventory["curation_reconciliation"]["quarantined"] == 10
    archive = read_json(summary["schema_archive"]["manifest"])
    assert len({r["sha256"] for r in archive["distinct_xsds"]}) == 87
    assert Counter(r["status"] for r in archive["distinct_xsds"]) == {
        "archived_document_only": 74,
        "already_in_repository": 12,
        "quarantined_dtd_entity": 1,
    }


def test_lote6_materialized_document_bytes():
    summary = read_json(MANIFEST)
    inventory = read_json(summary["original_inventory"]["manifest"])
    archive = read_json(summary["schema_archive"]["manifest"])
    residuals = read_json(summary["residual_evidence"]["manifest"])
    assert len(residuals["residual_evidences"]) == 11
    assert len(inventory["national_archive"]["files"]) == 10
    for row in residuals["residual_evidences"] + inventory["national_archive"]["files"]:
        assert hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest() == row["sha256"]
    for row in archive["distinct_xsds"]:
        if row["status"] == "quarantined_dtd_entity":
            assert row["repository_path"] is None
        else:
            payload = (ROOT / row["repository_path"]).read_bytes()
            assert hashlib.sha256(payload).hexdigest() == row["sha256"]


def test_lote6_preserves_integrated_municipal_confirmation_reference():
    summary = read_json(MANIFEST)
    reference = summary["confirmations_reference"]
    content = (ROOT / reference["path"]).read_text(encoding="utf-8")
    assert reference["pr"] == 736
    assert reference["status"] == "documentary_confirmation_only"
    assert len(reference["municipality_codes"]) == 5
    assert all(c in content for c in reference["municipality_codes"])
