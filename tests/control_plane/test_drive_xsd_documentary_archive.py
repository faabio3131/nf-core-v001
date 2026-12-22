"""Documentary invariants; no integration with runtime schema selection."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "contracts/official/drive_20261221_schema_archive"


def test_documentary_xsd_archive_integrity() -> None:
    manifest = json.loads((ARCHIVE / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["is_runtime_authority"] is False
    records = {r["sha256"]: r for r in manifest["distinct_xsds"]}
    counts = manifest["counts"]
    assert len(records) == len(manifest["distinct_xsds"]) == counts["distinct_hashes"]
    assert len(manifest["archives"]) == counts["archive_count"]
    statuses = Counter(r["status"] for r in records.values())
    assert statuses == {
        "archived_document_only": counts["archived_document_only"],
        "already_in_repository": counts["already_in_repository"],
        "quarantined_dtd_entity": counts["quarantined_dtd_entity"],
    }
    used = set()
    checks: Counter[str] = Counter()
    occurrences = 0
    for archive in manifest["archives"]:
        assert archive["is_runtime_authority"] is False
        for member in archive["members"]:
            assert member["is_runtime_authority"] is False
            used.add(member["sha256"])
            checks[member["offline_compilation"]] += 1
            occurrences += 1
    assert used == set(records)
    assert checks == counts["offline_compilation_occurrences"]
    assert occurrences == counts["member_occurrences"]

    new_paths = set()
    for record in records.values():
        assert record["is_runtime_authority"] is False
        if record["status"] == "quarantined_dtd_entity":
            assert record["repository_path"] is None
            continue
        path = ROOT / record["repository_path"]
        assert path.resolve().is_relative_to(ROOT.resolve())
        content = path.read_bytes()
        assert hashlib.sha256(content).hexdigest() == record["sha256"]
        assert len(content) == record["bytes"]
        assert b"<!DOCTYPE" not in content.upper()
        assert b"<!ENTITY" not in content.upper()
        assert ElementTree.fromstring(content).tag == "{http://www.w3.org/2001/XMLSchema}schema"
        if record["status"] == "archived_document_only":
            assert path == ARCHIVE / "blobs" / (record["sha256"] + ".xsd")
            new_paths.add(path)
    assert new_paths == set((ARCHIVE / "blobs").glob("*.xsd"))
