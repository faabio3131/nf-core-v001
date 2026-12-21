"""Santos shares verified GISS schema bytes, not municipal authorization."""

import hashlib
import json
from pathlib import Path

from lxml import etree

_ROOT = Path(__file__).resolve().parents[2]
_SANTOS = _ROOT / "contracts/official/santos/giss_v2_04/shared-schema-reference.json"
_SHARED = _ROOT / "contracts/official/guarulhos/giss_v2_04/shared-schema-manifest.json"


def test_santos_shared_xsd_reference_is_consultative() -> None:
    santos = json.loads(_SANTOS.read_text(encoding="utf-8"))
    shared = json.loads(_SHARED.read_text(encoding="utf-8"))
    assert santos["municipality_ibge"] == "3548500"
    assert shared["municipality_ibge"] == "3518800"
    assert santos["is_runtime_authority"] is False
    assert santos["wsdl_status"] == "requires_authenticated_municipal_contract"
    assert santos["source_archive_sha256"] == shared["source_archive_sha256"]
    assert santos["shared_manifest"] == _SHARED.relative_to(_ROOT).as_posix()
    assert santos["schema_count"] == len(shared["files"]) == 24


def test_santos_referenced_giss_schema_bytes_compile_offline() -> None:
    shared = json.loads(_SHARED.read_text(encoding="utf-8"))
    for resource in shared["files"]:
        path = _ROOT / resource["shared_path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == resource["sha256"]
        parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
        assert etree.XMLSchema(etree.parse(str(path), parser)) is not None
