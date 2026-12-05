"""Read-only Bridge adapter over the shared, governed readiness authority."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from kordena_fiscal.compliance import CapabilityReadinessService, JurisdictionCapabilityError
from kordena_fiscal.compliance.capability_declarations_v1 import DECLARATION_VERSION
from kordena_fiscal.compliance.jurisdiction import JurisdictionCapabilityNotDeclaredError
from kordena_fiscal.control_plane.capability import (
    CapabilityControlContext,
    CapabilityEnvironmentNotEnabledError,
    CapabilityProfileNotFoundError,
    CapabilityUnitNotFoundError,
    resolve_capability_jurisdiction,
)
from kordena_fiscal.domain import ExecutionScope, FiscalDocumentKind, FiscalValidationError
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory, PersistenceStateError
from kordena_fiscal.web.app import HttpContractError

from .fiscal_runtime import FiscalOperationHandler


def build_capability_query_handler(
    unit_of_work_factory: FiscalUnitOfWorkFactory,
    *,
    readiness: CapabilityReadinessService,
    clock: Callable[[], datetime],
) -> FiscalOperationHandler:
    """Accept only the canonical scope produced by the authenticated Bridge."""

    def query(
        scope: ExecutionScope,
        payload: Mapping[str, Any],
        idempotency_key: str | None,
    ) -> Mapping[str, Any]:
        del idempotency_key
        correlation = scope.correlation_id
        if set(payload) - {"document_kind", "state_code", "municipality_ibge_code"}:
            raise FiscalValidationError("unexpected capability query field")
        kind_value = payload.get("document_kind")
        if not isinstance(kind_value, str):
            raise FiscalValidationError("document_kind is required")
        try:
            kind = FiscalDocumentKind(kind_value)
        except ValueError as exc:
            raise FiscalValidationError("invalid document_kind") from exc
        if scope.host_namespace is None:
            raise HttpContractError(
                403, "FISCAL_BINDING_REQUIRED", "Exact fiscal binding is required", correlation,
            )
        instant = clock()
        context = CapabilityControlContext(
            host_namespace=scope.host_namespace,
            tenant_id=scope.tenant_id,
            unit_id=scope.unit_id,
            environment=scope.environment,
            document_kind=kind,
            instant=instant,
        )
        try:
            jurisdiction = resolve_capability_jurisdiction(
                unit_of_work_factory, context=context,
            )
        except CapabilityUnitNotFoundError as exc:
            raise HttpContractError(
                403, "CAPABILITY_UNIT_NOT_CONFIGURED",
                "Authorized fiscal unit is not onboarded", correlation,
            ) from exc
        except CapabilityEnvironmentNotEnabledError as exc:
            raise HttpContractError(
                403, "CAPABILITY_ENVIRONMENT_NOT_ENABLED",
                "Fiscal environment is not enabled", correlation,
            ) from exc
        except CapabilityProfileNotFoundError as exc:
            raise HttpContractError(
                403, "CAPABILITY_PROFILE_NOT_CONFIGURED",
                "No effective fiscal profile", correlation,
            ) from exc
        except PersistenceStateError as exc:
            raise HttpContractError(
                503, "CAPABILITY_AUTHORITY_UNAVAILABLE",
                "Fiscal profile authority is unavailable", correlation,
            ) from exc

        for field, expected in (
            ("state_code", jurisdiction.state_code),
            ("municipality_ibge_code", jurisdiction.municipality_ibge_code),
        ):
            if field in payload and (
                not isinstance(payload[field], str) or payload[field] != expected
            ):
                raise HttpContractError(
                    400, "CAPABILITY_JURISDICTION_MISMATCH",
                    "Claimed jurisdiction differs from the effective profile", correlation,
                )
        try:
            snapshot = readiness.query(
                jurisdiction=jurisdiction, document_kind=kind,
                environment=scope.environment, instant=instant,
            )
        except JurisdictionCapabilityNotDeclaredError:
            # This is a read projection, never a synthesized declaration or action.
            return {
                "contract_version": "1.0.0",
                "readiness": "CONTRACT_ONLY",
                "capability_version": "undeclared",
                "capabilities": [],
                "correlation_id": correlation,
                "provenance": f"nfcore:capability-declarations:v{DECLARATION_VERSION}:undeclared",
            }
        except JurisdictionCapabilityError as exc:
            raise HttpContractError(
                503, "CAPABILITY_AUTHORITY_UNAVAILABLE",
                "Capability declaration cannot be resolved", correlation,
            ) from exc
        return snapshot.to_bridge_response(correlation_id=correlation)

    return query
