"""Authenticated Bridge projection over the certified atomic NFS-e executor."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import datetime
from typing import Any

from kordena_fiscal.compliance import (
    CapabilityReadinessError,
    CapabilityReadinessService,
    JurisdictionCapabilityError,
)
from kordena_fiscal.compliance.jurisdiction import JurisdictionCapabilityAmbiguityError
from kordena_fiscal.contract_packs import ProductContractPackRegistry
from kordena_fiscal.contract_packs.base import ProductContractPackError
from kordena_fiscal.control_plane.service import (
    ControlPlaneAuthorizationError,
    ControlPlaneNotFoundError,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.ports import (
    FiscalPersistenceError,
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
)
from kordena_fiscal.security.s2s import (
    AuthorizedFiscalRequest,
    FiscalCapability,
    WorkloadAuthenticationError,
    WorkloadAuthenticator,
)
from kordena_fiscal.web.app import HttpContractError

from .atomic_service_preparation import prepare_governed_service_nfse
from .fiscal_runtime import FiscalOperationHandler
from .governed_service_nfse import ServiceReviewConflictError, ServiceReviewReferenceError
from .ibge_municipality_catalog import (
    MunicipalityCatalogUnavailableError,
    validate_ibge_municipality,
)
from .sales_governance import GovernanceModuleDenied
from .service_preparation_admission import validate_service_preparation_admission
from .service_preparation_parser import CONTRACT, parse_service_preparation


def build_service_preparation_handler(
    factory: FiscalUnitOfWorkFactory, *,
    authenticator: WorkloadAuthenticator,
    packs: ProductContractPackRegistry,
    readiness: CapabilityReadinessService,
    registry_key: bytes,
    clock: Callable[[], datetime],
    environ: Mapping[str, str] | None = None,
) -> FiscalOperationHandler:
    """Use the same authenticator, registry and readiness as the canonical Bridge."""
    if len(registry_key) != 32:
        raise FiscalValidationError("Invalid governance key")

    def prepare(
        scope: ExecutionScope, envelope: Mapping[str, Any], command: str | None,
    ) -> Mapping[str, Any]:
        correlation = scope.correlation_id
        authority = envelope.get("authority")
        payload = envelope.get("request")
        if (
            set(envelope) != {"authority", "request"}
            or not isinstance(authority, AuthorizedFiscalRequest)
            or authority.scope != scope or authority.host_scope is None
            or authority.capability is not FiscalCapability.SERVICE_PREPARE
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
            or not packs.host_allows_extension(scope.host_namespace, authority.capability)
        ):
            raise HttpContractError(
                403, "SERVICE_PREPARATION_SCOPE_DENIED",
                "Exact authenticated service preparation scope required", correlation,
            )
        if not isinstance(payload, dict) or not isinstance(command, str) or not command:
            raise HttpContractError(
                400, "INVALID_FISCAL_REQUEST", "Invalid service preparation request", correlation,
            )
        try:
            parsed = parse_service_preparation(
                payload, scope=scope, validate_municipality=validate_ibge_municipality,
            )
            now = clock()
            # Read-only early gate for clear denials. The atomic executor rechecks
            # all authoritative admission facts inside the transaction.
            validate_service_preparation_admission(
                authority, unit_of_work_factory=factory, registry=packs, readiness=readiness,
                use_case_id=parsed.intent.use_case_id,
                operation_kind=parsed.operation.operation_kind,
                idempotency_key=command, instant=now,
            )
            result = prepare_governed_service_nfse(
                factory=factory, authorized=authority, authenticator=authenticator,
                packs=packs, readiness=readiness, operation=parsed.operation,
                intent=parsed.intent, idempotency_key=command, registry_key=registry_key,
                now=now, environ=environ,
            )
        except WorkloadAuthenticationError as exc:
            raise HttpContractError(
                401, "WORKLOAD_AUTHENTICATION_FAILED", "Workload credential is not usable",
                correlation,
            ) from exc
        except JurisdictionCapabilityAmbiguityError as exc:
            raise HttpContractError(
                503, "CAPABILITY_AUTHORITY_UNAVAILABLE", "Capability authority is unavailable",
                correlation,
            ) from exc
        except (
            CapabilityReadinessError, JurisdictionCapabilityError, ProductContractPackError,
            ControlPlaneAuthorizationError, ControlPlaneNotFoundError, GovernanceModuleDenied,
        ) as exc:
            raise HttpContractError(
                403, "SERVICE_PREPARATION_SCOPE_DENIED",
                "Service preparation is not authorized for requested scope", correlation,
            ) from exc
        except (ServiceReviewConflictError, ServiceReviewReferenceError) as exc:
            raise HttpContractError(
                409, "SERVICE_REVIEW_REQUIRED", "Approved service review is required", correlation,
            ) from exc
        except PersistenceConflictError as exc:
            raise HttpContractError(
                409, "SERVICE_PREPARATION_CONFLICT",
                "Service preparation source or command conflicts", correlation,
            ) from exc
        except (MunicipalityCatalogUnavailableError, FiscalPersistenceError, OSError) as exc:
            raise HttpContractError(
                503, "SERVICE_PREPARATION_AUTHORITY_UNAVAILABLE",
                "Service preparation authority is unavailable", correlation,
            ) from exc
        except FiscalValidationError as exc:
            raise HttpContractError(
                400, "INVALID_FISCAL_REQUEST", "Invalid service preparation facts", correlation,
            ) from exc
        return {
            "contract_version": CONTRACT,
            "document_kind": "nfse",
            "document_id": result.request.document.document_id,
            "status": result.lifecycle.state.value,
            "environment": scope.environment.value,
            "replay": result.replay,
            "transmitted": False,
            "fiscal_authorization": "not_inferred_from_preparation",
            "provenance": asdict(result.provenance),
        }

    return prepare
