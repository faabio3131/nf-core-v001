"""Self-service fiscal settings per unit and environment (Onda 2 do portal).

NFS-e defaults (ISS rate, national taxation code, municipal service code and
withholding) and the NFC-e CSC with its identifier. The defaults only pre-fill
the reviewed NFS-e preparation form: every document still carries its own
reviewed values and the human tax-review attestation, and no tax is decided
here. The CSC is sealed in the existing encrypted Vault, is returned to the
browser only masked, and never reaches logs, audit or command receipts.

Versioning (compare-and-set), idempotent replay and audit reuse the canonical
customer configuration tables; no new schema is introduced. Each committed
version has its own immutable sealed document in the Vault and every read
selects the version committed in the database, so a save whose transaction
fails (audit, receipt or commit) never changes the effective settings: the
uncommitted Vault version is discarded and the previous one stays in force.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from kordena_fiscal.control_plane import SecretReference, SecretReferenceKind
from kordena_fiscal.control_plane.models import ControlPlaneAuditAction, ControlPlaneAuditEvent
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWorkFactory,
    PersistenceConflictError,
    PersistenceStateError,
)
from kordena_fiscal.security.human_identity import (
    AuthenticatedHuman,
    HumanAuthorizationError,
    PortalPermission,
)
from kordena_fiscal.vault.fiscal_settings import (
    EncryptedFiscalSettingsVault,
    FiscalSettingsVaultUnavailable,
)

TARGET_TYPE = "fiscal_settings"
OPERATIONS = {"configureNfseDefaults": "nfse", "configureNfceCsc": "nfce"}
_NFSE_VALUES = frozenset({
    "iss_rate", "national_taxation_code", "municipal_service_code", "iss_withheld",
})
_NFCE_VALUES = frozenset({"csc_id", "csc"})
_RATE = re.compile(r"(?:[0-9])(?:\.[0-9]{1,2})?\Z")
_DIGITS_6 = re.compile(r"[0-9]{6}\Z")
_CSC_ID = re.compile(r"[0-9]{1,6}\Z")
_CSC = re.compile(r"[A-Za-z0-9]{16,36}\Z")
_MUNICIPAL_CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9./ -]{0,63}\Z")


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code, detail={"code": code, "message": message})


def mask_csc(csc: str) -> str:
    """Only the last four characters ever leave the Vault after saving."""
    return "••••••••" + csc[-4:]


def csc_reference_id(suffix: str, provider_id: str) -> str:
    """Opaque CSC reference, unique per NFC-e provider of the unit and environment.

    ``reference_id`` is the table's primary key, so two providers bound to the same
    unit and environment (for example authorization and query) need distinct ids;
    they still point at the same sealed CSC document.
    """
    provider = hashlib.sha256(provider_id.strip().lower().encode("utf-8")).hexdigest()
    return f"ref:nfcore-csc-{suffix}-{provider[:16]}"


def _scope(
    factory: FiscalUnitOfWorkFactory, authority: AuthenticatedHuman,
    unit_id: object, environment: object, permission: PortalPermission,
) -> ExecutionScope:
    if not isinstance(unit_id, str) or not unit_id.strip() or len(unit_id) > 128:
        raise _error(400, "FISCAL_SETTINGS_INVALID", "Unidade inválida")
    if not isinstance(environment, str):
        raise _error(400, "FISCAL_SETTINGS_INVALID", "Ambiente inválido")
    try:
        selected = FiscalEnvironment(environment)
    except ValueError:
        raise _error(400, "FISCAL_SETTINGS_INVALID", "Ambiente inválido") from None
    unit = unit_id.strip()
    try:
        authority.assert_permission(permission, unit_id=unit)
    except HumanAuthorizationError:
        raise _error(403, "FISCAL_SETTINGS_FORBIDDEN", "Sem permissão nesta unidade") from None
    with factory() as uow:
        configured = uow.control_plane.get_unit(authority.tenant_id, unit)
    if configured is None:
        raise _error(409, "UNIT_NOT_CONFIGURED", "Unidade não configurada")
    if selected not in configured.enabled_environments:
        raise _error(409, "ENVIRONMENT_NOT_ENABLED", "Ambiente não habilitado na unidade")
    return ExecutionScope(
        host_namespace="fm-nfcore", tenant_id=authority.tenant_id, unit_id=unit,
        environment=selected, correlation_id="fiscal-settings-" + uuid4().hex[:16],
    )


def _nfse_values(values: Mapping[str, Any]) -> dict[str, Any]:
    if set(values) != _NFSE_VALUES:
        raise ValueError("NFS-e defaults fields")
    rate, code, municipal, withheld = (
        values["iss_rate"], values["national_taxation_code"],
        values["municipal_service_code"], values["iss_withheld"],
    )
    if not isinstance(rate, str) or not _RATE.fullmatch(rate.strip()):
        raise ValueError("ISS rate")
    try:
        parsed = Decimal(rate.strip())
    except InvalidOperation:
        raise ValueError("ISS rate") from None
    # LC 116/2003 art. 8-A and 8 II: ISS between 2% and 5% (inclusive).
    if not Decimal("2") <= parsed <= Decimal("5"):
        raise ValueError("ISS rate bounds")
    if not isinstance(code, str) or not _DIGITS_6.fullmatch(code):
        raise ValueError("national taxation code")
    if not isinstance(municipal, str) or (
        municipal.strip() and not _MUNICIPAL_CODE.fullmatch(municipal.strip())
    ):
        raise ValueError("municipal service code")
    if type(withheld) is not bool:
        raise ValueError("withholding")
    return {
        "iss_rate": f"{parsed.quantize(Decimal('0.01'))}",
        "national_taxation_code": code,
        "municipal_service_code": municipal.strip(),
        "iss_withheld": withheld,
    }


def _nfce_values(values: Mapping[str, Any]) -> dict[str, str]:
    if set(values) != _NFCE_VALUES:
        raise ValueError("NFC-e CSC fields")
    csc_id, csc = values["csc_id"], values["csc"]
    if not isinstance(csc_id, str) or not _CSC_ID.fullmatch(csc_id):
        raise ValueError("CSC identifier")
    if not isinstance(csc, str) or not _CSC.fullmatch(csc):
        raise ValueError("CSC")
    return {"csc_id": csc_id.zfill(6), "csc": csc}


def read_fiscal_settings(
    *, factory: FiscalUnitOfWorkFactory, vault: EncryptedFiscalSettingsVault | None,
    authority: AuthenticatedHuman, unit_id: object, environment: object,
) -> Mapping[str, Any]:
    scope = _scope(
        factory, authority, unit_id, environment, PortalPermission.CONFIGURATION_WRITE,
    )
    with factory() as uow:
        versions = {
            kind: uow.commercial.configuration_version(scope, TARGET_TYPE, kind)
            for kind in ("nfse", "nfce")
        }
    try:
        nfse = (
            vault.read(scope=scope, kind="nfse", version=versions["nfse"])
            if vault is not None else None
        )
        nfce = (
            vault.read(scope=scope, kind="nfce", version=versions["nfce"])
            if vault is not None else None
        )
    except FiscalSettingsVaultUnavailable:
        raise _error(
            503, "FISCAL_SETTINGS_UNREADABLE", "Configuração fiscal indisponível no cofre",
        ) from None
    nfse_block: dict[str, Any] = {"configured": nfse is not None, "version": versions["nfse"]}
    if nfse is not None:
        nfse_block.update({
            key: nfse.get(key) for key in (
                "iss_rate", "national_taxation_code", "municipal_service_code",
                "iss_withheld", "updated_at",
            )
        })
    nfce_block: dict[str, Any] = {
        "configured": nfce is not None, "version": versions["nfce"],
        "csc_configured": bool(nfce and isinstance(nfce.get("csc"), str)),
    }
    if nfce is not None:
        csc = nfce.get("csc")
        nfce_block.update({
            "csc_id": nfce.get("csc_id"),
            "csc_masked": mask_csc(csc) if isinstance(csc, str) else None,
            "updated_at": nfce.get("updated_at"),
        })
    return {
        "unit_id": scope.unit_id, "environment": scope.environment.value,
        "vault_available": vault is not None, "nfse": nfse_block, "nfce": nfce_block,
        "usage": "prefill_only_reviewed_per_document",
    }


def configure_fiscal_settings(
    *, factory: FiscalUnitOfWorkFactory, vault: EncryptedFiscalSettingsVault | None,
    authority: AuthenticatedHuman, operation_id: str, payload: Mapping[str, Any],
    idempotency_key: str | None,
) -> Mapping[str, Any]:
    kind = OPERATIONS[operation_id]
    permission = (
        PortalPermission.CERTIFICATE_MANAGE if kind == "nfce"
        else PortalPermission.CONFIGURATION_WRITE
    )
    if not isinstance(payload, Mapping) or set(payload) != {
        "unit_id", "environment", "expected_version", "values",
    }:
        raise _error(400, "FISCAL_SETTINGS_INVALID", "Campos da configuração inválidos")
    expected = payload["expected_version"]
    values = payload["values"]
    if type(expected) is not int or expected < 0 or not isinstance(values, Mapping):
        raise _error(400, "FISCAL_SETTINGS_INVALID", "Versão ou valores inválidos")
    key = (idempotency_key or "").strip()
    if not key or len(key) > 256:
        raise _error(400, "MISSING_IDEMPOTENCY_KEY", "Idempotency-Key is required")
    scope = _scope(factory, authority, payload["unit_id"], payload["environment"], permission)
    try:
        document: dict[str, Any] = (
            _nfse_values(values) if kind == "nfse" else dict(_nfce_values(values))
        )
    except ValueError:
        code = "NFSE_DEFAULTS_INVALID" if kind == "nfse" else "NFCE_CSC_INVALID"
        raise _error(400, code, "Valores da configuração fiscal inválidos") from None
    if vault is None:
        raise _error(
            503, "FISCAL_SETTINGS_VAULT_UNAVAILABLE",
            "O cofre do servidor não está configurado para guardar a configuração fiscal",
        )
    actor = hashlib.sha256(authority.account.account_id.encode("utf-8")).hexdigest()
    canonical = json.dumps(
        {"kind": kind, "values": document, "expected": expected, "actor": actor},
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    # A command carrying the CSC is fingerprinted with the Vault's keyed MAC.
    fingerprint = vault.fingerprint(canonical) if kind == "nfce" else (
        hashlib.sha256(canonical).hexdigest()
    )
    command_key = hashlib.sha256((TARGET_TYPE + ":" + key).encode("utf-8")).hexdigest()
    now = datetime.now(UTC)
    # The Vault version written inside the transaction; discarded if the
    # transaction fails before its commit is attempted.
    pending: int | None = None
    try:
        with factory() as uow:
            try:
                replay = uow.commercial.reserve_configuration_command(
                    scope, command_key, fingerprint,
                )
                if replay is not None:
                    return {**replay, "replay": True}
                version = uow.commercial.advance_configuration_version(
                    scope, TARGET_TYPE, kind, expected,
                )
                stored = {**document, "updated_at": now.isoformat(), "updated_by": actor[:24]}
                # Immutable per-version document; the row lock taken by the advance
                # above keeps any other save away from this version until we finish.
                pending = version
                vault.write(scope=scope, kind=kind, document=stored, version=version)
                result: dict[str, Any] = {
                    "status": "configuration_recorded", "kind": kind, "version": version,
                    "unit_id": scope.unit_id, "environment": scope.environment.value,
                }
                if kind == "nfse":
                    result.update(document)
                else:
                    # Readiness sees the CSC through an opaque reference per NFC-e provider
                    # already bound to this unit and environment (no material in it).
                    providers = sorted({
                        str(row["provider_id"])
                        for row in uow.commercial.list_portal_configuration(
                            "providers", scope, limit=100, offset=0,
                        )
                        if row.get("document_kind") == "nfce" and row.get("provider_id")
                    })
                    suffix = vault.reference_suffix(scope, "nfce")
                    for provider_id in providers:
                        uow.control_plane.put_secret_reference(SecretReference(
                            reference_id=csc_reference_id(suffix, provider_id),
                            kind=SecretReferenceKind.CSC, tenant_id=scope.tenant_id,
                            unit_id=scope.unit_id, environment=scope.environment,
                            provider_id=provider_id,
                        ))
                    result.update({
                        "csc_id": document["csc_id"], "csc_masked": mask_csc(document["csc"]),
                        "readiness_references": len(providers),
                    })
                uow.control_plane.append_audit(ControlPlaneAuditEvent(
                    event_id=uuid4().hex, occurred_at=now, actor_id="human-" + actor[:24],
                    action=ControlPlaneAuditAction.CUSTOMER_CONFIGURATION_CHANGED,
                    target_type="fiscal-settings", target_id=f"{kind}:v{version}",
                    correlation_id=scope.correlation_id, tenant_id=scope.tenant_id,
                    unit_id=scope.unit_id,
                ))
                uow.commercial.complete_configuration_command(scope, command_key, result)
                # From here on the outcome of the commit may be unknown: never discard.
                pending = None
                uow.commit()
            except BaseException:
                # Discard while this transaction still holds the version's row lock:
                # after the unit of work exits (rollback), a concurrent save may reuse
                # the version and commit its own file, which a late discard would erase.
                if pending is not None:
                    vault.discard(scope=scope, kind=kind, version=pending)
                raise
    except PersistenceConflictError:
        raise _error(
            409, "FISCAL_SETTINGS_CONFLICT",
            "A configuração mudou desde a leitura ou a tentativa já foi usada com outros dados",
        ) from None
    except (FiscalSettingsVaultUnavailable, PersistenceStateError):
        raise _error(
            503, "FISCAL_SETTINGS_VAULT_UNAVAILABLE", "A configuração fiscal não foi guardada",
        ) from None
    except FiscalValidationError:
        raise _error(400, "FISCAL_SETTINGS_INVALID", "Configuração fiscal inválida") from None
    return {**result, "replay": False}
