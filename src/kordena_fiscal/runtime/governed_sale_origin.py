"""Authenticated provenance in the existing source receipt; never authorizes I/O."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from collections.abc import Callable, Mapping
from datetime import datetime
from enum import StrEnum
from typing import Any

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import FiscalArchiveKind
from kordena_fiscal.compliance import CapabilityReadinessError, FiscalActionCapability
from kordena_fiscal.contract_packs import ProductContractPackDescriptor
from kordena_fiscal.documents.serialization import _issuer, _product
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalValidationError,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.gateway import AuthorizationRequest
from kordena_fiscal.lifecycle import FiscalDocumentState
from kordena_fiscal.operations import FiscalOperationKind
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.s2s import (
    AuthorizedFiscalRequest,
    FiscalCapability,
    WorkloadAuthorizationError,
)

from .bridge_preparation_identity import (
    GOVERNED_SALE_SOURCE_TYPE,
    RAW_SALE_SOURCE_TYPE,
    legacy_bridge_source_key,
    legacy_sales_source_id,
)
from .governed_sale_review import reference, review_material, sha256, validate_source
from .sales_governance import (
    MODULE_ID,
    GovernanceModuleDenied,
    GovernedRegistry,
    canonical,
    exact_binding,
    require_registry_module,
)

ORIGIN_CONTRACT = "nfcore.governed-sale-origin/v1"
INPUT_MEDIA_TYPE = "application/vnd.nfcore.preparation-input.v1+json"


class SaleOriginClassification(StrEnum):
    """Classification only; none of these values authorizes a fiscal action."""

    GOVERNANCE_REQUIRED = "governance_required"
    LEGACY_BRIDGE_UNVERIFIED = "legacy_bridge_unverified"
    RAW_BRIDGE_ATTESTED = "raw_bridge_attested"
    PORTAL = "portal"


def _prepared_sale(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
) -> tuple[AuthorizationRequest, dict[str, Any], FiscalDocumentKind, str]:
    """Use the existing archived input and durable attempt, not the ID prefix."""
    prepared = FiscalApplicationService._load_prepared_from_uow(uow, scope, document_id)
    if not isinstance(prepared, AuthorizationRequest):
        raise PersistenceStateError("Governed sale requires a prepared XML document")
    inputs = [
        entry for entry in uow.archive.list_for_document(scope, document_id)
        if entry.kind is FiscalArchiveKind.OTHER and entry.media_type == INPUT_MEDIA_TYPE
    ]
    if len(inputs) != 1:
        raise PersistenceStateError("One original sale preparation input required")
    try:
        content = inputs[0].content
        if hashlib.sha256(content).hexdigest() != prepared.request_fingerprint:
            raise ValueError("input fingerprint mismatch")
        document = json.loads(content)["document"]
        if not isinstance(document, dict) or document["document_id"] != document_id:
            raise ValueError("document mismatch")
        saved_scope = document["scope"]
        if (
            saved_scope["tenant_id"] != scope.tenant_id
            or saved_scope["unit_id"] != scope.unit_id
            or saved_scope["environment"] != scope.environment.value
            or saved_scope.get("host_namespace") != scope.host_namespace
        ):
            raise ValueError("scope mismatch")
        source = document["source"]
        source_type = source["source_type"]
        if source_type not in {
            GOVERNED_SALE_SOURCE_TYPE, RAW_SALE_SOURCE_TYPE,
            "nfcore-bridge-sale", "nfcore-portal-sale",
        }:
            raise ValueError("not an archived sale")
        source_id = source["source_id"]
        if not isinstance(source_id, str) or not source_id:
            raise ValueError("invalid archived source identity")
        if source_type == RAW_SALE_SOURCE_TYPE:
            legacy_id, commitment = source_id.split(":")
            source_id = sha256(legacy_id)
            sha256(commitment)
        elif source_type != "nfcore-portal-sale":
            source_id = sha256(source_id)
        kind = FiscalDocumentKind(document["document_kind"])
        model = {FiscalDocumentKind.NFE: "55", FiscalDocumentKind.NFCE: "65"}
        if kind not in model or prepared.access_key.value[20:22] != model[kind]:
            raise ValueError("document model mismatch")
    except (KeyError, TypeError, ValueError, FiscalValidationError) as exc:
        raise PersistenceStateError("Original sale preparation input invalid") from exc
    return prepared, document, kind, source_id


def classify_sale_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
) -> SaleOriginClassification:
    """Classify the fingerprinted input even when the source receipt is missing.

    The historical Bridge marker predates authenticated provenance; an absent
    proof cannot establish that such a sale was originally ungoverned.
    """
    _, document, _, source_id = _prepared_sale(uow, scope, document_id)
    source_type = document["source"]["source_type"]
    if source_type == GOVERNED_SALE_SOURCE_TYPE:
        return SaleOriginClassification.GOVERNANCE_REQUIRED
    if source_type == RAW_SALE_SOURCE_TYPE:
        return SaleOriginClassification.RAW_BRIDGE_ATTESTED
    if source_type == "nfcore-portal-sale":
        return SaleOriginClassification.PORTAL
    record = uow.commercial.configuration_command_record(
        scope, legacy_bridge_source_key(scope, source_id),
    )
    if record is not None:
        _, receipt = record
        if receipt is not None and ({"governed_origin", "origin_pin"} & receipt.keys()):
            return SaleOriginClassification.GOVERNANCE_REQUIRED
    return SaleOriginClassification.LEGACY_BRIDGE_UNVERIFIED


def _pin(registry: GovernedRegistry, origin: Mapping[str, object]) -> str:
    return hmac.new(
        registry.key, canonical([ORIGIN_CONTRACT, list(registry.scope.identity_material), origin]),
        hashlib.sha256,
    ).hexdigest()


def build_governed_sale_receipt(
    registry: GovernedRegistry, pack: ProductContractPackDescriptor, document_id: str,
    source_key: str, fingerprint: str, *, source: Any, review: Any,
) -> dict[str, object]:
    """Called only by the trusted preparation UoW; no independent reservation."""
    scope = registry.scope
    if (
        scope.environment is not FiscalEnvironment.HOMOLOGATION
        or scope.host_namespace is None
        or pack.host_namespace != scope.host_namespace
        or "fiscal.sale.governed.prepare" not in pack.bridge_extensions
    ):
        raise FiscalValidationError("Declared governed sale preparation required")
    external_id, number, pin = reference(review)
    source_data = validate_source(registry, source, sha256(external_id))
    _, reviewed = registry.pinned_approved_revision("review", external_id, number, pin)
    prepared, document, kind, source_id = _prepared_sale(registry.uow, scope, document_id)
    if document["source"]["source_type"] not in {
        GOVERNED_SALE_SOURCE_TYPE, "nfcore-bridge-sale",
    }:
        raise PersistenceStateError("Governed sale requires a Bridge source")
    host = HostScope(HostNamespace(scope.host_namespace), registry.tenant, registry.unit)
    expected_source = legacy_sales_source_id(host, external_id)
    expected_key = legacy_bridge_source_key(scope, expected_source)
    expected_id = "native-sale-" + hashlib.sha256(
        json.dumps([*scope.identity_material, kind.value, expected_source]).encode(),
    ).hexdigest()[:40]
    cases = [
        case for case in pack.use_cases
        if FiscalOperationKind.SALE in case.operation_kinds and kind in case.document_kinds
    ]
    if (
        reviewed.get("source") != source_data or reviewed.get("document_kind") != kind.value
        or source_id != expected_source or source_key != expected_key
        or document_id != expected_id or len(cases) != 1
    ):
        raise PersistenceStateError("Governed sale original identity inconsistent")
    issuer = document["issuer"]
    origin: dict[str, object] = {
        "contract_version": ORIGIN_CONTRACT,
        "document_id": document_id,
        "document_kind": kind.value,
        "source_key": source_key,
        "source_fingerprint": sha256(fingerprint),
        "binding_id": registry.binding,
        "source": source_data,
        "review": {"external_id": external_id, "version": number, "pin": pin},
        "policy_sha256": sha256(reviewed.get("policy_sha256")),
        "issuer_profile_id": issuer["profile_id"],
        "issuer_profile_version": issuer["version"],
        "pack_id": pack.pack_id,
        "pack_version": pack.version,
        "use_case_id": cases[0].use_case_id,
        "request_fingerprint": prepared.request_fingerprint,
        "signed_xml_sha256": hashlib.sha256(prepared.signed_xml).hexdigest(),
    }
    return {
        "document_id": document_id,
        "governed_origin": origin,
        "origin_pin": _pin(registry, origin),
    }


def require_governed_sale_origin(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    tenant: str, unit: str, registry_key: bytes, pack: ProductContractPackDescriptor,
) -> Mapping[str, object]:
    """Read historical proof without consulting current approval or mutating the ledger.

    A missing historical receipt is not evidence of an ungoverned sale. A
    subsequent lifecycle gate must distinguish this state explicitly.
    """
    _, _, _, source_id = _prepared_sale(uow, scope, document_id)
    source_key = legacy_bridge_source_key(scope, source_id)
    record = uow.commercial.configuration_command_record(scope, source_key)
    if record is None:
        raise PersistenceStateError("Governed sale source unavailable")
    fingerprint, receipt = record
    if receipt is None:
        raise PersistenceStateError("Governed sale source unavailable")
    origin = receipt.get("governed_origin")
    saved_pin = receipt.get("origin_pin")
    if not isinstance(origin, dict) or not isinstance(saved_pin, str):
        raise PersistenceStateError("Historical governed sale provenance unavailable")
    try:
        registry = GovernedRegistry(uow, scope, tenant, unit, registry_key)
        if not hmac.compare_digest(saved_pin, _pin(registry, origin)):
            raise PersistenceStateError("Governed sale provenance authentication failed")
        expected = build_governed_sale_receipt(
            registry, pack, document_id, source_key, fingerprint,
            source=origin.get("source"), review=origin.get("review"),
        )
    except (FiscalValidationError, KeyError, TypeError, ValueError) as exc:
        raise PersistenceStateError("Governed sale provenance inconsistent") from exc
    if dict(receipt) != expected:
        raise PersistenceStateError("Governed sale provenance inconsistent")
    return dict(origin)


def _require_current_sale_profiles(
    uow: FiscalUnitOfWork, scope: ExecutionScope, host: HostScope,
    document: Mapping[str, Any], now: datetime,
) -> None:
    issuer = uow.control_plane.resolve_profile(
        host_namespace=host.namespace.value, tenant_id=scope.tenant_id,
        unit_id=scope.unit_id, environment=scope.environment, instant=now,
    )
    if (
        issuer is None or issuer.scope.identity_partition_key != scope.identity_partition_key
        or _issuer(issuer) != document["issuer"]
    ):
        raise PersistenceConflictError("Current issuer differs from archived issuer")
    for line in document["items"]:
        archived_product = line["product"]
        product = uow.commercial.resolve_product_profile(
            tenant_id=scope.tenant_id, unit_id=scope.unit_id,
            environment=scope.environment, product_id=archived_product["product_id"],
            instant=now,
        )
        if (
            product is None or product.scope.identity_partition_key != scope.identity_partition_key
            or _product(product) != archived_product
        ):
            raise PersistenceConflictError("Current product differs from archived product")


def require_current_governed_sale_review(
    uow: FiscalUnitOfWork, scope: ExecutionScope, document_id: str,
    host: HostScope, registry_key: bytes, pack: ProductContractPackDescriptor,
    clock: Callable[[], datetime],
) -> datetime:
    """Recheck current approved facts in the caller's active UoW before a new claim.

    This is deliberately not called for a historical query or terminal replay.
    It does not select a provider, claim a dispatch, or grant fiscal readiness.
    """
    if host.namespace.value != scope.host_namespace:
        raise FiscalValidationError("Exact governed sale host required")
    uow.lock_service_preparation_authority(scope, host, MODULE_ID)
    require_registry_module(uow, scope)
    origin = require_governed_sale_origin(
        uow, scope, document_id, host.tenant_id, host.unit_id, registry_key, pack,
    )
    registry = GovernedRegistry(uow, scope, host.tenant_id, host.unit_id, registry_key)
    external_id, number, pin = reference(origin["review"])
    _, document, kind, _ = _prepared_sale(uow, scope, document_id)
    try:
        facts = registry.approved("review", external_id, number, pin, now=clock(), lock=True)
        # Existing preparation authority resolves and locks product and recipient
        # review heads, and checks policy, issuer and fiscal decisions.
        review_material(registry, external_id, facts, now=clock())
        now = clock()
        facts = registry.approved("review", external_id, number, pin, now=now)
        material = review_material(registry, external_id, facts, now=now)
        if (
            material["source"] != origin["source"]
            or material["document_kind"] != kind.value
            or material["policy_sha256"] != origin["policy_sha256"]
        ):
            raise PersistenceConflictError("Current reviewed sale differs from original facts")
        _require_current_sale_profiles(uow, scope, host, document, now)
        return now
    except FiscalValidationError as exc:
        raise PersistenceConflictError("Current governed sale approval unavailable") from exc

def _require_historical_sale_issuer(
    uow: FiscalUnitOfWork, scope: ExecutionScope, host: HostScope,
    document: Mapping[str, Any], prepared: AuthorizationRequest, instant: datetime,
) -> None:
    """Recovery may not query a document belonging to a reassigned fiscal unit."""
    uow.lock_service_preparation_authority(scope, host, None)
    try:
        exact_binding(uow, scope, host.tenant_id, host.unit_id)
    except FiscalValidationError as exc:
        raise PersistenceConflictError("Current historical recovery binding differs") from exc
    issuer = uow.control_plane.resolve_profile(
        host_namespace=host.namespace.value, tenant_id=scope.tenant_id,
        unit_id=scope.unit_id, environment=scope.environment, instant=instant,
    )
    archived = document["issuer"]
    address = archived["address"]
    if (
        issuer is None or issuer.scope.identity_partition_key != scope.identity_partition_key
        or issuer.cnpj.value != archived["cnpj"]
        or archived["cnpj"] != prepared.access_key.value[6:20]
        or issuer.address.jurisdiction.state_code != address["state_code"]
        or issuer.address.jurisdiction.municipality_ibge_code != address["municipality_ibge_code"]
    ):
        raise PersistenceConflictError("Current issuer identity differs from historical sale")


def require_sale_lifecycle_origin(
    uow: FiscalUnitOfWork, authority: AuthorizedFiscalRequest, document_id: str,
    registry_key: bytes | None, pack: ProductContractPackDescriptor,
    clock: Callable[[], datetime], first_dispatch: bool, *, raw_issue_enabled: bool = False,
    legacy_preparation: Mapping[str, Any] | None = None,
) -> tuple[FiscalDocumentKind, BrazilianJurisdiction, datetime]:
    """Validate the bound historical source and the independent action.

    The original Bridge form has no authenticated review or binding proof.
    Its first dispatch is denied; an already claimed transmission requires
    identity evidence from exact source replay. Raw claims need explicit enablement.
    Neither historical path can create a new approval or retransmit.
    """
    scope, host = authority.scope, authority.host_scope
    if (
        host is None
        or pack.host_namespace != scope.host_namespace
        or host.namespace != authority.caller.identity.host_namespace
        or host.namespace.value != scope.host_namespace
        or scope.environment is not FiscalEnvironment.HOMOLOGATION
        or authority.capability not in {FiscalCapability.ISSUE, FiscalCapability.RECONCILE}
        or authority.capability not in authority.caller.identity.capabilities
        or scope.environment not in authority.caller.identity.environments
        or not any(
            grant.tenant_id == host.tenant_id and grant.unit_id == host.unit_id
            for grant in authority.caller.identity.scope_grants
        )
    ):
        raise WorkloadAuthorizationError("Exact bound sale lifecycle scope required")
    try:
        exact_binding(uow, scope, host.tenant_id, host.unit_id)
    except FiscalValidationError as exc:
        raise WorkloadAuthorizationError("Exact sale binding required") from exc
    prepared, document, kind, _ = _prepared_sale(uow, scope, document_id)
    classification = classify_sale_origin(uow, scope, document_id)
    action = (
        FiscalActionCapability.ISSUE if authority.capability is FiscalCapability.ISSUE
        else FiscalActionCapability.RECONCILE
    )
    state = uow.lifecycle.get(document_id)
    if (
        action is FiscalActionCapability.RECONCILE
        and state is not None
        and state.state is FiscalDocumentState.READY_TO_TRANSMIT
    ):
        raise PersistenceConflictError("Sale recovery requires prior transmission")
    extension = (
        FiscalCapability.SALE_GOVERNED_PREPARE.value
        if classification is SaleOriginClassification.GOVERNANCE_REQUIRED
        else FiscalCapability.SALE_PREPARE.value
    )
    historical_recovery = action is FiscalActionCapability.RECONCILE and classification in {
        SaleOriginClassification.LEGACY_BRIDGE_UNVERIFIED,
        SaleOriginClassification.RAW_BRIDGE_ATTESTED,
    }
    if legacy_preparation is not None and (
        not historical_recovery
        or classification is not SaleOriginClassification.LEGACY_BRIDGE_UNVERIFIED
    ):
        raise FiscalValidationError("Historical preparation is only accepted for legacy recovery")
    if not historical_recovery and extension not in pack.bridge_extensions:
        raise WorkloadAuthorizationError("Declared sale preparation extension required")
    cases = [
        case for case in pack.use_cases
        if FiscalOperationKind.SALE in case.operation_kinds and kind in case.document_kinds
    ]
    if len(cases) != 1 or action not in cases[0].fiscal_actions:
        raise CapabilityReadinessError("Independent sale use-case action not declared")
    if classification is SaleOriginClassification.GOVERNANCE_REQUIRED:
        if registry_key is None:
            raise PersistenceStateError("Sale registry authority unavailable")
        origin = require_governed_sale_origin(
            uow, scope, document_id, host.tenant_id, host.unit_id, registry_key, pack,
        )
        if origin["use_case_id"] != cases[0].use_case_id:
            raise PersistenceStateError("Historical sale use case differs")
        if first_dispatch:
            try:
                instant = require_current_governed_sale_review(
                    uow, scope, document_id, host, registry_key, pack, clock,
                )
            except GovernanceModuleDenied as exc:
                raise WorkloadAuthorizationError("Sale governance module unavailable") from exc
        else:
            instant = clock()
    elif classification is SaleOriginClassification.RAW_BRIDGE_ATTESTED:
        from .native_sale_policy import load_sale_policy
        from .raw_sale_origin import require_raw_sale_origin

        origin = require_raw_sale_origin(
            uow, scope, document_id, host, pack, legacy=False, historical=historical_recovery,
        )
        if first_dispatch:
            if not raw_issue_enabled:
                raise WorkloadAuthorizationError("Raw sale dispatch is not explicitly enabled")
            uow.lock_service_preparation_authority(scope, host, None)
            origin = require_raw_sale_origin(uow, scope, document_id, host, pack, legacy=False)
            _, policy_pin, _ = load_sale_policy(os.environ, scope, kind)
            if policy_pin != origin["policy_sha256"]:
                raise PersistenceConflictError("Current raw sale policy differs from original")
            instant = clock()
            _require_current_sale_profiles(uow, scope, host, document, instant)
        else:
            instant = clock()
            if historical_recovery:
                _require_historical_sale_issuer(uow, scope, host, document, prepared, instant)
    elif classification is SaleOriginClassification.LEGACY_BRIDGE_UNVERIFIED:
        from .raw_sale_origin import attest_legacy_sale_recovery, require_raw_sale_origin

        if first_dispatch:
            raise PersistenceConflictError("Original sale approval requires verification")
        if state is None or state.state is FiscalDocumentState.READY_TO_TRANSMIT:
            raise PersistenceConflictError("Legacy recovery requires prior transmission")
        instant = clock()
        if historical_recovery:
            _require_historical_sale_issuer(uow, scope, host, document, prepared, instant)
            if legacy_preparation is not None:
                attest_legacy_sale_recovery(
                    uow, scope, document_id, host, pack, legacy_preparation,
                )
        require_raw_sale_origin(uow, scope, document_id, host, pack, legacy=True)
    else:
        raise WorkloadAuthorizationError("Portal sale is not a Bridge operation")
    address = document["issuer"]["address"]
    jurisdiction = BrazilianJurisdiction(
        address["state_code"], address["municipality_ibge_code"],
    )
    return kind, jurisdiction, instant
