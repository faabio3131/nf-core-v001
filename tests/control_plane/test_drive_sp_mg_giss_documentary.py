"""Offline evidence checks for the GISS municipal documentary package."""
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "contracts/official/drive_sp_mg_20261221/giss_servicos_tomados/manifest.json"


def test_giss_documents_traceability_and_offline_compile():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["is_runtime_authority"] is False
    assert len(data["records"]) == 24
    assert len({row["sha256"] for row in data["records"]}) == 24
    assert all(row["is_runtime_authority"] is False for row in data["records"])
    for key in ("archive_giss_servicos_tomados", "archive_giss_servicos_prestados"):
        with TemporaryDirectory() as folder:
            work = Path(folder)
            for entry in data[key]["files"]:
                source = ROOT / entry["path"]
                assert hashlib.sha256(source.read_bytes()).hexdigest() == entry["sha256"]
                shutil.copyfile(source, work / entry["filename"])
            for entry in data[key]["files"]:
                parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
                doc = etree.parse(str(work / entry["filename"]), parser)
                try:
                    etree.XMLSchema(doc)
                except etree.XMLSchemaParseError as exc:
                    assert entry.get("status") == "documentary_compile_failure"
                    assert "tcCompNfse" in str(exc)
                else:
                    assert entry.get("status") != "documentary_compile_failure"
