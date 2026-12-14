"""Persisted Omie consent and pinned grant; no provider identity invention."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from kordena_fiscal.connectors.omie_v1_api import read_contract
from kordena_fiscal.domain import ExecutionScope
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding
from kordena_fiscal.integrations.erp_credentials import ErpCredentialGrant, ErpCredentialMethod
from kordena_fiscal.integrations.erp_installation_authority import ErpSandboxInstallationAuthority
from kordena_fiscal.integrations.erp_registry import ErpInstallationSelection
from kordena_fiscal.integrations.omie_v1 import (
    OMIE_KEY,
    OmieReviewRequired,
    omie_sandbox_registry,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork


class OmieSandboxInstallationAuthority(ErpSandboxInstallationAuthority):
    """Same receipt is the source of installation selection and consent."""

    _provider_key = OMIE_KEY
    _registry = staticmethod(omie_sandbox_registry)
    _error = OmieReviewRequired
    _schema = "nfcore.omie-internal-installation/v1"
    _namespace = "omie"

    def configure(
        self, binding: ErpInstallationBinding, *, active: bool, expected_revision: int,
        session_token: str, csrf_token: str, workload_id: str, caller_id: str,
        valid_from: datetime, expires_at: datetime, secret_revision: int,
        canonical_version: str, operations: frozenset[str] = frozenset({"read-product"}),
    ) -> ErpInstallationSelection:
        return self._change(
            binding, operations, active=active,
            expected_revision=expected_revision, session_token=session_token,
            csrf_token=csrf_token, metadata={
                "workload_id": workload_id, "caller_id": caller_id,
                "valid_from": valid_from.isoformat(), "expires_at": expires_at.isoformat(),
                "secret_revision": secret_revision, "canonical_version": canonical_version,
            },
        )

    def _grant(
        self, row: Mapping[str, object], selection: ErpInstallationSelection, operation: str,
    ) -> ErpCredentialGrant:
        contract = read_contract(operation)
        if contract is None or operation not in selection.enabled_operations:
            raise OmieReviewRequired("Omie installation operation unavailable")
        metadata = row.get("grant")
        if not isinstance(metadata, dict) or set(metadata) != {
            "workload_id", "caller_id", "valid_from", "expires_at",
            "secret_revision", "canonical_version",
        }:
            raise OmieReviewRequired("Omie installation grant missing")
        try:
            if any(not isinstance(metadata[key], str) for key in (
                "workload_id", "caller_id", "valid_from", "expires_at", "canonical_version",
            )) or type(metadata["secret_revision"]) is not int:
                raise ValueError
            return ErpCredentialGrant(
                selection=selection, operation_id=operation,
                method=ErpCredentialMethod.OMIE_APP_PAIR,
                workload_id=metadata["workload_id"], caller_id=metadata["caller_id"],
                consent_reference=selection.configuration_reference,
                consent_revision=selection.configuration_revision,
                required_scopes=frozenset({contract[1]}),
                consented_scopes=frozenset({contract[1]}),
                consent_active=selection.active,
                valid_from=datetime.fromisoformat(metadata["valid_from"]),
                expires_at=datetime.fromisoformat(metadata["expires_at"]),
                secret_revision=metadata["secret_revision"],
                canonical_version=metadata["canonical_version"],
                destination_url=contract[0],
            )
        except Exception:
            raise OmieReviewRequired("Omie installation grant invalid") from None

    def _validate_metadata(
        self, row: Mapping[str, object], selection: ErpInstallationSelection,
    ) -> None:
        supported = [op for op in selection.enabled_operations if read_contract(op) is not None]
        if not supported:
            raise OmieReviewRequired("Omie installation requires a supported read operation")
        for operation in supported:
            self._grant(row, selection, operation)

    def resolve_active_in_transaction(
        self, scope: ExecutionScope, uow: FiscalUnitOfWork,
    ) -> ErpInstallationSelection | None:
        selected = super().resolve_active_in_transaction(scope, uow)
        if selected is None:
            return None
        row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
        if row is None:
            return None
        for operation in selected.enabled_operations:
            if read_contract(operation) is not None:
                self._grant(row, selected, operation).assert_consent(self._now(scope))
        return selected

    def current(
        self, selection: ErpInstallationSelection, operation_id: str,
    ) -> ErpCredentialGrant | None:
        if read_contract(operation_id) is None or operation_id not in selection.enabled_operations:
            return None
        scope = selection.binding.scope
        try:
            with self._factory() as uow:
                if self.resolve_active_in_transaction(scope, uow) != selection:
                    return None
                row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
                return None if row is None else self._grant(row, selection, operation_id)
        except Exception:
            return None
