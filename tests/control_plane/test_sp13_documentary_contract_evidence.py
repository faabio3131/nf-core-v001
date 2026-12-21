"""Documentary evidence does not replace the national scope or runtime authority."""

import json
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_EVIDENCE = _ROOT / "docs/coverage/NFCORE_SP13_DOCUMENTARY_CONTRACT_EVIDENCE_2026-12-21.json"
_NATIONAL = _ROOT / "src/kordena_fiscal/runtime/official/national_expansion_20261221.json"


def test_sp13_is_a_documentary_subset_of_certified_national_scope() -> None:
    evidence = json.loads(_EVIDENCE.read_text(encoding="utf-8"))
    national = json.loads(_NATIONAL.read_text(encoding="utf-8"))
    assert evidence["is_runtime_authority"] is False
    assert national["is_runtime_authority"] is False
    group = next(row for row in national["groups"] if row["uf"] == "SP")
    assert group["document_status"] == "requires_br_network_check"
    rows = evidence["municipalities"]
    codes = [row["ibge"] for row in rows]
    assert len(codes) == len(set(codes)) == 13
    assert set(codes) <= set(group["municipality_codes"])
    assert set(codes) == {
        "3505708", "3547304", "3534401", "3525904", "3523909", "3518701",
        "3548500", "3518800", "3551009", "3556206", "3527306", "3545209", "3531803",
    }
    assert all(row["external_pending"].strip() for row in rows)


def test_evidence_records_empty_folders_and_cross_dossiers_without_promotion() -> None:
    rows = json.loads(_EVIDENCE.read_text(encoding="utf-8"))["municipalities"]
    by_code = {row["ibge"]: row for row in rows}
    assert sum(row["folder_file_count"] == 0 for row in rows) == 6
    assert by_code["3548500"]["related_dossier_file_count"] == 16
    assert by_code["3518800"]["related_dossier_file_count"] == 12
    assert "PF" in by_code["3527306"]["channel_hint"]
    assert len([row for row in rows if row["verified_xml_artifacts"]]) == 4
    artifacts = [a for row in rows for a in row["verified_xml_artifacts"]]
    assert len(artifacts) == len({a["sha256"] for a in artifacts}) == 5
    for artifact in artifacts:
        assert set(artifact) == {"filename", "bytes", "sha256", "xml_root"}
        assert artifact["bytes"] > 0
        assert re.fullmatch(r"[a-f0-9]{64}", artifact["sha256"])
        assert artifact["xml_root"] == (
            "application" if artifact["filename"].endswith(".wadl") else "definitions"
        )
    assert all(set(row) == {
        "ibge", "channel_hint", "folder_file_count", "related_dossier_file_count",
        "verified_xml_artifacts", "external_pending",
    } for row in rows)
