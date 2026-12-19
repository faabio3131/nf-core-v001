"""ERP-05: reversible mappings over the certified ERP-02/03 boundary."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpInstallationBinding,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_mapping import (
    MAPPING_VERSION,
    ErpMappingEngine,
    ErpMappingError,
    MappedErpFacts,
    MappingReview,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "erp" / "v1"
EXAMPLES = CONTRACT / "examples"
FIXTURE = json.loads((EXAMPLES / "mapping-fixtures.json").read_text(encoding="utf-8"))
MANIFESTS = json.loads((EXAMPLES / "connector-manifests.json").read_text(encoding="utf-8"))[
    "manifests"
]


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class _Authority:
    def __init__(self, selected: ErpInstallationSelection) -> None:
        self.selected = selected

    def resolve_active(self, scope: ExecutionScope) -> ErpInstallationSelection:
        return self.selected


def _setup(index: int, *, enabled: bool = True):
    case = copy.deepcopy(FIXTURE["cases"][index])
    manifest = MANIFESTS[case["manifest_index"]]
    manifest_bytes = canonical_erp_json(manifest)
    manifest_digest = _sha(manifest_bytes)
    source_digest = _sha((CONTRACT / "schemas" / "erp-facts.schema.json").read_bytes())
    registry = ErpConnectorRegistry(
        [(manifest_bytes, manifest_digest)],
        approved_source_contracts={"erp-facts-v1": source_digest},
    )
    scope = ExecutionScope(
        tenant_id=f"tenant-{index}", unit_id="unit-1",
        environment=FiscalEnvironment.HOMOLOGATION, correlation_id="correlation-1",
        host_namespace=manifest["provider"],
    )
    binding = ErpInstallationBinding(
        scope=scope, provider=manifest["provider"], product=manifest["product"],
        product_version=manifest["product_version"], installation_id="installation-1",
        external_account_id="account-1", external_company_id="company-1",
        external_branch_id="branch-1",
    )
    selection = ErpInstallationSelection(
        binding=binding, manifest_sha256=manifest_digest,
        configuration_profile=manifest["configuration_profile"],
        configuration_reference="cfg.mapping.1", configuration_revision=1,
        enabled_operations=frozenset({case["operation_id"]}), active=True,
    )
    authority = _Authority(selection)
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=enabled)
    profile = {
        "mapping_version": MAPPING_VERSION,
        "mapping_id": case["mapping_id"],
        "revision": case["revision"],
        "provider": manifest["provider"],
        "product": manifest["product"],
        "product_version": manifest["product_version"],
        "manifest_sha256": manifest_digest,
        "source_contract_sha256": source_digest,
        "configuration_reference": selection.configuration_reference,
        "configuration_revision": selection.configuration_revision,
        "operation_id": case["operation_id"],
        "record_kind": "purchase",
        "rules": case["rules"],
    }
    return runtime, authority, binding, profile, case["source"]


def _engine(runtime: ErpConnectorRuntime, profile: dict[str, Any]) -> ErpMappingEngine:
    raw = canonical_erp_json(profile)
    return ErpMappingEngine(runtime, mapping=raw, approved_sha256=_sha(raw))


def _map(engine, binding, profile, raw):
    return engine.map(
        binding.scope, binding.installation_id, profile["operation_id"], raw,
        observed_at="2026-12-01T12:05:00Z", delivery={"mode": "api", "request_id": "request-1"},
    )


def _inverse(engine, binding, profile, result):
    return engine.reconstruct_source(
        binding.scope, binding.installation_id, profile["operation_id"], result,
    )


@pytest.mark.parametrize("index", [0, 1])
def test_heterogeneous_mapping_validates_and_roundtrips(index: int) -> None:
    runtime, _, binding, profile, source = _setup(index)
    engine = _engine(runtime, profile)
    raw = canonical_erp_json(source)
    result = _map(engine, binding, profile, raw)
    assert isinstance(result, MappedErpFacts)
    assert result.envelope.payload()["record"]["facts"] == FIXTURE["expected_facts"]
    assert result.envelope.payload()["scope"] == binding.scope_claims()
    assert result.envelope.payload()["source"]["provider"] == binding.provider
    assert result.envelope.payload()["source"]["occurred_at"] == "2026-12-01T09:00:00-03:00"
    assert result.envelope.payload()["competence"] == "2026-12"
    assert result.envelope.receipt()["status"] == "validated_not_persisted"
    assert result.provenance.mapping_sha256 == _sha(canonical_erp_json(profile))
    assert result.provenance.source_sha256 == _sha(raw)
    assert result.provenance.facts_sha256 == result.envelope.facts_sha256
    assert _inverse(engine, binding, profile, result) == raw
    assert _map(engine, binding, profile, raw) == result
    assert "supplier-1" not in repr(result)


def test_two_profiles_preserve_facts_but_partition_identity() -> None:
    results = []
    for index in (0, 1):
        runtime, _, binding, profile, source = _setup(index)
        results.append(
            _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source)),
        )
    first, second = results
    assert isinstance(first, MappedErpFacts)
    assert isinstance(second, MappedErpFacts)
    assert first.envelope.facts_sha256 == second.envelope.facts_sha256
    assert first.envelope.semantic_key != second.envelope.semantic_key
    assert first.envelope.delivery_key != second.envelope.delivery_key
    assert first.provenance.binding_sha256 != second.provenance.binding_sha256


def test_exact_source_hash_and_canonical_roundtrip_are_distinct() -> None:
    runtime, _, binding, profile, source = _setup(0)
    engine = _engine(runtime, profile)
    raw = json.dumps(source, indent=2).encode()
    result = _map(engine, binding, profile, raw)
    assert isinstance(result, MappedErpFacts)
    assert result.provenance.source_sha256 == _sha(raw)
    assert result.provenance.canonical_source_sha256 == _sha(canonical_erp_json(source))
    assert _inverse(engine, binding, profile, result) == canonical_erp_json(source)


@pytest.mark.parametrize("field", ["partner", "entries", "paymentRefs", "competence"])
def test_missing_required_field_is_review_without_values(field: str) -> None:
    runtime, _, binding, profile, source = _setup(0)
    del source["purchase"][field]
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "missing_field"
    assert result.field_path
    assert not hasattr(result, "envelope")
    assert "supplier-1" not in repr(result)


@pytest.mark.parametrize("level", ["root", "order", "line", "totals", "empty"])
def test_unknown_fields_and_empty_objects_cannot_disappear(level: str) -> None:
    runtime, _, binding, profile, source = _setup(0)
    containers = {
        "root": source, "order": source["purchase"],
        "line": source["purchase"]["entries"][0], "totals": source["purchase"]["totals"],
        "empty": source["purchase"],
    }
    containers[level]["unrecognized"] = {} if level == "empty" else "private-source-value"
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "source_drift"
    assert "private-source-value" not in repr(result)


@pytest.mark.parametrize("value", ["25.001", "25.0", "025.00", "-0.00", "1e2", 2500, True])
def test_amount_precision_never_rounds_or_guesses(value: Any) -> None:
    runtime, _, binding, profile, source = _setup(1)
    source["data"]["positions"][0]["gross"] = value
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "incompatible_value"
    assert result.field_path == ("facts", "lines", "gross_minor")


@pytest.mark.parametrize("value", ["1,23456789012", "1.250", "01,250", "-1,250", "NaN"])
def test_decimal_comma_precision_and_representation(value: str) -> None:
    runtime, _, binding, profile, source = _setup(1)
    source["data"]["positions"][0]["count"] = value
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "incompatible_value"


@pytest.mark.parametrize(
    "key,value",
    [
        ("date", "31/02/2026 09:00:00-03:00"),
        ("date", "01/12/2026 09:00:00-03:60"),
        ("date", "01/12/2026 09:00:00-00:00"),
        ("date", "01/12/2026 09:00:00"),
        ("period", "13/2026"), ("period", "12/0000"),
        ("money", "usd"), ("money", "BRL"),
        ("number", True), ("number", "0042"),
    ],
)
def test_dates_currency_and_identifiers_fail_closed(key: str, value: Any) -> None:
    runtime, _, binding, profile, source = _setup(1)
    source["data"]["header"][key] = value
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "incompatible_value"


@pytest.mark.parametrize(
    "raw", [b'{"x":1,"x":2}', b'{"x":1.25}', b'{"x":NaN}', b'{"x":9007199254740992}',
            b'["x"]', b'\xff', b"", b"x" * (MAX_ENVELOPE_BYTES + 1)],
)
def test_invalid_raw_json_is_redacted(raw: bytes) -> None:
    runtime, _, binding, profile, _ = _setup(0)
    result = _map(_engine(runtime, profile), binding, profile, raw)
    assert isinstance(result, MappingReview)
    assert result.reason == "invalid_source"


def test_commercial_inconsistency_is_rejected_by_existing_contract() -> None:
    runtime, _, binding, profile, source = _setup(0)
    source["purchase"]["totals"]["total"] = 2499
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "contract_rejected"


def test_fiscal_classification_is_explicit_copy_with_evidence_only() -> None:
    runtime, _, binding, profile, source = _setup(0)
    line = source["purchase"]["entries"][0]
    proof = {
        "reference": "synthetic-evidence", "sha256": "a" * 64,
        "media_type": "application/json", "size_bytes": 100,
    }
    line["classification"] = {
        "ncm": {"value": "01234567", "proof": proof},
        "cfop": {"value": "5102", "proof": proof},
    }
    engine = _engine(runtime, profile)
    result = _map(engine, binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappedErpFacts)
    hints = result.envelope.payload()["record"]["facts"]["lines"][0]["classification_hints"]
    assert hints["ncm"] == {"value": "01234567", "evidence": proof}
    assert hints["cfop"] == {"value": "5102", "evidence": proof}
    assert _inverse(engine, binding, profile, result) == canonical_erp_json(source)
    del line["classification"]["cfop"]["proof"]
    review = _map(engine, binding, profile, canonical_erp_json(source))
    assert isinstance(review, MappingReview)
    assert review.reason == "missing_field"


@pytest.mark.parametrize(
    "transform", ["formula", "eval", "lookup", "default", "round", "tax_rate", "infer_cfop"],
)
def test_executable_or_inferred_mapping_is_not_configurable(transform: str) -> None:
    runtime, _, _, profile, _ = _setup(0)
    profile["rules"][0]["transform"] = transform
    with pytest.raises(ErpMappingError):
        _engine(runtime, profile)


@pytest.mark.parametrize("target", ["cst", "csosn", "tax_rate", "rounding", "ibs_minor", "cBenef"])
def test_fiscal_decision_targets_are_forbidden(target: str) -> None:
    runtime, _, _, profile, _ = _setup(0)
    profile["rules"].append({
        "source": ["tax"], "target": ["facts", target], "required": True, "transform": "copy",
    })
    with pytest.raises(ErpMappingError, match="fiscal"):
        _engine(runtime, profile)


def test_fiscal_evidence_cannot_be_converted_or_inferred() -> None:
    runtime, _, _, profile, _ = _setup(0)
    line_rules = profile["rules"][6]["rules"]
    classification = line_rules[-1]["rules"]
    classification[0]["rules"][0]["transform"] = "decimal_comma"
    with pytest.raises(ErpMappingError, match="evidence"):
        _engine(runtime, profile)


@pytest.mark.parametrize("mutation", ["overlap", "duplicate", "default", "scope", "outbound"])
def test_mapping_configuration_is_closed(mutation: str) -> None:
    runtime, _, _, profile, _ = _setup(0)
    if mutation == "overlap":
        profile["rules"].append({
            "source": ["purchase"], "target": ["facts", "new"],
            "required": True, "transform": "copy",
        })
    elif mutation == "duplicate":
        profile["rules"].append(copy.deepcopy(profile["rules"][0]))
    elif mutation == "default":
        profile["rules"][0]["default"] = "guessed"
    elif mutation == "scope":
        profile["rules"][0]["target"] = ["scope", "tenant_id"]
    else:
        profile["record_kind"] = "fiscal_result"
    with pytest.raises(ErpMappingError):
        _engine(runtime, profile)


def test_approved_mapping_bytes_must_match_exact_digest() -> None:
    runtime, _, _, profile, _ = _setup(0)
    raw = canonical_erp_json(profile)
    with pytest.raises(ErpMappingError, match="approved digest"):
        ErpMappingEngine(runtime, mapping=raw + b" ", approved_sha256=_sha(raw))


@pytest.mark.parametrize(
    "field,value",
    [
        ("manifest_sha256", "a" * 64), ("source_contract_sha256", "b" * 64),
        ("configuration_revision", 2), ("configuration_reference", "other.cfg"),
        ("provider", "other"), ("product_version", "9.0"),
    ],
)
def test_mapping_must_match_current_registry_and_configuration(field: str, value: Any) -> None:
    runtime, _, binding, profile, source = _setup(0)
    profile[field] = value
    with pytest.raises(ErpMappingError, match="current installation"):
        _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))


@pytest.mark.parametrize("axis", ["host_namespace", "tenant_id", "unit_id", "environment"])
def test_cross_scope_and_production_are_blocked(axis: str) -> None:
    runtime, _, binding, profile, source = _setup(0)
    engine = _engine(runtime, profile)
    value = FiscalEnvironment.PRODUCTION if axis == "environment" else "other"
    bad = replace(binding, scope=replace(binding.scope, **{axis: value}))
    with pytest.raises((ErpMappingError, ErpRegistryError)):
        _map(engine, bad, profile, canonical_erp_json(source))


def test_revoked_installation_and_disabled_sandbox_cannot_validate() -> None:
    runtime, authority, binding, profile, source = _setup(0)
    engine = _engine(runtime, profile)
    authority.selected = replace(authority.selected, active=False)
    with pytest.raises(ErpRegistryError):
        _map(engine, binding, profile, canonical_erp_json(source))
    runtime, _, binding, profile, source = _setup(0, enabled=False)
    result = _map(_engine(runtime, profile), binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappingReview)
    assert result.reason == "contract_rejected"


def test_configuration_drift_during_transformation_blocks_result() -> None:
    runtime, authority, binding, profile, source = _setup(0)
    engine = _engine(runtime, profile)
    original = runtime.validate_facts

    def drift(*args, **kwargs):
        validated = original(*args, **kwargs)
        authority.selected = replace(authority.selected, configuration_revision=2)
        return validated

    runtime.validate_facts = drift
    with pytest.raises(ErpMappingError):
        _map(engine, binding, profile, canonical_erp_json(source))


@pytest.mark.parametrize("field", ["mapping_sha256", "binding_sha256", "facts_sha256",
                                   "canonical_source_sha256", "source_sha256"])
def test_inverse_rechecks_mapping_provenance_and_source_digest(field: str) -> None:
    runtime, _, binding, profile, source = _setup(0)
    engine = _engine(runtime, profile)
    result = _map(engine, binding, profile, canonical_erp_json(source))
    assert isinstance(result, MappedErpFacts)
    tampered = replace(result, provenance=replace(result.provenance, **{field: "f" * 64}))
    with pytest.raises(ErpMappingError):
        _inverse(engine, binding, profile, tampered)
