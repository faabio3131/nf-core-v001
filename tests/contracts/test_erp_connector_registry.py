"""ERP-03: exact manifest selection, trusted installation and sandbox runtime."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_registry import (
    MAX_MANIFEST_BYTES,
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.runtime.bling_universal import (
    BLING_MANIFEST_SHA256,
    BLING_OPENAPI_SHA256,
    bling_native_registry,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "erp" / "v1"
SCHEMAS = CONTRACT / "schemas"
EXAMPLES = CONTRACT / "examples"
MANIFESTS = json.loads(
    (EXAMPLES / "connector-manifests.json").read_text(encoding="utf-8")
)["manifests"]
FACTS = json.loads((EXAMPLES / "wire-fixtures.json").read_text(encoding="utf-8"))


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _pins() -> dict[str, str]:
    bling = json.loads(
        (ROOT / "contracts" / "integrations" / "bling-v3.json").read_text(encoding="utf-8")
    )
    return {
        "erp-facts-v1": _sha((SCHEMAS / "erp-facts.schema.json").read_bytes()),
        "bling-v3-openapi": bling["official_openapi_sha256"],
    }


def _manifest(index: int = 0) -> dict[str, Any]:
    return copy.deepcopy(MANIFESTS[index])


def _entry(value: dict[str, Any]) -> tuple[bytes, str]:
    raw = canonical_erp_json(value)
    return raw, _sha(raw)


def _registry(*values: dict[str, Any]) -> ErpConnectorRegistry:
    return ErpConnectorRegistry(
        tuple(_entry(value) for value in values),
        approved_source_contracts=_pins(),
    )


def _key(value: dict[str, Any]) -> ErpConnectorKey:
    return ErpConnectorKey(value["provider"], value["product"], value["product_version"])


def _wire(manifest: dict[str, Any], kind: str = "purchase") -> dict[str, Any]:
    value = copy.deepcopy(next(row for row in FACTS["envelopes"] if row["record"]["kind"] == kind))
    source = value["source"]
    source["provider"] = manifest["provider"]
    source["product"] = manifest["product"]
    source["product_version"] = manifest["product_version"]
    value["scope"]["host_namespace"] = manifest["provider"]
    return value


def _selection(
    manifest: dict[str, Any], wire: dict[str, Any], operation: str,
) -> ErpInstallationSelection:
    scope, source = wire["scope"], wire["source"]
    binding = ErpInstallationBinding(
        scope=ExecutionScope(
            tenant_id=scope["tenant_id"], unit_id=scope["unit_id"],
            environment=FiscalEnvironment(scope["environment"]),
            correlation_id=wire["correlation_id"], host_namespace=scope["host_namespace"],
        ),
        provider=source["provider"], product=source["product"],
        product_version=source["product_version"],
        installation_id=source["installation_id"],
        external_account_id=source["external_account_id"],
        external_company_id=source["external_company_id"],
        external_branch_id=source["external_branch_id"],
    )
    return ErpInstallationSelection(
        binding=binding, manifest_sha256=_entry(manifest)[1],
        configuration_profile=manifest["configuration_profile"],
        configuration_reference="cfg.synthetic.1", configuration_revision=1,
        enabled_operations=frozenset({operation}), active=True,
    )


class _Authority:
    """Synthetic port implementation; no new production installation database."""

    def __init__(self, selection: ErpInstallationSelection | None) -> None:
        self.selection = selection
        self.calls = 0

    def resolve_active(self, scope: ExecutionScope) -> ErpInstallationSelection | None:
        self.calls += 1
        return self.selection


def test_schemas_are_packaged_and_reference_bling_without_dispatch() -> None:
    package = ROOT / "src" / "kordena_fiscal" / "integrations" / "erp_contracts"
    for name in ("connector-manifest.schema.json", "installation-selection.schema.json"):
        raw = (SCHEMAS / name).read_bytes()
        assert raw == (package / name).read_bytes()
        Draft202012Validator.check_schema(json.loads(raw))
    registry = _registry(*MANIFESTS)
    assert len(registry.keys) == 3
    bling = _manifest(2)
    reference = registry.require(_key(bling))
    old = json.loads(
        (ROOT / "contracts" / "integrations" / "bling-v3.json").read_text(encoding="utf-8")
    )
    assert reference.engine == "reference_only"
    assert reference.source_sha256 == old["official_openapi_sha256"]
    assert {op.operation_id for op in reference.operations} == {
        *old["operations"], "receive_order_event",
    }
    wire = _wire(bling)
    selection = _selection(bling, wire, "fetch_order")
    runtime = ErpConnectorRuntime(registry, _Authority(selection), sandbox_enabled=True)
    binding = selection.binding
    resolved = runtime.resolve(binding.scope, binding.installation_id, "fetch_order")
    assert resolved.descriptor.engine == "reference_only"
    with pytest.raises(ErpRegistryError, match="reference-only"):
        runtime.validate_facts(
            selection.binding.scope, selection.binding.installation_id, "fetch_order",
            canonical_erp_json(wire),
        )


@pytest.mark.parametrize("index,operation", [(0, "purchase-read"), (1, "purchase-import")])
def test_new_connector_is_configuration_only_with_same_core(index: int, operation: str) -> None:
    manifest = _manifest(index)
    registry = _registry(manifest)
    wire = _wire(manifest)
    selected = _selection(manifest, wire, operation)
    authority = _Authority(selected)
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
    binding = selected.binding
    result = runtime.validate_facts(
        binding.scope, binding.installation_id, operation, canonical_erp_json(wire),
    )
    assert result.record_kind == "purchase"
    assert result.receipt()["status"] == "validated_not_persisted"
    assert result.payload() == wire
    assert authority.calls == 1
    schema = json.loads((SCHEMAS / "installation-selection.schema.json").read_bytes())
    Draft202012Validator(schema).validate(selected.configuration_payload())
    descriptor = registry.require(_key(manifest))
    with pytest.raises(FrozenInstanceError):
        descriptor.revision = "9.0.0"
    assert descriptor.require_operation(operation).record_kinds == frozenset({"purchase"})


def test_exact_version_pins_and_operation_selection() -> None:
    first = _manifest()
    second = copy.deepcopy(first)
    second["product_version"] = "2.0"
    second["revision"] = "2.0.0"
    registry = _registry(first, second)
    first_pin = registry.require(_key(first)).manifest_sha256
    assert first_pin != registry.require(_key(second)).manifest_sha256
    for version in ("latest", "*", "1", "1.0.0"):
        with pytest.raises(ErpRegistryError, match="version is not registered"):
            registry.require(ErpConnectorKey(first["provider"], first["product"], version))
    with pytest.raises(ErpRegistryError, match="operation is not declared"):
        registry.require(_key(first)).require_operation("unknown")
    with pytest.raises(ErpRegistryError, match="registered more than once"):
        _registry(first, first)
    raw, digest = _entry(first)
    with pytest.raises(ErpRegistryError, match="approved digest"):
        ErpConnectorRegistry([(raw + b" ", digest)], approved_source_contracts=_pins())


@pytest.mark.parametrize(
    "case",
    [
        "script", "class_path", "url", "credential", "unknown_schema", "unknown_engine",
        "unknown_protocol", "wrong_capability", "duplicate_operation", "source_pin",
        "source_reference", "production_readiness", "empty_operations", "foreign_record",
        "reference_execution", "wildcard_version",
    ],
)
def test_untrusted_manifest_cannot_expand_execution(case: str) -> None:
    value = _manifest()
    operation = value["operations"][0]
    if case == "script":
        value["script"] = "print(1)"
    elif case == "class_path":
        value["factory"] = "os.system"
    elif case == "url":
        operation["url"] = "https://example.invalid/"
    elif case == "credential":
        value["token"] = "not-a-real-token"
    elif case == "unknown_schema":
        operation["schema_ref"] = "arbitrary-schema"
    elif case == "unknown_engine":
        value["engine"] = "custom_python"
    elif case == "unknown_protocol":
        operation["protocol"] = "https_json"
    elif case == "wrong_capability":
        operation["capability"] = "fiscal.issue"
    elif case == "duplicate_operation":
        value["operations"].append(copy.deepcopy(operation))
    elif case == "source_pin":
        value["source_contract"]["sha256"] = "0" * 64
    elif case == "source_reference":
        value["source_contract"]["reference"] = "unknown"
    elif case == "production_readiness":
        value["readiness"] = "PRODUCTION_APPROVED"
    elif case == "empty_operations":
        value["operations"] = []
    elif case == "foreign_record":
        operation["record_kinds"] = ["fiscal_result"]
    elif case == "reference_execution":
        value["engine"] = "reference_only"
    elif case == "wildcard_version":
        value["product_version"] = "*"
    with pytest.raises(ErpRegistryError):
        _registry(value)


@pytest.mark.parametrize(
    "raw",
    [b'{"x":1,"x":2}', b'{"x":1.0}', b'{"x":NaN}', b"\xff",
     b"[" * 80 + b"]" * 80, b"x" * (MAX_MANIFEST_BYTES + 1)],
    ids=["duplicate", "float", "nan", "utf8", "nested", "size"],
)
def test_manifest_wire_limits(raw: bytes) -> None:
    with pytest.raises(ErpRegistryError):
        ErpConnectorRegistry([(raw, _sha(raw))], approved_source_contracts=_pins())


@pytest.mark.parametrize(
    "case",
    [
        "missing", "inactive", "tenant", "unit", "host", "environment", "correlation",
        "installation", "digest", "profile", "unknown_enabled", "disabled", "version",
    ],
)
def test_authority_resolution_fails_closed(case: str) -> None:
    manifest = _manifest()
    wire = _wire(manifest)
    selection = _selection(manifest, wire, "purchase-read")
    scope = selection.binding.scope
    installation_id = selection.binding.installation_id
    authority = _Authority(selection)
    if case == "missing":
        authority.selection = None
    elif case == "inactive":
        authority.selection = replace(selection, active=False)
    elif case in {"tenant", "unit", "host", "environment", "correlation"}:
        changes = {
            "tenant": {"tenant_id": "foreign-tenant"},
            "unit": {"unit_id": "foreign-unit"},
            "host": {"host_namespace": "foreign-host"},
            "environment": {"environment": FiscalEnvironment.PRODUCTION},
            "correlation": {"correlation_id": "other-correlation"},
        }
        scope = replace(scope, **changes[case])
    elif case == "installation":
        installation_id = "other-installation"
    elif case == "digest":
        authority.selection = replace(selection, manifest_sha256="0" * 64)
    elif case == "profile":
        authority.selection = replace(selection, configuration_profile="other.profile")
    elif case == "unknown_enabled":
        authority.selection = replace(selection, enabled_operations=frozenset({"unknown"}))
    elif case == "disabled":
        authority.selection = replace(selection, enabled_operations=frozenset())
    elif case == "version":
        authority.selection = replace(
            selection, binding=replace(selection.binding, product_version="9.0"),
        )
    runtime = ErpConnectorRuntime(_registry(manifest), authority, sandbox_enabled=True)
    with pytest.raises(ErpRegistryError):
        runtime.resolve(scope, installation_id, "purchase-read")


def test_revocation_scope_claims_modes_and_record_types_are_checked_on_each_call() -> None:
    manifest = _manifest()
    wire = _wire(manifest)
    selection = _selection(manifest, wire, "purchase-read")
    authority = _Authority(selection)
    runtime = ErpConnectorRuntime(_registry(manifest), authority, sandbox_enabled=True)
    binding = selection.binding

    def validate(value: dict[str, Any]):
        return runtime.validate_facts(
            binding.scope, binding.installation_id, "purchase-read", canonical_erp_json(value),
        )

    assert validate(wire).record_kind == "purchase"
    wrong_claims = copy.deepcopy(wire)
    wrong_claims["source"]["external_account_id"] = "other-account"
    with pytest.raises(ErpContractError, match="canonical binding"):
        validate(wrong_claims)
    wrong_mode = copy.deepcopy(wire)
    wrong_mode["delivery"] = {"mode": "event", "event_id": "event-1"}
    with pytest.raises(ErpRegistryError, match="outside the declared"):
        validate(wrong_mode)
    other_record = _wire(manifest, "sale")
    other_record["scope"] = copy.deepcopy(wire["scope"])
    other_record["source"].update(binding.source_claims())
    other_record["correlation_id"] = wire["correlation_id"]
    other_record["delivery"] = {"mode": "api", "request_id": "other-record"}
    with pytest.raises(ErpRegistryError, match="outside the declared"):
        validate(other_record)
    authority.selection = replace(selection, active=False)
    with pytest.raises(ErpRegistryError, match="unavailable"):
        validate(wire)
    authority.selection = replace(
        selection, configuration_revision=2, enabled_operations=frozenset(),
    )
    with pytest.raises(ErpRegistryError, match="disabled"):
        validate(wire)
    assert authority.calls == 6


def test_sandbox_disabled_by_default_and_never_executes_production() -> None:
    manifest = _manifest()
    wire = _wire(manifest)
    selection = _selection(manifest, wire, "purchase-read")
    authority = _Authority(selection)
    registry = _registry(manifest)
    binding = selection.binding
    runtime = ErpConnectorRuntime(registry, authority)
    with pytest.raises(ErpRegistryError, match="not enabled"):
        runtime.validate_facts(
            binding.scope, binding.installation_id, "purchase-read", canonical_erp_json(wire),
        )
    production = replace(binding.scope, environment=FiscalEnvironment.PRODUCTION)
    runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
    with pytest.raises(ErpRegistryError, match="not enabled"):
        runtime.validate_facts(
            production, binding.installation_id, "purchase-read", canonical_erp_json(wire),
        )
    assert authority.calls == 0


@pytest.mark.parametrize(
    "change",
    [
        {"configuration_reference": "https://example.invalid"},
        {"configuration_reference": "../private"},
        {"configuration_revision": True},
        {"configuration_revision": 0},
        {"manifest_sha256": "not-a-digest"},
        {"active": "true"},
        {"enabled_operations": ["purchase-read"]},
    ],
)
def test_configuration_projection_cannot_smuggle_paths_or_types(change) -> None:
    manifest = _manifest()
    with pytest.raises(ErpRegistryError):
        replace(_selection(manifest, _wire(manifest), "purchase-read"), **change)


def test_native_bling_manifest_matches_versioned_contract_and_pins():
    manifest_path = (
        ROOT / "src" / "kordena_fiscal" / "integrations" / "erp_contracts" / "bling-native-v3.json"
    )
    raw = manifest_path.read_bytes()
    assert _sha(raw) == BLING_MANIFEST_SHA256
    descriptor = bling_native_registry().require(ErpConnectorKey("bling", "Bling ERP", "v3"))
    assert descriptor.source_sha256 == BLING_OPENAPI_SHA256 == _pins()["bling-v3-openapi"]
    contract = json.loads(
        (ROOT / "contracts" / "integrations" / "bling-v3.json").read_text(encoding="utf-8"),
    )
    assert {op.operation_id for op in descriptor.operations} == {
        *contract["operations"], "receive_order_event",
    }
    assert contract["result"]["provider_xml_import"] is False
    assert contract["fiscal_handoff"]["automatic_order_to_signed_document"] is False
    with pytest.raises(ErpRegistryError):
        ErpConnectorRegistry(
            [(raw + b" ", BLING_MANIFEST_SHA256)], approved_source_contracts=_pins(),
        )


@pytest.mark.parametrize("change", ["provider", "version", "protocol", "capability", "operation"])
def test_native_bling_manifest_cannot_expand_or_swap_operations(change):
    path = (
        ROOT / "src" / "kordena_fiscal" / "integrations" / "erp_contracts" / "bling-native-v3.json"
    )
    manifest = json.loads(path.read_bytes())
    if change == "provider":
        manifest["provider"] = "unknown"
    elif change == "version":
        manifest["product_version"] = "v4"
    elif change == "protocol":
        manifest["operations"][0]["protocol"] = "https_webhook"
    elif change == "capability":
        manifest["operations"][0]["capability"] = "provider.set_status"
    else:
        manifest["operations"][0]["operation_id"] = "import_xml"
    with pytest.raises(ErpRegistryError):
        _registry(manifest)
