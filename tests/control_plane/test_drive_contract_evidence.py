"""Integrity checks for documentary-only source contracts."""

import hashlib
import json
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "contracts/official/drive_20261221/manifest.json"


def test_drive_contract_hashes_and_documentary_boundary():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["is_runtime_authority"] is False
    entries = data["municipal_sources"] + data["national_archive"]["files"]
    for entry in entries:
        path = ROOT / entry["path"]
        assert path.is_relative_to(MANIFEST.parent)
        content = path.read_bytes()
        assert hashlib.sha256(content).hexdigest() == entry["sha256"]
        parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
        root = etree.fromstring(content, parser)
        assert not root.getroottree().docinfo.doctype
    assert all(item["is_runtime_authority"] is False for item in data["municipal_sources"])


def test_national_1_02_schema_compiles_offline():
    folder = MANIFEST.parent / "national_1_02"
    for filename in (
        "DPS_v1.02.xsd",
        "NFSe_v1.02.xsd",
        "evento_v1.02.xsd",
        "pedRegEvento_v1.02.xsd",
        "CNC_v1.00.xsd",
    ):
        parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
        etree.XMLSchema(etree.parse(str(folder / filename), parser))


def test_drive_documentary_closure_preserves_pending_municipalities():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    status = data["drive_documentary_closure"]
    assert len(status["sp"]) == 7
    assert len(status["mg"]) == 12
    assert len(status["sp_pending"]) == 16
    assert len(status["mg_pending"]) == 8
    assert not set(status["sp"]) & set(status["sp_pending"])
    assert not set(status["mg"]) & set(status["mg_pending"])

def test_unpublished_originals_have_traceable_metadata():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    records = data["other_original_records"]
    assert len(records) == 101
    assert {row["sha256"] for row in records} == set(data["other_original_hashes"])
    assert len({row["sha256"] for row in records}) == len(records)
    priorities = {}
    for row in records:
        group = row["priority_group"]
        priorities[group] = priorities.get(group, 0) + 1
        assert row["package"] and row["filename"] and row["doc_type"]
        assert row["is_runtime_authority"] is False
        assert row["status"] in {
            "pendente_sp_mg", "pendente_outras_ufs", "excluido_sensivel"
        }
        if group != "shared_national":
            assert len(row["municipality"]["ibge"]) == 7
            assert row["municipality"]["name"]
        for alias in row["duplicate_sources"]:
            assert alias["status"] == "duplicado"
            assert alias["sha256"] == row["sha256"]
    assert priorities == {
        "pending_sp_mg": 47,
        "sp_mg_closed": 33,
        "shared_national": 17,
        "other_ufs": 4,
    }
    assert sum(len(row["duplicate_sources"]) for row in records) == 35
