"""Run only in an isolated NFCore test database. This does not approve a merge."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JOURNEYS = {
    "erp01": "test_schemas_are_packaged_and_reference_bling_without_dispatch",
    "erp02": "test_exact_version_pins_and_operation_selection",
    "erp03": "test_cross_scope_and_production_are_blocked",
    "olist": "test_reviewed_extract_and_manifest_are_pinned_and_sandbox_only",
    "erp04": "test_prepare_methods_reuses_governed_vault_and_pinned_egress",
    "erp05": "test_exact_source_hash_and_canonical_roundtrip_are_distinct",
    "erp06": "test_page_and_review_journey_real_postgresql",
    "erp07": "test_new_erp_and_version_upgrade_postgresql",
    "erp08": "test_native_multitenant_worker_real_composition",
    "erp09": "test_durable_installation_scope_consent_and_cas",
    "erp10": "test_authenticated_omie_catalogue_durable_journey",
    "erp11": "test_contaazul_governed_inventory",
    "erp12a": "test_odoo_internal",
    "erp12b-protheus": "test_protheus",
    "erp12b-winthor": "test_winthor",
    "erp12c-b1": "test_sapb1",
    "erp12c-s4": "test_saps4",
    "erp16": "test_postgres_dossier",
    "erp13": "test_mapping_projection",
    "erp14": "test_restart_after_commit",
    "erp15": "test_erp15_matrix",
    "signed": "test_real_order_to_signed_official_schema_and_crypto",
    "annual-review-export": "test_real_postgres_economy_schema_scope_and_immutability",
    "issuance": "test_t14_real_postgres_http_totp_signed_preparation_and_dispatch",
    "history": "test_erp06_ingress_reuses_real_t15_reviewed_archive",
    "portal": "test_postgres_t21_recovery_and_dossier_library",
}


class Evidence:
    def __init__(self):
        self.selected = set()
        self.passed = set()
        self.blocked = False

    def pytest_collection_finish(self, session):
        self.selected.update(item.nodeid for item in session.items)

    def pytest_deselected(self, items):
        self.blocked = True

    def pytest_runtest_logreport(self, report):
        if not report.passed or hasattr(report, "wasxfail"):
            self.blocked = True
        elif report.when == "call":
            self.passed.add(report.nodeid)

    def result(self):
        totals = Counter(node.split("::")[-1].split("[")[0] for node in self.passed)
        coverage = {name: totals[test] for name, test in JOURNEYS.items()}
        if self.blocked or self.selected != self.passed or not all(coverage.values()):
            raise RuntimeError("Incomplete ERP certification")
        return {
            "coverage": coverage,
            "passed": len(self.passed),
            "collection_sha256": hashlib.sha256(
                "\n".join(sorted(self.passed)).encode()
            ).hexdigest(),
        }


def main():
    if (
        not __debug__
        or not os.getenv("NFCORE_TEST_POSTGRES_DSN")
        or os.getenv("ERP15_ISOLATED") != "yes"
    ):
        raise SystemExit("An explicit isolated PostgreSQL test database is required")
    os.chdir(ROOT)
    tree = subprocess.check_output(["git", "write-tree"], text=True).strip()
    subprocess.run(["git", "diff", "--quiet"], check=True)
    paths = ["tests/contracts", "tests/persistence/test_economy_schema_postgres.py"]
    for pattern in ("test_bling*.py", "test_erp*.py", "test_t1[4-9]*.py", "test_t2[01]*.py"):
        paths.extend(sorted(str(p) for p in Path("tests").glob(pattern)))
    evidence = Evidence()
    status = pytest.main(["-o", "addopts=", "-q", *paths], plugins=[evidence])
    if status != 0:
        return int(status)
    subprocess.run(["git", "diff", "--quiet"], check=True)
    if subprocess.check_output(["git", "write-tree"], text=True).strip() != tree:
        raise RuntimeError("Index changed during certification")
    print(
        json.dumps(
            {"schema": "nfcore.erp15/internal-v1", "tree": tree, **evidence.result()},
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
