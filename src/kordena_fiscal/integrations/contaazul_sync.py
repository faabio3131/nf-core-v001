"""Conta Azul sandbox. No socket, token exchange, production registration or fiscal write."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.contaazul_v1 import (
    KEY,
    MANIFEST,
    OPERATION,
    ReviewRequired,
    SandboxIngress,
    SourceProof,
    decode,
    identifier,
    project,
    sandbox_registry,
)
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding, canonical_erp_json
from kordena_fiscal.integrations.erp_credentials import (
    ErpCredentialGrant,
    ErpCredentialMethod,
    ErpPreparedCredential,
)
from kordena_fiscal.integrations.erp_ingress import ErpIngressReceipt
from kordena_fiscal.integrations.erp_installation_authority import ErpSandboxInstallationAuthority
from kordena_fiscal.integrations.erp_registry import ErpConnectorKey, ErpInstallationSelection
from kordena_fiscal.persistence.ports import FiscalUnitOfWork

SCOPES = frozenset({"openid", "profile", "aws.cognito.signin.user.admin"})
ORIGIN = "https://api-v2.contaazul.com/v1/produtos"


ROUTES = {
    OPERATION: ORIGIN,
    "read-partner": "https://api-v2.contaazul.com/v1/pessoas",
    "read-sale": "https://api-v2.contaazul.com/v1/venda",
    "read-payment": "https://api-v2.contaazul.com/v1/financeiro/eventos-financeiros/parcelas",
}


class ContaAzulInstallation(ErpSandboxInstallationAuthority):
    _provider_key = KEY
    _registry = staticmethod(sandbox_registry)
    _error = ReviewRequired
    _schema = "nfcore.contaazul-installation/v1"
    _namespace = "contaazul"

    def transaction(self) -> FiscalUnitOfWork:
        return self._factory()

    def instant(self, scope: ExecutionScope) -> datetime:
        return self._now(scope)

    def configure(
        self,
        binding: ErpInstallationBinding,
        *,
        active: bool,
        expected_revision: int,
        session_token: str,
        csrf_token: str,
        workload_id: str,
        caller_id: str,
        valid_from: datetime,
        expires_at: datetime,
        secret_revision: int,
        canonical_version: str,
        resource_id: str,
        issuer: str,
        audience: str,
        rename: tuple[str, str] | None = None,
        operation: str = OPERATION,
    ) -> ErpInstallationSelection:
        return self._change(
            binding,
            frozenset({operation}),
            active=active,
            expected_revision=expected_revision,
            session_token=session_token,
            csrf_token=csrf_token,
            metadata={
                "resource": identifier(resource_id),
                "issuer": issuer,
                "audience": audience,
                "rename": list(rename) if rename is not None else None,
                "workload_id": workload_id,
                "caller_id": caller_id,
                "valid_from": valid_from.isoformat(),
                "expires_at": expires_at.isoformat(),
                "secret_revision": secret_revision,
                "canonical_version": canonical_version,
            },
        )

    def _grant(
        self,
        row: Mapping[str, object],
        selection: ErpInstallationSelection,
        operation: str,
    ) -> ErpCredentialGrant:
        if operation not in ROUTES or operation not in selection.enabled_operations:
            raise ReviewRequired("Conta Azul installation operation unavailable")
        metadata = row.get("grant")
        if not isinstance(metadata, dict) or set(metadata) != {
            "workload_id",
            "caller_id",
            "valid_from",
            "expires_at",
            "secret_revision",
            "canonical_version",
            "resource",
            "issuer",
            "audience",
            "rename",
        }:
            raise ReviewRequired("Conta Azul installation grant missing")
        try:
            if (
                any(
                    not isinstance(metadata[key], str)
                    for key in (
                        "workload_id",
                        "caller_id",
                        "valid_from",
                        "expires_at",
                        "canonical_version",
                    )
                )
                or type(metadata["secret_revision"]) is not int
            ):
                raise ValueError
            rename = metadata["rename"]
            if rename is not None and (
                operation != OPERATION
                or not isinstance(rename, list)
                or len(rename) != 2
                or any(
                    not isinstance(x, str) or len(x) != 64 or bytes.fromhex(x).hex() != x
                    for x in rename
                )
            ):
                raise ValueError
            return ErpCredentialGrant(
                selection=selection,
                operation_id=operation,
                method=ErpCredentialMethod.OAUTH2,
                workload_id=metadata["workload_id"],
                caller_id=metadata["caller_id"],
                consent_reference=selection.configuration_reference,
                consent_revision=selection.configuration_revision,
                required_scopes=SCOPES,
                consented_scopes=SCOPES,
                consent_active=selection.active,
                valid_from=datetime.fromisoformat(metadata["valid_from"]),
                expires_at=datetime.fromisoformat(metadata["expires_at"]),
                secret_revision=metadata["secret_revision"],
                canonical_version=metadata["canonical_version"],
                destination_url=ROUTES[operation] + "/" + identifier(metadata["resource"]),
                issuer=metadata["issuer"],
                audience=metadata["audience"],
            )
        except Exception:
            raise ReviewRequired("Conta Azul installation grant invalid") from None

    def _validate_metadata(
        self,
        row: Mapping[str, object],
        selection: ErpInstallationSelection,
    ) -> None:
        reads = selection.enabled_operations
        if not reads:
            raise ReviewRequired("Conta Azul installation requires a declared read")
        for operation in reads:
            self._grant(row, selection, operation)

    def resolve_active_in_transaction(
        self,
        scope: ExecutionScope,
        uow: FiscalUnitOfWork,
    ) -> ErpInstallationSelection | None:
        selected = super().resolve_active_in_transaction(scope, uow)
        if selected is None:
            return None
        row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
        if row is None:
            return None
        for operation in selected.enabled_operations:
            self._grant(row, selected, operation).assert_consent(self._now(scope))
        return selected

    def current(
        self,
        selection: ErpInstallationSelection,
        operation_id: str,
    ) -> ErpCredentialGrant | None:
        if operation_id not in ROUTES or operation_id not in selection.enabled_operations:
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

    def consume_once(
        self,
        selection: ErpInstallationSelection,
        destination: str,
        snapshot_sha256: str,
        body_sha256: str,
    ) -> bool:
        scope = selection.binding.scope
        with self._factory() as uow:
            if self.resolve_active_in_transaction(scope, uow) != selection:
                return False
            row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
            if row is None or self._grant(row, selection, OPERATION).destination_url != destination:
                return False
            grant = row.get("grant")
            if not isinstance(grant, dict) or grant.get("rename") != [snapshot_sha256, body_sha256]:
                return False
            proof = {
                "installation": selection.configuration_reference,
                "revision": selection.configuration_revision,
                "snapshot": snapshot_sha256,
                "body": body_sha256,
            }
            digest = hashlib.sha256(canonical_erp_json(proof)).hexdigest()
            key = "ca-rename-" + digest
            if uow.commercial.reserve_configuration_command(scope, key, digest) is not None:
                return False
            uow.commercial.complete_configuration_command(scope, key, proof)
            uow.commit()
            return True


@dataclass(frozen=True, slots=True)
class Capture:
    selection: ErpInstallationSelection
    resource_id: str
    captured_at: datetime
    observed_at: datetime
    competence: str
    request_id: str

    proof: SourceProof | None = None

    @property
    def operation(self) -> str:
        return "read-" + self.proof.kind if self.proof else OPERATION

    def destination(self) -> str:
        binding = self.selection.binding
        if (
            binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or ErpConnectorKey.from_binding(binding) != KEY
            or self.selection.manifest_sha256 != MANIFEST
            or not self.selection.active
            or self.operation not in self.selection.enabled_operations
            or self.operation not in ROUTES
        ):
            raise ReviewRequired("Inactive or mismatched inventory installation")
        return ROUTES[self.operation] + "/" + identifier(self.resource_id)

    def validate(self, raw: bytes) -> None:
        self.destination()
        project(
            self.selection.binding,
            raw,
            resource_id=self.resource_id,
            captured_at=self.captured_at,
            observed_at=self.observed_at,
            competence=self.competence,
            request_id=self.request_id,
            proof=self.proof,
        )


class SandboxInventory(Protocol):
    """Injected internal simulator. It never receives a bearer token."""

    def account(self) -> tuple[str, str, str]: ...

    def get(self, destination: str) -> tuple[int, bytes]: ...

    def patch(self, destination: str, body: bytes) -> tuple[int, bytes]: ...


class RenameApproval(Protocol):
    """Server-side authority must atomically consume exact, unexpired approval once."""

    def consume_once(
        self,
        selection: ErpInstallationSelection,
        destination: str,
        snapshot_sha256: str,
        body_sha256: str,
    ) -> bool: ...


def _check(
    capture: Capture,
    credential: ErpPreparedCredential,
    provider: SandboxInventory,
) -> str:
    destination = capture.destination()
    binding = capture.selection.binding
    if provider.account() != (
        binding.external_account_id,
        binding.external_company_id,
        binding.external_branch_id,
    ):
        raise ReviewRequired("Inventory account mismatch")
    credential.assert_oauth_operation(capture.selection, capture.operation, destination, SCOPES)
    return destination


def read(
    capture: Capture,
    credential: ErpPreparedCredential,
    provider: SandboxInventory,
) -> bytes:
    destination = _check(capture, credential, provider)
    try:
        status, raw = provider.get(destination)
    except (TimeoutError, OSError):
        raise ReviewRequired("Read unavailable, retry under scheduler policy") from None
    if status != 200:
        raise ReviewRequired("Provider refused read, cursor unchanged")
    capture.validate(raw)
    _check(capture, credential, provider)
    return raw


def collect(
    capture: Capture,
    credential: ErpPreparedCredential,
    provider: SandboxInventory,
    ingress: SandboxIngress,
) -> ErpIngressReceipt:
    raw = read(capture, credential, provider)
    binding = capture.selection.binding
    return ingress.receive(
        binding.scope,
        binding.installation_id,
        raw,
        resource_id=capture.resource_id,
        captured_at=capture.captured_at,
        observed_at=capture.observed_at,
        competence=capture.competence,
        request_id=capture.request_id,
        expected=capture.selection,
        proof=capture.proof,
    )


def rename_in_sandbox(
    capture: Capture,
    credential: ErpPreparedCredential,
    provider: SandboxInventory,
    approval: RenameApproval,
    *,
    before_sha256: str,
    name: str,
) -> bytes:
    """A GET grant is never dispatched as a PATCH. Only the simulator sees the body."""
    if (
        capture.operation != OPERATION
        or not isinstance(name, str)
        or not name.isprintable()
        or name.strip() != name
        or not 1 <= len(name) <= 100
    ):
        raise ReviewRequired("Invalid product name")
    body = canonical_erp_json({"nome": name})
    previous = read(capture, credential, provider)
    if decode(previous)["nome"] == name:
        return previous
    if hashlib.sha256(previous).hexdigest() != before_sha256:
        raise ReviewRequired("Source changed, obtain a new approval")
    destination = _check(capture, credential, provider)
    if (
        approval.consume_once(
            capture.selection,
            destination,
            before_sha256,
            hashlib.sha256(body).hexdigest(),
        )
        is not True
    ):
        raise ReviewRequired("Missing or spent rename approval")
    _check(capture, credential, provider)
    try:
        status, response = provider.patch(destination, body)
    except OSError:
        status, response = 0, b""
    if status not in {0, 204} or response != b"":
        raise ReviewRequired("Uncertain update, reconcile by GET only")
    after = read(capture, credential, provider)
    if decode(after)["nome"] != name:
        raise ReviewRequired("Unconfirmed update, do not repeat PATCH")
    return after
