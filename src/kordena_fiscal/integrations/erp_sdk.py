"""ERP-07 connector authoring SDK: offline, declarative and non-authorizing.

A generated manifest is only a candidate artifact. The existing registry
validates exact versions and externally approved digests. This module never
registers an installation, activates a transport or executes a fiscal action.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import canonical_erp_json
from kordena_fiscal.integrations.erp_mapping import MAPPING_VERSION, ErpMappingEngine
from kordena_fiscal.integrations.erp_registry import (
    MANIFEST_VERSION,
    ErpConnectorDescriptor,
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpOperationDescriptor,
    ErpRegistryError,
    ResolvedErpConnector,
)


@dataclass(frozen=True, slots=True)
class ConnectorCandidate:
    """Immutable bytes and content digest; not an approval."""

    manifest: bytes
    sha256: str
    descriptor: ErpConnectorDescriptor


@dataclass(frozen=True, slots=True)
class ConnectorCompatibility:
    """Conservative structural comparison, never certification by itself."""

    compatible: bool
    reasons: tuple[str, ...]


def build_sandbox_candidate(
    *,
    provider: str,
    product: str,
    product_version: str,
    revision: str,
    configuration_profile: str,
    source_reference: str,
    source_sha256: str,
    approved_source_contracts: Mapping[str, str],
    operations: Iterable[ErpOperationDescriptor],
) -> ConnectorCandidate:
    """Generate a manifest through the canonical, closed registry schema.

    Source contract pins must be supplied independently. Runtime execution
    still requires an active scoped installation and explicit sandbox flag.
    """
    manifest = canonical_erp_json({
        "manifest_version": MANIFEST_VERSION,
        "revision": revision,
        "configuration_schema": "nfcore.erp-installation-selection/v1",
        "provider": provider,
        "product": product,
        "product_version": product_version,
        "engine": "canonical_facts_sandbox",
        "source_contract": {
            "reference": source_reference,
            "sha256": source_sha256,
        },
        "configuration_profile": configuration_profile,
        "operations": [
            {
                "operation_id": operation.operation_id,
                "capability": operation.capability,
                "protocol": operation.protocol,
                "delivery_mode": operation.delivery_mode,
                "schema_ref": operation.schema_ref,
                "record_kinds": sorted(operation.record_kinds),
            }
            for operation in operations
        ],
    })
    digest = hashlib.sha256(manifest).hexdigest()
    registry = ErpConnectorRegistry(
        [(manifest, digest)], approved_source_contracts=approved_source_contracts,
    )
    descriptor = registry.require(ErpConnectorKey(provider, product, product_version))
    return ConnectorCandidate(manifest, digest, descriptor)


def compare_connector_versions(
    previous: ErpConnectorDescriptor,
    candidate: ErpConnectorDescriptor,
) -> ConnectorCompatibility:
    """Check that an explicit version change preserves declared capabilities.

    Compatibility is deliberately conservative: a changed source contract or
    installation profile requires re-review even when operations look alike.
    A compatible result still requires mapping, transport and durability tests.
    """
    reasons: list[str] = []
    if (
        previous.key.provider != candidate.key.provider
        or previous.key.product != candidate.key.product
    ):
        reasons.append("CONNECTOR_IDENTITY_CHANGED")
    if previous.key.product_version == candidate.key.product_version:
        reasons.append("EXPLICIT_VERSION_REQUIRED")
    if previous.engine != candidate.engine:
        reasons.append("ENGINE_CHANGED")
    if (
        previous.source_reference != candidate.source_reference
        or previous.source_sha256 != candidate.source_sha256
    ):
        reasons.append("SOURCE_CONTRACT_CHANGED")
    if (
        previous.configuration_profile != candidate.configuration_profile
        or previous.configuration_schema != candidate.configuration_schema
    ):
        reasons.append("CONFIGURATION_PROFILE_CHANGED")
    for old in previous.operations:
        try:
            new = candidate.require_operation(old.operation_id)
        except ErpRegistryError:
            reasons.append(f"OPERATION_REMOVED:{old.operation_id}")
            continue
        if (
            old.capability != new.capability
            or old.protocol != new.protocol
            or old.delivery_mode != new.delivery_mode
            or old.schema_ref != new.schema_ref
        ):
            reasons.append(f"OPERATION_CONTRACT_CHANGED:{old.operation_id}")
        if not old.record_kinds.issubset(new.record_kinds):
            reasons.append(f"RECORD_KIND_REMOVED:{old.operation_id}")
    return ConnectorCompatibility(not reasons, tuple(reasons))


@dataclass(frozen=True, slots=True)
class MappingCandidate:
    """Canonical mapping profile and candidate digest, not an activation."""

    profile: bytes
    sha256: str


def build_mapping_candidate(
    runtime: ErpConnectorRuntime,
    resolved: ResolvedErpConnector,
    *,
    mapping_id: str,
    revision: int,
    record_kind: str,
    rules: Iterable[Mapping[str, object]],
) -> MappingCandidate:
    """Create the ERP-05 profile from a trusted, current registry resolution.

    Compile through the existing mapping engine. Never infer fiscal fields or
    change a profile's pin during execution. Governance must approve the
    resulting exact bytes independently before the mapping is used.
    """
    selected = resolved.selection
    binding = selected.binding
    if (
        binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or runtime.resolve_facts(
            binding.scope, binding.installation_id, resolved.operation.operation_id,
        ) != resolved
        or record_kind not in resolved.operation.record_kinds
    ):
        raise ErpRegistryError("ERP SDK mapping requires a current declared sandbox operation")
    profile = canonical_erp_json({
        "mapping_version": MAPPING_VERSION,
        "mapping_id": mapping_id,
        "revision": revision,
        "provider": binding.provider,
        "product": binding.product,
        "product_version": binding.product_version,
        "manifest_sha256": resolved.descriptor.manifest_sha256,
        "source_contract_sha256": resolved.descriptor.source_sha256,
        "configuration_reference": selected.configuration_reference,
        "configuration_revision": selected.configuration_revision,
        "operation_id": resolved.operation.operation_id,
        "record_kind": record_kind,
        "rules": [dict(rule) for rule in rules],
    })
    digest = hashlib.sha256(profile).hexdigest()
    ErpMappingEngine(runtime, mapping=profile, approved_sha256=digest)
    if runtime.resolve_facts(
        binding.scope, binding.installation_id, resolved.operation.operation_id,
    ) != resolved:
        raise ErpRegistryError("ERP SDK mapping selection changed during authoring")
    return MappingCandidate(profile, digest)
