"""ERP-03: immutable descriptors and a configuration-only sandbox runtime.

The registry is a catalog, not an installation store or permission authority.
No HTTP, external calls, dynamic imports from configuration, or fiscal effects.
The trusted composition supplies an active installation through its own port.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from types import MappingProxyType
from typing import Any, NoReturn, Protocol, runtime_checkable

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    ValidatedErpEnvelope,
    canonical_erp_json,
    validate_erp_ingress,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork

MANIFEST_VERSION = "nfcore.erp-connector/v1"
MAX_MANIFEST_BYTES = 65_536
_TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}")
_DIGEST = re.compile(r"[a-f0-9]{64}")


class ErpRegistryError(ErpContractError):
    """Invalid manifest, unavailable connector or incompatible installation."""


def _token(value: object) -> bool:
    return isinstance(value, str) and _TOKEN.fullmatch(value) is not None


def _digest(value: object) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _reject_number(_value: str) -> NoReturn:
    raise ErpRegistryError("ERP manifest must not contain floating-point values")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ErpRegistryError("ERP manifest contains duplicate keys")
        result[key] = value
    return result


@lru_cache(maxsize=1)
def _manifest_validator() -> Any:
    try:
        from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
    except ImportError as exc:
        raise ErpRegistryError("ERP manifest validator unavailable; install the erp extra") from exc
    schema = json.loads(
        files("kordena_fiscal.integrations")
        .joinpath("erp_contracts", "connector-manifest.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@dataclass(frozen=True, slots=True)
class ErpConnectorKey:
    provider: str
    product: str
    product_version: str

    @classmethod
    def from_binding(cls, binding: ErpInstallationBinding) -> ErpConnectorKey:
        return cls(binding.provider, binding.product, binding.product_version)


@dataclass(frozen=True, slots=True)
class ErpOperationDescriptor:
    operation_id: str
    capability: str
    protocol: str
    delivery_mode: str
    schema_ref: str
    record_kinds: frozenset[str]


@dataclass(frozen=True, slots=True)
class ErpConnectorDescriptor:
    key: ErpConnectorKey
    revision: str
    engine: str
    manifest_sha256: str
    source_reference: str
    source_sha256: str
    configuration_profile: str
    configuration_schema: str
    operations: tuple[ErpOperationDescriptor, ...]

    def require_operation(self, operation_id: str) -> ErpOperationDescriptor:
        for operation in self.operations:
            if operation.operation_id == operation_id:
                return operation
        raise ErpRegistryError("ERP operation is not declared by this connector version")


def _load_manifest(
    raw: bytes,
    expected_sha256: str,
    approved_source_contracts: Mapping[str, str],
) -> ErpConnectorDescriptor:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_MANIFEST_BYTES:
        raise ErpRegistryError("ERP manifest size or encoding is invalid")
    if not _digest(expected_sha256) or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ErpRegistryError("ERP manifest differs from its approved digest")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
        # Reuse the portable JSON constraints from ERP-02.
        canonical_erp_json(value)
    except (ValueError, RecursionError) as exc:
        raise ErpRegistryError("ERP manifest JSON is invalid") from exc
    if not isinstance(value, dict) or not _manifest_validator().is_valid(value):
        raise ErpRegistryError("ERP manifest does not conform to the closed v1 schema")
    source = value["source_contract"]
    if approved_source_contracts.get(source["reference"]) != source["sha256"]:
        raise ErpRegistryError("ERP source contract is not pinned by trusted composition")
    operations = tuple(
        ErpOperationDescriptor(
            operation_id=row["operation_id"],
            capability=row["capability"],
            protocol=row["protocol"],
            delivery_mode=row["delivery_mode"],
            schema_ref=row["schema_ref"],
            record_kinds=frozenset(row["record_kinds"]),
        )
        for row in value["operations"]
    )
    if len({op.operation_id for op in operations}) != len(operations):
        raise ErpRegistryError("ERP manifest has duplicate operation identifiers")
    if value["engine"] == "canonical_facts_sandbox" and any(
        op.capability not in {"facts.validation", "fiscal_result.mirror"} for op in operations
    ):
        raise ErpRegistryError("ERP sandbox supports facts validation or archived mirror only")
    if value["engine"] == "native_bling_v3":
        expected = {
            ("fetch_order", "provider.fetch_order", "https_json", "api"),
            ("set_status", "provider.set_status", "https_json", "api"),
            ("verify_oauth_company", "provider.verify_oauth_company", "https_json", "api"),
            ("receive_order_event", "provider.receive_order_event", "https_webhook", "event"),
        }
        actual = {
            (op.operation_id, op.capability, op.protocol, op.delivery_mode)
            for op in operations
        }
        if actual != expected:
            raise ErpRegistryError("Native Bling operations differ from the pinned contract")
    return ErpConnectorDescriptor(
        key=ErpConnectorKey(value["provider"], value["product"], value["product_version"]),
        revision=value["revision"],
        engine=value["engine"],
        manifest_sha256=expected_sha256,
        source_reference=source["reference"],
        source_sha256=source["sha256"],
        configuration_profile=value["configuration_profile"],
        configuration_schema=value["configuration_schema"],
        operations=operations,
    )


class ErpConnectorRegistry:
    """Frozen catalog built from manifests and digests approved in code/composition.

    Exact provider/product/version; no latest, wildcards, fallback or ambient
    provider selection. A catalog replacement is an explicit composition action.
    """

    def __init__(
        self,
        manifests: Iterable[tuple[bytes, str]],
        *,
        approved_source_contracts: Mapping[str, str],
    ) -> None:
        pins = dict(approved_source_contracts)
        if not pins or any(not _token(k) or not _digest(v) for k, v in pins.items()):
            raise ErpRegistryError("ERP source contract pins are invalid")
        entries: dict[ErpConnectorKey, ErpConnectorDescriptor] = {}
        for raw, expected_digest in manifests:
            descriptor = _load_manifest(raw, expected_digest, pins)
            if descriptor.key in entries:
                raise ErpRegistryError("ERP connector version is registered more than once")
            entries[descriptor.key] = descriptor
        if not entries:
            raise ErpRegistryError("ERP connector registry must not be empty")
        self._entries: Mapping[ErpConnectorKey, ErpConnectorDescriptor] = MappingProxyType(entries)

    def require(self, key: ErpConnectorKey) -> ErpConnectorDescriptor:
        descriptor = self._entries.get(key)
        if descriptor is None:
            raise ErpRegistryError("ERP connector version is not registered")
        return descriptor

    @property
    def keys(self) -> tuple[ErpConnectorKey, ...]:
        return tuple(sorted(
            self._entries, key=lambda key: (key.provider, key.product, key.product_version),
        ))


@dataclass(frozen=True, slots=True)
class ErpInstallationSelection:
    """Read-only selection from the existing installation authority.

    Configuration reference is opaque, not a path, URL or credential. Revision,
    manifest pin and operations come from governed server configuration.
    """

    binding: ErpInstallationBinding
    manifest_sha256: str
    configuration_profile: str
    configuration_reference: str
    configuration_revision: int
    enabled_operations: frozenset[str]
    active: bool

    def __post_init__(self) -> None:
        if (
            not isinstance(self.binding, ErpInstallationBinding)
            or not _digest(self.manifest_sha256)
            or not _token(self.configuration_profile)
            or not _token(self.configuration_reference)
            or type(self.configuration_revision) is not int
            or not 1 <= self.configuration_revision <= 2_147_483_647
            or type(self.active) is not bool
            or not isinstance(self.enabled_operations, frozenset)
            or len(self.enabled_operations) > 64
            or not all(_token(op) for op in self.enabled_operations)
        ):
            raise ErpRegistryError("ERP installation configuration is invalid")

    def configuration_payload(self) -> dict[str, object]:
        """Read-only metadata; never deserialized as installation authority."""
        return {
            "configuration_schema": "nfcore.erp-installation-selection/v1",
            "manifest_sha256": self.manifest_sha256,
            "configuration_profile": self.configuration_profile,
            "configuration_reference": self.configuration_reference,
            "configuration_revision": self.configuration_revision,
            "enabled_operations": sorted(self.enabled_operations),
            "active": self.active,
        }


class ErpInstallationAuthority(Protocol):
    """Port, not a new source of tenant identity or installation persistence.

    A concrete authority must resolve the current unique active installation for
    the canonical four-axis partition, including revocation and revision checks.
    No caller-supplied manifest or envelope may implement that authority.
    """

    def resolve_active(self, scope: ExecutionScope) -> ErpInstallationSelection | None: ...


@runtime_checkable
class ErpTransactionalInstallationAuthority(ErpInstallationAuthority, Protocol):
    """Optional same-UoW read/lock for persisted configuration authorities."""

    def resolve_active_in_transaction(
        self, scope: ExecutionScope, uow: FiscalUnitOfWork,
    ) -> ErpInstallationSelection | None: ...


def resolve_active_installation(
    authority: ErpInstallationAuthority, scope: ExecutionScope,
    *, uow: FiscalUnitOfWork | None = None,
) -> ErpInstallationSelection | None:
    if uow is not None and isinstance(authority, ErpTransactionalInstallationAuthority):
        return authority.resolve_active_in_transaction(scope, uow)
    return authority.resolve_active(scope)


@dataclass(frozen=True, slots=True)
class ResolvedErpConnector:
    descriptor: ErpConnectorDescriptor
    operation: ErpOperationDescriptor
    selection: ErpInstallationSelection


class ErpConnectorRuntime:
    """Declarative sandbox execution through the certified ERP-02 validator.

    Resolution alone is not authorization for external effects. Sandbox is
    disabled by default and never enabled in the production fiscal environment.
    """

    def __init__(
        self,
        registry: ErpConnectorRegistry,
        authority: ErpInstallationAuthority,
        *,
        sandbox_enabled: bool = False,
    ) -> None:
        if type(sandbox_enabled) is not bool:
            raise ErpRegistryError("ERP sandbox flag must be boolean")
        self._registry = registry
        self._authority = authority
        self._sandbox_enabled = sandbox_enabled

    def resolve(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        *, uow: FiscalUnitOfWork | None = None,
    ) -> ResolvedErpConnector:
        if (
            not isinstance(scope, ExecutionScope)
            or scope.host_namespace is None
            or not _token(installation_id)
            or not _token(operation_id)
        ):
            raise ErpRegistryError("ERP resolution requires a canonical scoped installation")
        selected = resolve_active_installation(self._authority, scope, uow=uow)
        if (
            not isinstance(selected, ErpInstallationSelection)
            or not selected.active
            or selected.binding.scope != scope
            or selected.binding.installation_id != installation_id
        ):
            raise ErpRegistryError("ERP installation is unavailable in this canonical scope")
        descriptor = self._registry.require(ErpConnectorKey.from_binding(selected.binding))
        declared = frozenset(op.operation_id for op in descriptor.operations)
        if (
            selected.manifest_sha256 != descriptor.manifest_sha256
            or selected.configuration_profile != descriptor.configuration_profile
            or not selected.enabled_operations.issubset(declared)
        ):
            raise ErpRegistryError("ERP installation configuration differs from the manifest")
        if operation_id not in selected.enabled_operations:
            raise ErpRegistryError("ERP operation is disabled for this installation")
        operation = descriptor.require_operation(operation_id)
        return ResolvedErpConnector(descriptor, operation, selected)

    def resolve_facts(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        *, uow: FiscalUnitOfWork | None = None,
    ) -> ResolvedErpConnector:
        resolved = self._resolve_sandbox(scope, installation_id, operation_id, uow=uow)
        if resolved.operation.capability != "facts.validation":
            raise ErpRegistryError("ERP operation is not a facts ingress")
        return resolved

    def resolve_mirror(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
    ) -> ResolvedErpConnector:
        resolved = self._resolve_sandbox(scope, installation_id, operation_id)
        if resolved.operation.capability != "fiscal_result.mirror":
            raise ErpRegistryError("ERP operation is not an archived mirror")
        return resolved

    def _resolve_sandbox(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        *, uow: FiscalUnitOfWork | None = None,
    ) -> ResolvedErpConnector:
        if (
            not isinstance(scope, ExecutionScope)
            or not self._sandbox_enabled
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            raise ErpRegistryError("ERP sandbox execution is not enabled for this environment")
        resolved = self.resolve(scope, installation_id, operation_id, uow=uow)
        if resolved.descriptor.engine != "canonical_facts_sandbox":
            raise ErpRegistryError("ERP connector is reference-only; execution is not declared")
        return resolved

    def validate_facts(
        self,
        scope: ExecutionScope,
        installation_id: str,
        operation_id: str,
        raw: bytes,
    ) -> ValidatedErpEnvelope:
        resolved = self.resolve_facts(scope, installation_id, operation_id)
        # Configuration cannot choose a callable, import module, URL or fiscal operation.
        validated = validate_erp_ingress(raw, resolved.selection.binding)
        mode = validated.payload()["delivery"]["mode"]
        if (
            mode != resolved.operation.delivery_mode
            or validated.record_kind not in resolved.operation.record_kinds
        ):
            raise ErpRegistryError("ERP facts are outside the declared operation contract")
        return validated
