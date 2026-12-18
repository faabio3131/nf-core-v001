"""R1-RTC C3: an ERP return stays a fact tied to its original sale.

The ERP Universal boundary carries facts only. A return that reaches NFCore
from an ERP must point to the original record and lines, may only reduce the
order, and may not carry any rate, CST, cClassTrib or IBS/CBS amount, so the
tax treatment of a 2027 return of a 2026 sale is decided by NFCore at the
original competence (A5, C1), never by the ERP.
"""

from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
from typing import Any

import pytest

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_mapping import _FORBIDDEN_FIELDS

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = json.loads(
    (ROOT / "contracts" / "erp" / "v1" / "examples" / "wire-fixtures.json").read_text("utf-8")
)
RETURN = next(e for e in FIXTURE["envelopes"] if e["record"]["kind"] == "adjustment")
SRC = ROOT / "src" / "kordena_fiscal"


def _return() -> dict[str, Any]:
    value = copy.deepcopy(RETURN)
    assert value["record"]["facts"]["adjustment_kind"] == "return"
    return value


def _binding(value: dict[str, Any]) -> ErpInstallationBinding:
    scope, source = value["scope"], value["source"]
    return ErpInstallationBinding(
        scope=ExecutionScope(
            tenant_id=scope["tenant_id"],
            unit_id=scope["unit_id"],
            environment=FiscalEnvironment(scope["environment"]),
            correlation_id=value["correlation_id"],
            host_namespace=scope["host_namespace"],
        ),
        provider=source["provider"],
        product=source["product"],
        product_version=source["product_version"],
        installation_id=source["installation_id"],
        external_account_id=source["external_account_id"],
        external_company_id=source["external_company_id"],
        external_branch_id=source["external_branch_id"],
    )


def _validate(value: dict[str, Any]) -> None:
    value["facts_sha256"] = erp_facts_digest(value["record"])
    validate_erp_ingress(canonical_erp_json(value), _binding(value))


def test_reference_return_is_admitted_as_a_fact() -> None:
    _validate(_return())


@pytest.mark.parametrize("change", [
    "no_original_record", "no_return_lines", "increase", "lines_total_differs",
])
def test_return_without_its_origin_is_refused(change: str) -> None:
    value = _return()
    facts = value["record"]["facts"]
    if change == "no_original_record":
        del facts["original_record_external_id"]
    elif change == "no_return_lines":
        del facts["return_lines"]
    elif change == "increase":
        facts["direction"] = "increase"
    else:
        facts["return_lines"][0]["amount_minor"] += 1
    with pytest.raises(ErpContractError):
        _validate(value)


@pytest.mark.parametrize("field", [
    "cclasstrib", "cst_ibs_cbs", "ibs_minor", "cbs_minor", "aliquota", "competence",
])
def test_return_cannot_carry_tax_treatment(field: str) -> None:
    value = _return()
    value["record"]["facts"][field] = "1"
    with pytest.raises(ErpContractError):
        _validate(value)


def test_mapping_forbids_reform_tax_fields() -> None:
    assert {"cclasstrib", "cst_ibs_cbs", "ibs_minor", "cbs_minor",
            "ibs_cbs_base_minor", "aliquota", "tax_rate"} <= _FORBIDDEN_FIELDS


@pytest.mark.parametrize("relative", [
    "integrations/erp_contract.py", "integrations/erp_mapping.py",
])
def test_erp_boundary_decides_no_tax(relative: str) -> None:
    tree = ast.parse((SRC / relative).read_text(encoding="utf-8"))
    imported = {
        node.module for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    forbidden = ("kordena_fiscal.tax", "kordena_fiscal.issuance", "kordena_fiscal.persistence")
    assert not [m for m in imported if m.startswith(forbidden)], relative
