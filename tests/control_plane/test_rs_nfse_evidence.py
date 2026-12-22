"""Check the two documentary observations against the original lot."""

import hashlib
import json
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src/kordena_fiscal"
OFFICIAL = SRC / "runtime/official"


class RsEvidenceTests(TestCase):
    def test_rs_scope_and_digests(self):
        catalog = (OFFICIAL / "national_expansion_20261221.json").read_bytes()
        index = json.loads(catalog)
        evidence = (SRC / "runtime" / index["municipal_evidence_resource"]).read_bytes()
        self.assertEqual(index["municipal_evidence_sha256"], hashlib.sha256(evidence).hexdigest())
        data = json.loads(evidence)
        self.assertEqual(index["as_of"], data["as_of"])
        self.assertEqual(data["as_of"], "2026-12-22")
        self.assertIs(index["is_runtime_authority"], False)
        self.assertIs(data["is_runtime_authority"], False)
        rows = {r["ibge"]: r for r in data["municipalities"]}
        self.assertEqual(len(rows), 298)
        lot = ROOT / "contracts/official/drive_lote2_20261221/availability_manifest.json"
        original = {r["ibge"]: r for r in json.loads(lot.read_bytes())["municipalities"]}
        for code in ("4303103", "4318705"):
            row = rows[code]
            self.assertEqual((row["uf"], original[code]["wave"]), ("RS", 2))
            self.assertEqual(row["document_status"], original[code]["document_status"])
            self.assertIs(row["is_runtime_authority"], False)
            self.assertTrue(row["primary_evidence"] and row["verified_field_scope"])
            for field in ("cancellation_window", "rps_series", "rps_type", "rounding_rule"):
                self.assertIsNone(row[field])
        self.assertIsNone(rows["4303103"]["dual_routing"])
        self.assertIn("04/01/2027", rows["4303103"]["provider_nfse"])
        self.assertIn("IPM", rows["4303103"]["provider_nfse"])
        self.assertEqual(rows["4318705"]["provider_nfse"], "Emissor Nacional")
        self.assertIs(rows["4318705"]["dual_routing"], False)
