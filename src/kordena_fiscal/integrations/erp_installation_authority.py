"""Common sandbox installation CAS; Olist durable keys and schema preserved."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from uuid import uuid4

from kordena_fiscal.control_plane import ControlPlaneAuditAction, ControlPlaneAuditEvent
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, HostScope
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpInstallationSelection,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork, FiscalUnitOfWorkFactory
from kordena_fiscal.security.human_identity import (
    AuthenticatedHuman,
    HumanIdentityService,
    PortalPermission,
)
from kordena_fiscal.security.human_mfa import HumanMfaService

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
_MAX_REVISION = 2_147_483_647


def _digest(value: object) -> str:
    return hashlib.sha256(canonical_erp_json(value)).hexdigest()


def _aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


class ErpSandboxInstallationAuthority:
    """Read/write the same canonical metadata; one selection per exact scope."""

    _provider_key: ErpConnectorKey
    _registry: Callable[[], ErpConnectorRegistry]
    _error: type[ErpContractError]
    _schema: str
    _namespace: str

    def _receipt_key(self, scope: ExecutionScope) -> str:
        return f"erp-{self._namespace}-installation-" + _digest(list(scope.identity_material))

    def _text(self, data: Mapping[str, object], key: str) -> str:
        value = data.get(key)
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise self._error("ERP configuration identity invalid")
        return value

    def _validate_metadata(
        self, row: Mapping[str, object], selection: ErpInstallationSelection,
    ) -> None:
        if "grant" in row:
            raise self._error("ERP unexpected installation grant metadata")

    def __init__(
        self,
        uow_factory: FiscalUnitOfWorkFactory,
        host: HostScope,
        identity: HumanIdentityService,
        mfa: HumanMfaService,
        *,
        runtime_environment: str,
        enabled: bool = False,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._factory = uow_factory
        self._host = host
        self._identity = identity
        self._mfa = mfa
        self._environment = runtime_environment
        self._enabled = enabled is True
        self._clock = clock or (lambda: datetime.now(UTC))

    def _now(self, scope: ExecutionScope) -> datetime:
        now = self._clock()
        if (
            not self._enabled or self._environment not in {"test", "development"}
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
            or scope.host_namespace != self._host.namespace.value or not _aware(now)
        ):
            raise self._error("ERP internal installation authority unavailable")
        return now

    def _canonical(self, uow: FiscalUnitOfWork, scope: ExecutionScope) -> str:
        account = uow.bindings.resolve(self._host)
        unit = uow.control_plane.get_unit(scope.tenant_id, scope.unit_id)
        if (
            account.to_execution_scope(
                environment=scope.environment, correlation_id=scope.correlation_id,
            ) != scope
            or unit is None or scope.environment not in unit.enabled_environments
        ):
            raise self._error("ERP canonical host or unit binding differs")
        return account.binding_id

    def _actor(
        self, scope: ExecutionScope, session_token: str, csrf_token: str, now: datetime,
    ) -> AuthenticatedHuman:
        try:
            human = self._identity.authenticate_session(session_token=session_token, now=now)
            self._identity.assert_csrf(human, csrf_token)
            human.assert_permission(PortalPermission.INTEGRATION_MANAGE, unit_id=scope.unit_id)
            if (
                human.tenant_id != scope.tenant_id or not human.account.is_platform_admin
                or not self._mfa.has_recent_step_up(human.session_id, now)
            ):
                raise self._error("ERP scoped step-up required")
            return human
        except ErpContractError:
            raise
        except Exception:
            raise self._error("ERP administration denied") from None

    def _selection(
        self, scope: ExecutionScope, row: Mapping[str, object], host_id: str,
    ) -> ErpInstallationSelection:
        if (
            row.get("schema") != self._schema
            or row.get("scope") != list(scope.identity_material)
            or row.get("host_binding_id") != host_id
            or row.get("host_key") != list(self._host.canonical_key)
        ):
            raise self._error("ERP stored canonical binding differs")
        revision, active, operations = row.get("revision"), row.get("active"), row.get("operations")
        if (
            type(revision) is not int or not 1 <= revision <= _MAX_REVISION
            or type(active) is not bool or not isinstance(operations, list)
            or not operations or not all(isinstance(item, str) for item in operations)
        ):
            raise self._error("ERP stored consent metadata invalid")
        descriptor = self._registry().require(self._provider_key)
        if (
            row.get("manifest_sha256") != descriptor.manifest_sha256
            or row.get("profile") != descriptor.configuration_profile
        ):
            raise self._error("ERP stored contract pin differs")
        allowed = frozenset(op.operation_id for op in descriptor.operations)
        requested = frozenset(operations)
        if len(requested) != len(operations) or not requested.issubset(allowed):
            raise self._error("ERP stored operations invalid")
        company = self._text(row, "company")
        Cnpj(company)
        if not re.fullmatch(r"[0-9]{14}", company):
            raise self._error("ERP company requires canonical CNPJ")
        binding = ErpInstallationBinding(
            scope, self._provider_key.provider, self._provider_key.product,
            self._provider_key.product_version,
            self._text(row, "installation"), self._text(row, "account"),
            company, self._text(row, "branch"),
        )
        selection = ErpInstallationSelection(
            binding, descriptor.manifest_sha256, descriptor.configuration_profile,
            self._receipt_key(scope), revision, requested, active,
        )
        self._validate_metadata(row, selection)
        return selection

    def _read(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope, host_id: str,
    ) -> ErpInstallationSelection | None:
        row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
        return None if row is None else self._selection(scope, row, host_id)

    def resolve_active_in_transaction(
        self, scope: ExecutionScope, uow: FiscalUnitOfWork,
    ) -> ErpInstallationSelection | None:
        self._now(scope)
        host_id = self._canonical(uow, scope)
        if uow.commercial.configuration_receipt(scope, self._receipt_key(scope)) is None:
            return None
        # Serialize revision/consent changes with the same local fiscal transaction.
        uow.lock_configuration_command(scope, self._receipt_key(scope))
        selected = self._read(uow, scope, host_id)
        return selected if selected is not None and selected.active else None

    def resolve_active(self, scope: ExecutionScope) -> ErpInstallationSelection | None:
        try:
            with self._factory() as uow:
                return self.resolve_active_in_transaction(scope, uow)
        except Exception:
            # A corrupt/missing/revoked binding is never a positive grant.
            return None

    def _audit(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope, human: AuthenticatedHuman,
        now: datetime, target: str, target_type: str,
    ) -> None:
        uow.control_plane.append_audit(ControlPlaneAuditEvent(
            event_id=uuid4().hex, occurred_at=now, actor_id=human.account.account_id,
            action=ControlPlaneAuditAction.CUSTOMER_CONFIGURATION_CHANGED,
            target_type=target_type, target_id=target, correlation_id=scope.correlation_id,
            tenant_id=scope.tenant_id, unit_id=scope.unit_id,
        ))

    def change(
        self, binding: ErpInstallationBinding, operations: frozenset[str], *,
        active: bool, expected_revision: int, session_token: str, csrf_token: str,
    ) -> ErpInstallationSelection:
        return self._change(
            binding, operations, active=active, expected_revision=expected_revision,
            session_token=session_token, csrf_token=csrf_token, metadata=None,
        )

    def _change(
        self, binding: ErpInstallationBinding, operations: frozenset[str], *,
        active: bool, expected_revision: int, session_token: str, csrf_token: str,
        metadata: Mapping[str, object] | None,
    ) -> ErpInstallationSelection:
        """CAS internal consent only. External account/branch are declared, not verified."""
        scope = binding.scope
        now = self._now(scope)
        human = self._actor(scope, session_token, csrf_token, now)
        if (
            ErpConnectorKey.from_binding(binding) != self._provider_key
            or type(expected_revision) is not int or not 0 <= expected_revision < _MAX_REVISION
            or type(active) is not bool or not isinstance(operations, frozenset)
            or not all(isinstance(item, str) for item in operations)
        ):
            raise self._error("ERP installation change invalid")
        key = self._receipt_key(scope)
        with self._factory() as uow:
            host_id = self._canonical(uow, scope)
            previous = uow.commercial.configuration_receipt(scope, key)
            if previous is not None:
                uow.lock_configuration_command(scope, key)
                previous = uow.commercial.configuration_receipt(scope, key)
            # Initial creation reserves the unique command before completing it.
            # Never lock a historical row before it exists.
            current = None if previous is None else self._selection(scope, previous, host_id)
            if (0 if current is None else current.configuration_revision) != expected_revision:
                raise self._error("ERP configuration revision changed")
            if current is not None and current.binding != binding:
                raise self._error("ERP installation identity cannot change")
            descriptor = self._registry().require(self._provider_key)
            row: dict[str, object] = {
                "schema": self._schema,
                "manifest_sha256": descriptor.manifest_sha256,
                "profile": descriptor.configuration_profile,
                "scope": list(scope.identity_material),
                "host_binding_id": host_id, "host_key": list(self._host.canonical_key),
                "installation": binding.installation_id,
                "account": binding.external_account_id,
                "company": binding.external_company_id,
                "branch": binding.external_branch_id,
                "revision": expected_revision + 1,
                "operations": sorted(operations), "active": active,
            }
            if metadata is not None:
                row["grant"] = dict(metadata)
            selected = self._selection(scope, row, host_id)
            if previous is None:
                if uow.commercial.reserve_configuration_command(
                    scope, key, _digest(row),
                ) is not None:
                    raise self._error("ERP configuration already exists")
                uow.commercial.complete_configuration_command(scope, key, row)
            elif not uow.commercial.replace_configuration_receipt(scope, key, previous, row):
                raise self._error("ERP configuration revision changed")
            if self._actor(scope, session_token, csrf_token, self._now(scope)) != human:
                raise self._error("ERP session changed during authorization")
            self._audit(uow, scope, human, now, key, "erp_installation")
            uow.commit()
            return selected

