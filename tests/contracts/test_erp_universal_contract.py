"""ERP-02 contract-level tests; no transport, database or real fiscal effect."""

from __future__ import annotations

import builtins
import copy
import hashlib
import json
import tomllib
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from kordena_fiscal.connectors.erp_pme import normalize_erp_order
from kordena_fiscal.domain import ExecutionScope, FiscalDocumentKind, FiscalEnvironment
from kordena_fiscal.integrations import erp_contract
from kordena_fiscal.integrations.erp_contract import (
    MAX_ENVELOPE_BYTES,
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
    validate_erp_fiscal_result,
    validate_erp_ingress,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "erp" / "v1"
SCHEMA = CONTRACT / "schemas" / "erp-facts.schema.json"
FIXTURE = json.loads((CONTRACT / "examples" / "wire-fixtures.json").read_text(encoding="utf-8"))
EXAMPLES = {entry["record"]["kind"]: entry for entry in FIXTURE["envelopes"]}


def _example(kind: str = "sale") -> dict[str, Any]:
    return copy.deepcopy(EXAMPLES[kind])


def _binding(value: dict[str, Any]) -> ErpInstallationBinding:
    # This fixture simulates already-resolved server state. Negative tests
    # always hold the binding fixed while changing the untrusted envelope.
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


def _wire(value: dict[str, Any], *, rehash: bool = False) -> bytes:
    if rehash:
        value["facts_sha256"] = erp_facts_digest(value["record"])
    return canonical_erp_json(value)


def _result(value: dict[str, Any], binding: ErpInstallationBinding):
    facts = EXAMPLES["fiscal_result"]["record"]["facts"]
    return validate_erp_fiscal_result(
        _wire(value), binding,
        expected_document_id=facts["document_id"],
        expected_result_reference=facts["result_reference"],
        expected_archive_sha256=facts["archive_reference"]["sha256"],
    )


def test_schema_package_mirror_manifest_and_bridge_are_consistent() -> None:
    packaged = (
        ROOT / "src" / "kordena_fiscal" / "integrations" / "erp_contracts"
        / "erp-facts.schema.json"
    )
    assert SCHEMA.read_bytes() == packaged.read_bytes()
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    manifest = json.loads((CONTRACT / "manifest.json").read_text(encoding="utf-8"))
    bridge_manifest = json.loads(
        (CONTRACT / manifest["bridge"]["manifest"]).read_text(encoding="utf-8")
    )
    assert manifest["contract_version"] == "nfcore.erp-facts/v1"
    assert bridge_manifest["contract_version"] == manifest["bridge"]["contract_version"] == "2.0.0"
    assert manifest["semantics"]["readiness"] == "CONTRACT_ONLY"
    assert set(manifest["directions"]["inbound"]) == set(EXAMPLES) - {"fiscal_result"}
    assert manifest["directions"]["outbound"] == ["fiscal_result"]
    assert set(schema["$defs"]["fiscal_result"]["properties"]["document_kind"]["enum"]) == {
        kind.value for kind in FiscalDocumentKind
    }
    bridge_schema = json.loads(
        (ROOT / "contracts" / "v2" / "schemas" / "bridge.schema.json").read_text(encoding="utf-8")
    )
    # A facts envelope is never an issuance request. The existing prepared
    # document_id contract remains the only issuance shape.
    issuance = Draft202012Validator(bridge_schema["$defs"]["issueFiscalDocumentRequest"])
    assert not issuance.is_valid(_example())
    assert issuance.is_valid({"document_id": "prepared-document"})
    assert "cte" in schema["$defs"]["historical_document"]["properties"]["document_kind"]["enum"]


@pytest.mark.parametrize("kind", sorted(EXAMPLES))
def test_language_neutral_fixture_round_trip(kind: str) -> None:
    value = _example(kind)
    binding = _binding(value)
    raw = _wire(value)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(value)
    direction = "outbound_envelope" if kind == "fiscal_result" else "ingress_envelope"
    opposite = "ingress_envelope" if kind == "fiscal_result" else "outbound_envelope"
    Draft202012Validator({**schema, "$ref": f"#/$defs/{direction}"}).validate(value)
    assert not Draft202012Validator({**schema, "$ref": f"#/$defs/{opposite}"}).is_valid(value)
    assert value["facts_sha256"] == erp_facts_digest(value["record"])
    validated = (
        _result(value, binding) if kind == "fiscal_result"
        else validate_erp_ingress(raw, binding)
    )
    assert validated.canonical_bytes == raw
    assert validated.payload() == value
    assert validated.record_kind == kind
    assert validated.facts_sha256 == value["facts_sha256"]
    assert validated.source_sha256 == value["source"]["source_sha256"]
    receipt_schema = {**schema, "$ref": "#/$defs/validation_receipt"}
    Draft202012Validator(receipt_schema).validate(validated.receipt())
    assert validated.receipt()["status"] == "validated_not_persisted"
    modified = validated.payload()
    modified["source"]["external_id"] = "changed"
    assert validated.payload() == value


def test_existing_bling_normalizer_and_heterogeneous_fixture_reconcile() -> None:
    raw = FIXTURE["raw_bling_sale"]
    value = _example()
    normal = normalize_erp_order(raw, platform="BLING_V3")
    facts = value["record"]["facts"]
    assert normal["external_order_id"] == value["source"]["external_id"]
    assert normal["authoritative"] is False
    assert normal["fiscal_review_required"] is True
    assert value["source"]["source_sha256"] == hashlib.sha256(canonical_erp_json(raw)).hexdigest()
    assert normal["items"][0]["cProd"] == facts["lines"][0]["product_external_id"]
    assert normal["items"][0]["qCom"] == Decimal(facts["lines"][0]["quantity"])
    assert normal["items"][0]["vUnCom"] == Decimal(facts["lines"][0]["unit_price"])
    assert normal["items"][0]["vProd"] * 100 == facts["lines"][0]["gross_minor"]
    assert normal["totals"]["vProd"] * 100 == facts["totals"]["items_minor"]
    assert normal["totals"]["vFrete"] * 100 == facts["totals"]["freight_minor"]
    assert normal["totals"]["vDesc"] * 100 == facts["totals"]["discount_minor"]
    assert normal["items"][0]["NCM"] == facts["lines"][0]["classification_hints"]["ncm"]["value"]
    assert normal["items"][0]["CFOP"] == facts["lines"][0]["classification_hints"]["cfop"]["value"]
    first = validate_erp_ingress(_wire(value), _binding(value))
    other = _example("purchase")
    source = FIXTURE["raw_synthetic_purchase"]
    purchase = source["purchase"]
    assert purchase["reference"] == other["source"]["external_id"]
    purchase_line = other["record"]["facts"]["lines"][0]
    assert purchase["entries"][0]["totalMinor"] == purchase_line["gross_minor"]
    assert other["source"]["source_sha256"] == hashlib.sha256(
        canonical_erp_json(source)
    ).hexdigest()
    second = validate_erp_ingress(_wire(other), _binding(other))
    assert first.semantic_key != second.semantic_key
    assert first.delivery_key != second.delivery_key


@pytest.mark.parametrize(
    ("section", "field", "replacement"),
    [
        ("scope", "host_namespace", "other-host"),
        ("scope", "tenant_id", "other-tenant"),
        ("scope", "unit_id", "other-unit"),
        ("scope", "environment", "production"),
        ("source", "installation_id", "other-installation"),
        ("source", "external_account_id", "other-account"),
        ("source", "external_company_id", "other-company"),
        ("source", "external_branch_id", "other-branch"),
        ("source", "provider", "other-provider"),
        ("source", "product", "Other product"),
        ("source", "product_version", "v99"),
    ],
)
def test_every_identity_claim_is_bound_server_side(section, field, replacement) -> None:
    value = _example()
    binding = _binding(value)
    value[section][field] = replacement
    with pytest.raises(ErpContractError, match="canonical binding"):
        validate_erp_ingress(_wire(value), binding)


def test_missing_namespace_correlation_and_result_direction_are_fail_closed() -> None:
    value = _example()
    binding = _binding(value)
    with pytest.raises(ErpContractError):
        replace(binding, scope=replace(binding.scope, host_namespace=None))
    value["correlation_id"] = "foreign-correlation"
    with pytest.raises(ErpContractError, match="canonical binding"):
        validate_erp_ingress(_wire(value), binding)
    result = _example("fiscal_result")
    with pytest.raises(ErpContractError, match="direction"):
        validate_erp_ingress(_wire(result), _binding(result))
    with pytest.raises(ErpContractError, match="direction"):
        _result(_example(), binding)
    for field, replacement in (
        ("document_id", "wrong-document"), ("result_reference", "wrong-result"),
    ):
        changed = _example("fiscal_result")
        changed["record"]["facts"][field] = replacement
        _wire(changed, rehash=True)
        with pytest.raises(ErpContractError, match="canonical result"):
            _result(changed, _binding(result))
    result["record"]["facts"]["archive_reference"]["sha256"] = "e" * 64
    _wire(result, rehash=True)
    with pytest.raises(ErpContractError, match="canonical result"):
        _result(result, _binding(result))


def test_event_batch_api_share_semantic_identity_but_not_delivery_identity() -> None:
    event = _example()
    binding = _binding(event)
    first = validate_erp_ingress(_wire(event), binding)
    replay = validate_erp_ingress(_wire(event), binding)
    assert first == replay
    batch = copy.deepcopy(event)
    batch["delivery"] = {"mode": "batch", "batch_id": "backfill-1", "sequence": 0}
    second = validate_erp_ingress(_wire(batch), binding)
    api = copy.deepcopy(event)
    api["delivery"] = {"mode": "api", "request_id": "manual-1"}
    third = validate_erp_ingress(_wire(api), binding)
    assert first.semantic_key == second.semantic_key == third.semantic_key
    assert len({first.delivery_key, second.delivery_key, third.delivery_key}) == 3
    assert first.facts_sha256 == second.facts_sha256 == third.facts_sha256
    upgraded = copy.deepcopy(event)
    upgraded["source"]["product_version"] = "v4"
    upgraded_binding = replace(binding, product_version="v4")
    upgraded_result = validate_erp_ingress(_wire(upgraded), upgraded_binding)
    assert upgraded_result.semantic_key == first.semantic_key
    changed = copy.deepcopy(event)
    changed["record"]["facts"]["totals"]["other_minor"] = 100
    changed["record"]["facts"]["totals"]["total_minor"] = 2800
    with pytest.raises(ErpContractError, match="digest differs"):
        validate_erp_ingress(_wire(changed), binding)
    conflict = validate_erp_ingress(_wire(changed, rehash=True), binding)
    assert conflict.semantic_key == first.semantic_key
    assert conflict.facts_sha256 != first.facts_sha256
    # ERP-06 will persist and reject the conflict; ERP-02 only derives the keys.
    changed["source"]["source_version"] = "2"
    assert validate_erp_ingress(_wire(changed), binding).semantic_key != first.semantic_key
    foreign = copy.deepcopy(event)
    foreign["scope"]["tenant_id"] = "other-tenant"
    foreign_result = validate_erp_ingress(_wire(foreign), _binding(foreign))
    assert foreign_result.semantic_key != first.semantic_key


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("unknown_version", "schema"),
        ("tax_injection", "schema"),
        ("secret_injection", "schema"),
        ("missing_freight", "schema"),
        ("bool_money", "schema"),
        ("fractional_quantity", "schema"),
        ("zero_quantity", "quantity"),
        ("line_value", "gross line"),
        ("duplicate_line", "duplicate"),
        ("total", "commercial total"),
        ("marketplace_split", "split total"),
        ("no_provenance", "schema"),
        ("invalid_cnpj", "fiscal identifiers"),
        ("invalid_timestamp", "schema|timestamp"),
        ("invalid_competence", "competence"),
    ],
)
def test_invalid_or_ambiguous_facts_fail_closed(case, expected) -> None:
    value = _example()
    binding = _binding(value)
    facts = value["record"]["facts"]
    if case == "unknown_version":
        value["contract_version"] = "nfcore.erp-facts/v2"
    elif case == "tax_injection":
        facts["lines"][0]["tax_rate"] = "18.00"
    elif case == "secret_injection":
        value["source"]["access_token"] = "synthetic-secret"
    elif case == "missing_freight":
        del facts["totals"]["freight_minor"]
    elif case == "bool_money":
        facts["totals"]["freight_minor"] = True
    elif case == "fractional_quantity":
        facts["lines"][0]["quantity"] = "1e-3"
    elif case == "zero_quantity":
        facts["lines"][0]["quantity"] = "0.0"
    elif case == "line_value":
        facts["lines"][0]["gross_minor"] = 2499
    elif case == "duplicate_line":
        facts["lines"].append(copy.deepcopy(facts["lines"][0]))
    elif case == "total":
        facts["totals"]["total_minor"] = 2699
    elif case == "marketplace_split":
        facts["marketplace"]["splits"][0]["amount_minor"] = 2399
    elif case == "no_provenance":
        del facts["lines"][0]["classification_hints"]["ncm"]["evidence"]
    elif case == "invalid_cnpj":
        facts["marketplace"]["intermediary_cnpj"] = "12345678000190"
    elif case == "invalid_timestamp":
        value["source"]["occurred_at"] = "2026-02-30T09:00:00-03:00"
    elif case == "invalid_competence":
        value["competence"] = "0000-12"
    with pytest.raises(ErpContractError, match=expected):
        validate_erp_ingress(_wire(value, rehash=True), binding)


@pytest.mark.parametrize(
    "raw",
    [
        b'{"a":1,"a":2}',
        b'{"amount":1.0}',
        b'{"amount":NaN}',
        b'{"amount":Infinity}',
        b'{"amount":9007199254740992}',
        b'{"text":"\\ud800"}',
        b'{"text":"\\u0000"}',
        b'\xff',
        b'[' * 100 + b']' * 100,
        b' ' * (MAX_ENVELOPE_BYTES + 1),
    ],
    ids=[
        "duplicate", "float", "nan", "infinity", "unsafe_integer", "surrogate",
        "control_character", "utf8", "nesting", "size",
    ],
)
def test_invalid_json_wire_is_rejected(raw) -> None:
    with pytest.raises(ErpContractError):
        validate_erp_ingress(raw, _binding(_example()))


def test_sixty_month_batch_explicit_coverage_and_gaps() -> None:
    value = _example("batch_manifest")
    binding = _binding(value)
    facts = value["record"]["facts"]
    kinds = [
        "nfe_xml", "nfce_xml", "cte_xml", "nfse_xml", "efd_icms_ipi",
        "efd_contribuicoes", "financial_receipt",
    ]
    facts["first_month"] = value["competence"] = "2022-01"
    facts["last_month"] = "2026-12"
    facts["expected_artifact_kinds"] = kinds
    facts["coverage"] = [
        {
            "month": f"{year}-{month:02d}", "artifact_kind": kind,
            "status": "missing", "artifact_count": 0, "reason": "Synthetic source unavailable",
        }
        for year in range(2022, 2027)
        for month in range(1, 13)
        for kind in kinds
    ]
    assert len(facts["coverage"]) == 420
    valid = validate_erp_ingress(_wire(value, rehash=True), binding)
    assert valid.record_kind == "batch_manifest"
    for change, expected in (
        ("omit", "explicitly include"), ("duplicate", "duplicate"),
        ("missing_reason", "explicit reason"), ("false_available", "artifact count"),
        ("too_long", "sixty months"), ("wrong_batch", "identity"),
    ):
        candidate = copy.deepcopy(value)
        data = candidate["record"]["facts"]
        if change == "omit":
            data["coverage"].pop()
        elif change == "duplicate":
            data["coverage"][1] = copy.deepcopy(data["coverage"][0])
        elif change == "missing_reason":
            del data["coverage"][0]["reason"]
        elif change == "false_available":
            data["coverage"][0]["status"] = "available"
        elif change == "too_long":
            data["first_month"] = candidate["competence"] = "2021-12"
        elif change == "wrong_batch":
            candidate["delivery"]["batch_id"] = "different-batch"
        with pytest.raises(ErpContractError, match=expected):
            validate_erp_ingress(_wire(candidate, rehash=True), binding)


@pytest.mark.parametrize(
    ("kind", "field", "replacement"),
    [
        ("installation", "external_account_id", "other-account"),
        ("branch", "company_external_id", "other-company"),
        ("company", "cnpj", "12345678000190"),
        ("partner", "document", {"kind": "cpf", "value": "11111111111"}),
        ("fiscal_document", "xml", {
            "reference": "not-xml", "sha256": "a" * 64,
            "media_type": "application/json", "size_bytes": 1,
        }),
        ("adjustment", "direction", "increase"),
        ("historical_artifact", "artifact_kind", "nfe_xml"),
    ],
)
def test_record_specific_invariants(kind, field, replacement) -> None:
    value = _example(kind)
    binding = _binding(value)
    value["record"]["facts"][field] = replacement
    with pytest.raises(ErpContractError):
        validate_erp_ingress(_wire(value, rehash=True), binding)


def test_erp_dependency_is_scoped_and_missing_validator_fails_closed(monkeypatch) -> None:
    with (ROOT / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)["project"]
    assert project["optional-dependencies"]["erp"] == ["jsonschema>=4.18,<5"]
    assert "jsonschema>=4.18,<5" in project["optional-dependencies"]["dev"]
    assert not any(dep.startswith("jsonschema") for dep in project["dependencies"])
    # Exercise a minimal installation without the ERP extra without changing
    # the actual installed environment or disabling the validator.
    original_import = builtins.__import__

    def unavailable(name, *args, **kwargs):
        if name == "jsonschema":
            raise ModuleNotFoundError("synthetic missing ERP extra")
        return original_import(name, *args, **kwargs)

    value = _example()
    binding = _binding(value)
    erp_contract._validator.cache_clear()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(builtins, "__import__", unavailable)
            with pytest.raises(ErpContractError, match="validator unavailable"):
                validate_erp_ingress(_wire(value), binding)
        assert validate_erp_ingress(_wire(value), binding).record_kind == "sale"
    finally:
        erp_contract._validator.cache_clear()
