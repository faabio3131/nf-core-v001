"""Certification inventory must be identical to the executable registry projection."""

import hashlib
import json
from pathlib import Path

import pytest

from kordena_fiscal.runtime.bling_universal import BLING_KEY, bling_native_registry
from kordena_fiscal.web.erp_center import contracts

ROOT = Path(__file__).resolve().parents[2]


def test_erp15_matrix():
    matrix = json.loads((ROOT / "docs/audit/erp15_capabilities.json").read_bytes())
    assert matrix["schema"] == "nfcore.erp15/capabilities-v1"
    assert matrix["commercial_release"] is False
    native = bling_native_registry().require(BLING_KEY)
    assert matrix["bling"]["operations"] == sorted(op.operation_id for op in native.operations)
    assert matrix["bling"]["manifest_sha256"] == native.manifest_sha256
    assert matrix["bling"]["version"] == BLING_KEY.product_version
    assert matrix["portal"] == contracts()
    assert len({row["name"] for row in matrix["portal"]}) == 12
    root = ROOT / "src/kordena_fiscal/integrations/erp_contracts"
    pins = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.glob("*.json")}
    assert pins == matrix["pins"]
    assert len([k for k in pins if k.endswith("-sandbox.json")]) == 8


@pytest.mark.parametrize("case", ["missing", "skip", "xfail", "deselected", "partial"])
def test_incomplete_evidence_never_qualifies(case):
    import runpy
    from types import SimpleNamespace

    script = runpy.run_path(str(ROOT / "scripts/certify_erp15.py"))
    evidence = script["Evidence"]()
    evidence.selected = {"module::" + name for name in script["JOURNEYS"].values()}
    evidence.passed = evidence.selected.copy()
    assert evidence.result()["passed"] == len(evidence.selected)
    if case == "missing":
        evidence.selected.remove(evidence.passed.pop())
    elif case == "partial":
        evidence.passed.pop()
    elif case == "deselected":
        evidence.pytest_deselected(["case"])
    elif case == "skip":
        evidence.pytest_runtest_logreport(SimpleNamespace(passed=False))
    else:
        evidence.pytest_runtest_logreport(SimpleNamespace(passed=True, wasxfail="pending"))
    with pytest.raises(RuntimeError):
        evidence.result()
