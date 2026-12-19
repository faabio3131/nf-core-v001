"""Offline command-line connector template generator. No activation or I/O to ERPs."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from kordena_fiscal.integrations.erp_contract import ErpContractError, canonical_erp_json
from kordena_fiscal.integrations.erp_registry import (
    MAX_MANIFEST_BYTES,
    ErpOperationDescriptor,
    ErpRegistryError,
)
from kordena_fiscal.integrations.erp_sdk import ConnectorCandidate, build_sandbox_candidate

_MAX_TEMPLATE = 1_048_576
_FIXTURE_VERSION = "nfcore.erp-sdk-fixtures/v1"


def _read(path: Path, maximum: int) -> bytes:
    with path.open("rb") as source:
        raw = source.read(maximum + 1)
    if not 0 < len(raw) <= maximum:
        raise ErpRegistryError("ERP SDK input exceeds size limit")
    return raw


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ErpRegistryError("ERP SDK template contains duplicate keys")
        value[key] = item
    return value


def generate_candidate(
    template: bytes,
    source_contract: bytes,
    *,
    approved_source_sha256: str,
    version: str,
    revision: str,
) -> ConnectorCandidate:
    """Generate exact canonical bytes from a versioned authoring template.

    The source-contract pin is separately supplied, never trusted merely
    because it appears in the template. The generated digest is not approval.
    """
    if not 0 < len(template) <= _MAX_TEMPLATE or not 0 < len(source_contract) <= _MAX_TEMPLATE:
        raise ErpRegistryError("ERP SDK input exceeds size limit")
    if hashlib.sha256(source_contract).hexdigest() != approved_source_sha256:
        raise ErpRegistryError("ERP SDK source contract differs from the supplied pin")
    try:
        value = json.loads(template, object_pairs_hook=_unique)
        canonical_erp_json(value)
        if (
            not isinstance(value, dict)
            or set(value) != {"fixture_version", "description", "connector", "references"}
            or value["fixture_version"] != _FIXTURE_VERSION
        ):
            raise ErpRegistryError("ERP SDK template version is unavailable")
        spec = value["connector"]
        if not isinstance(spec, dict) or set(spec) != {
            "provider", "product", "versions", "configuration_profile",
            "source_reference", "source_sha256", "operations",
        }:
            raise ErpRegistryError("ERP SDK template shape is invalid")
        versions = spec["versions"]
        if (
            not isinstance(versions, list) or not versions
            or not all(isinstance(item, str) for item in versions)
            or len(versions) != len(set(versions)) or version not in versions
            or spec["source_sha256"] != approved_source_sha256
        ):
            raise ErpRegistryError("ERP SDK version or source pin is not declared")
        rows = spec["operations"]
        if not isinstance(rows, list) or not 0 < len(rows) <= 64:
            raise ErpRegistryError("ERP SDK operations are invalid")
        operations = []
        for row in rows:
            if not isinstance(row, dict) or set(row) != {
                "operation_id", "capability", "protocol", "delivery_mode",
                "schema_ref", "record_kinds",
            }:
                raise ErpRegistryError("ERP SDK operation shape is invalid")
            kinds = row["record_kinds"]
            if (
                not isinstance(kinds, list)
                or not all(isinstance(kind, str) for kind in kinds)
                or len(kinds) != len(set(kinds))
            ):
                raise ErpRegistryError("ERP SDK operation record kinds are invalid")
            operations.append(ErpOperationDescriptor(
                row["operation_id"], row["capability"], row["protocol"],
                row["delivery_mode"], row["schema_ref"], frozenset(kinds),
            ))
        return build_sandbox_candidate(
            provider=spec["provider"], product=spec["product"], product_version=version,
            revision=revision, configuration_profile=spec["configuration_profile"],
            source_reference=spec["source_reference"], source_sha256=spec["source_sha256"],
            approved_source_contracts={spec["source_reference"]: approved_source_sha256},
            operations=operations,
        )
    except (KeyError, TypeError, ValueError, RecursionError, ErpContractError) as exc:
        raise ErpRegistryError("ERP SDK template or declaration rejected") from exc


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--source-contract", type=Path, required=True)
    parser.add_argument("--approved-source-sha256", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--revision", default="1.0.0")
    args = parser.parse_args(argv)
    try:
        candidate = generate_candidate(
            _read(args.template, _MAX_TEMPLATE), _read(args.source_contract, _MAX_TEMPLATE),
            approved_source_sha256=args.approved_source_sha256,
            version=args.version, revision=args.revision,
        )
    except (OSError, ErpContractError):
        print(
            "ERP SDK candidate rejected; inspect template, version and approved pin",
            file=sys.stderr,
        )
        return 2
    if len(candidate.manifest) > MAX_MANIFEST_BYTES:
        return 2
    sys.stdout.buffer.write(candidate.manifest)
    print(f"candidate_sha256={candidate.sha256}; approval=NOT_GRANTED", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
