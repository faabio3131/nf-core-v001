"""Scoped, versioned fiscal registry for the governed sales integration.

Uses the existing transactional commercial configuration store. No issuance,
payment mutation, tax authority or independent source of product tax codes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import stat
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalValidationError,
    HostNamespace,
    HostScope,
    Money,
)
from kordena_fiscal.issuance import NfseServiceLine
from kordena_fiscal.persistence.ports import (
    FiscalUnitOfWork,
    PersistenceConflictError,
    PersistenceStateError,
)

from .sale_facts import recipient_from_review

CONTRACT = "nfcore.sales-governance/v1"
NATIVE_HOST = "fm-nfcore"
MODULE_ID = "fiscal-governance"
KINDS = frozenset({"recipient", "product", "service", "review"})
MAX_CONTENT = 1_048_576


def canonical(value: Any) -> bytes:
    result = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode()
    if len(result) > MAX_CONTENT:
        raise FiscalValidationError("governed record exceeds limit")
    return result


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise FiscalValidationError("invalid governed record identity")
    return value


def version(value: Any) -> int:
    if type(value) is not int or not 0 <= value < 2_147_483_647:
        raise FiscalValidationError("invalid governed record version")
    return value


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def load_registry_key(environ: Mapping[str, str]) -> bytes:
    path = Path(environ.get("NFCORE_SALES_GOVERNANCE_KEY_FILE", ""))
    if os.name != "posix" or not path.is_absolute() or path.is_symlink():
        raise FiscalValidationError("governance key unavailable on this runtime")
    try:
        # Production-like runtime requires POSIX no-follow and owner checks.
        nofollow = getattr(os, "O_NOFOLLOW", 0)
        cloexec = getattr(os, "O_CLOEXEC", 0)
        nonblock = getattr(os, "O_NONBLOCK", 0)
        effective_uid = getattr(os, "geteuid", None)
        if not (nofollow and cloexec and nonblock and callable(effective_uid)):
            raise FiscalValidationError("governance key protections unavailable")
        fd = os.open(path, os.O_RDONLY | nofollow | cloexec | nonblock)
        with os.fdopen(fd, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077
                or metadata.st_nlink != 1 or metadata.st_uid != effective_uid()
            ):
                raise FiscalValidationError("governance key unavailable")
            raw = stream.read(33)
    except (OSError, AttributeError) as exc:
        raise FiscalValidationError("governance key unavailable") from exc
    if len(raw) != 32:
        raise FiscalValidationError("governance key unavailable")
    return raw


def exact_binding(
    uow: FiscalUnitOfWork, scope: ExecutionScope, tenant: str, unit: str,
) -> str:
    if scope.host_namespace is None:
        raise FiscalValidationError("bound fiscal scope required")
    host = HostScope(HostNamespace(scope.host_namespace), identifier(tenant), identifier(unit))
    binding = uow.bindings.resolve(host)
    mapped = binding.to_execution_scope(
        environment=scope.environment, correlation_id=scope.correlation_id,
    )
    registration = uow.control_plane.get_unit(scope.tenant_id, scope.unit_id)
    if (
        mapped.identity_partition_key != scope.identity_partition_key
        or registration is None
        or scope.environment not in registration.enabled_environments
    ):
        raise FiscalValidationError("governed sales binding denied")
    return binding.binding_id


class GovernanceModuleDenied(FiscalValidationError):
    """The explicit fiscal module is not enabled for the unit."""


def require_registry_module(uow: FiscalUnitOfWork, scope: ExecutionScope) -> None:
    """Explicit per-unit fiscal module entitlement; no consumer plan inference."""
    bindings = uow.commercial.list_module_bindings(
        tenant_id=scope.tenant_id, unit_id=scope.unit_id, environment=scope.environment,
    )
    if not any(binding.module_id == MODULE_ID and binding.enabled for binding in bindings):
        raise GovernanceModuleDenied("fiscal governance module unavailable")


def _bounded_text(value: Any, limit: int) -> str:
    if (
        not isinstance(value, str) or value != value.strip() or not 1 <= len(value) <= limit
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise FiscalValidationError("invalid governed fiscal text")
    return value


_UF_IBGE = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16",
    "TO": "17", "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25",
    "PE": "26", "AL": "27", "SE": "28", "BA": "29", "MG": "31", "ES": "32",
    "RJ": "33", "SP": "35", "PR": "41", "SC": "42", "RS": "43", "MS": "50",
    "MT": "51", "GO": "52", "DF": "53",
}


def _validate_jurisdiction(state: Any, municipality: Any) -> BrazilianJurisdiction:
    if (
        not isinstance(state, str) or state not in _UF_IBGE
        or not isinstance(municipality, str) or not re.fullmatch(r"[0-9]{7}", municipality)
        or municipality[:2] != _UF_IBGE[state]
    ):
        raise FiscalValidationError("inconsistent state and municipality")
    return BrazilianJurisdiction(state, municipality)


def validate_catalog(
    uow: FiscalUnitOfWork, scope: ExecutionScope, kind: str, data: dict[str, Any],
    *, instant: datetime,
) -> None:
    """Validate facts against existing domain primitives and product authority."""
    if kind == "recipient":
        required = {
            "document", "name", "street", "number", "district", "municipality_name",
            "municipality_ibge_code", "state", "postal_code", "ie_indicator", "final_consumer",
        }
        optional = {"complement", "state_registration"}
        if not required <= set(data) or set(data) - required - optional:
            raise FiscalValidationError("invalid recipient fields")
        for field in required - {"ie_indicator", "final_consumer"}:
            _bounded_text(data[field], 120)
        for field in optional:
            if data.get(field) is not None:
                _bounded_text(data[field], 120)
        recipient_from_review(data)
        _validate_jurisdiction(data["state"], data["municipality_ibge_code"])
        if not re.fullmatch(r"[0-9]{8}", data["postal_code"]):
            raise FiscalValidationError("invalid recipient postal code")
        return
    if kind == "product":
        if set(data) != {"product_id", "profile_version"}:
            raise FiscalValidationError("invalid product binding fields")
        product_id = identifier(data["product_id"])
        expected = version(data["profile_version"])
        product = uow.commercial.resolve_product_profile(
            tenant_id=scope.tenant_id, unit_id=scope.unit_id,
            environment=scope.environment, product_id=product_id, instant=instant,
        )
        if (
            product is None or expected == 0 or product.version != expected
            or product.scope.identity_partition_key != scope.identity_partition_key
        ):
            raise FiscalValidationError("canonical product binding is unavailable")
        return
    if kind == "service":
        required = {
            "state_code", "municipality_ibge_code", "municipal_service_code",
            "description", "source_normative", "rule_version", "iss_withheld",
        }
        optional = {"national_taxation_code", "nbs_code", "municipal_taxation_detail"}
        if not required <= set(data) or set(data) - required - optional:
            raise FiscalValidationError("invalid service profile fields")
        _validate_jurisdiction(data["state_code"], data["municipality_ibge_code"])
        # Validate profile attributes without storing fictitious tax amounts.
        # NFS-e document totals and actual tax treatment remain operation-specific.
        NfseServiceLine(
            line_number=1, municipal_service_code=data["municipal_service_code"],
            description=data["description"], gross_amount=Money(Decimal("1.00")),
            iss_withheld=data["iss_withheld"], source_normative=data["source_normative"],
            rule_version=data["rule_version"],
            national_taxation_code=data.get("national_taxation_code"),
            nbs_code=data.get("nbs_code"),
            municipal_taxation_detail=data.get("municipal_taxation_detail"),
        )
        return
    raise FiscalValidationError("unsupported catalog kind")


class GovernedRegistry:
    """Append-only revisions plus CAS head; sensitive content is AEAD encrypted.

    Keys include exact external host scope and binding identity even though the
    commercial configuration store is partitioned by internal unit/environment.
    An operation must re-resolve the binding, never accept a client fiscal scope.
    """

    def __init__(
        self, uow: FiscalUnitOfWork, scope: ExecutionScope, tenant: str, unit: str, key: bytes,
        *, native: bool = False,
    ) -> None:
        if len(key) != 32:
            raise FiscalValidationError("invalid governance key")
        self.uow = uow
        self.scope = scope
        self.key = key
        if native:
            registration = uow.control_plane.get_unit(scope.tenant_id, scope.unit_id)
            if (
                scope.host_namespace != NATIVE_HOST
                or (tenant, unit) != (scope.tenant_id, scope.unit_id)
                or registration is None
                or scope.environment not in registration.enabled_environments
            ):
                raise FiscalValidationError("native fiscal scope denied")
            self.binding = "native-account"
        else:
            self.binding = exact_binding(uow, scope, tenant, unit)
        # Preserve the hash for previously staged external registry records.
        self.namespace = digest([
            scope.host_namespace, tenant, unit, self.binding, *scope.identity_material,
        ])
        self.tenant = tenant
        self.unit = unit
        self.store = uow.commercial

    def _head_key(self, kind: str, external_id: str) -> str:
        if kind not in KINDS:
            raise FiscalValidationError("unsupported governed record kind")
        return "sales-governance-head:" + digest([self.namespace, kind, identifier(external_id)])

    def _pin(self, value: Any) -> str:
        return hmac.new(self.key, canonical(value), hashlib.sha256).hexdigest()

    def _seal(self, data: dict[str, Any], aad: bytes) -> str:
        nonce = os.urandom(12)
        encrypted = AESGCM(self.key).encrypt(nonce, canonical(data), aad)
        return base64.b64encode(nonce + encrypted).decode("ascii")

    def _open(self, payload: str, aad: bytes) -> dict[str, Any]:
        try:
            from cryptography.exceptions import InvalidTag

            raw = base64.b64decode(payload, validate=True)
            result = json.loads(AESGCM(self.key).decrypt(raw[:12], raw[12:], aad))
            if not isinstance(result, dict):
                raise ValueError("invalid stored object")
            return result
        except (ValueError, TypeError, InvalidTag) as exc:
            raise PersistenceStateError("governed record integrity failure") from exc

    def _record(
        self, head_key: str, head: Mapping[str, object],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        try:
            number = version(head["version"])
            saved = self.store.configuration_receipt(self.scope, head_key + ":" + str(number))
            if saved is None:
                raise PersistenceStateError("governed revision missing")
            record: dict[str, Any] = dict(saved)
            metadata = {k: v for k, v in record.items() if k not in {"ciphertext", "pin"}}
            data = self._open(record["ciphertext"], canonical([head_key, metadata]))
            if (
                record["pin"] != head["pin"] or record["version"] != number
                or record["pin"] != self._pin([head_key, metadata, data])
            ):
                raise PersistenceStateError("governed revision mismatch")
            return record, data
        except (KeyError, TypeError, ValueError) as exc:
            raise PersistenceStateError("invalid governed revision") from exc

    @staticmethod
    def public(record: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in record.items() if k != "ciphertext"}

    def current(
        self, kind: str, external_id: str, *, lock: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        head_key = self._head_key(kind, external_id)
        head = self.store.configuration_receipt(self.scope, head_key)
        if head is None:
            raise FiscalValidationError("governed record not found")
        if lock and not self.store.replace_configuration_receipt(
            self.scope, head_key, head, head,
        ):
            raise PersistenceConflictError("governed record changed")
        return self._record(head_key, head)

    def historical(
        self, kind: str, external_id: str, number: int,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        head_key = self._head_key(kind, external_id)
        current, _data = self.current(kind, external_id)
        number = version(number)
        if not 1 <= number <= current["version"]:
            raise FiscalValidationError("governed revision not found")
        saved = self.store.configuration_receipt(self.scope, head_key + ":" + str(number))
        if saved is None:
            raise PersistenceStateError("governed revision missing")
        return self._record(head_key, {"version": number, "pin": saved.get("pin")})

    def pinned_approved_revision(
        self, kind: str, external_id: str, expected: int, pin: str,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Read one authenticated historical approval without consulting its mutable head."""
        record, data = self._record(
            self._head_key(kind, external_id), {"version": version(expected), "pin": pin},
        )
        if record["state"] != "approved":
            raise PersistenceStateError("Historical governed approval unavailable")
        return record, data

    def approved(
        self, kind: str, external_id: str, expected: int, pin: str, *, now: datetime,
        lock: bool = False,
    ) -> dict[str, Any]:
        record, data = self.current(kind, external_id, lock=lock)
        if (
            record["version"] != version(expected) or record["pin"] != pin
            or record["state"] != "approved"
            or datetime.fromisoformat(record["expires_at"]) <= now
        ):
            raise PersistenceConflictError("governed approval unavailable")
        if kind != "review":
            validate_catalog(self.uow, self.scope, kind, data, instant=now)
        return data

    def change(
        self, *, kind: str, external_id: str, expected: int, action: str,
        data: dict[str, Any] | None, actor: str, evidence: str | None,
        expires_at: datetime, now: datetime, command: str, human: bool = False,
        review_validator: Callable[[dict[str, Any]], object] | None = None,
    ) -> dict[str, Any]:
        """Persist a draft or authorized decision; caller must authenticate actor."""
        head_key = self._head_key(kind, external_id)
        expected = version(expected)
        actor = _bounded_text(actor, 160)
        command = _bounded_text(command, 256)
        if action not in {"propose", "approve", "reject", "revoke"}:
            raise FiscalValidationError("invalid governed action")
        if action != "propose" and (not human or evidence is None):
            raise FiscalValidationError("human review required")
        if evidence is not None:
            identifier(evidence)
        if (
            expires_at.tzinfo is None or now.tzinfo is None
            or expires_at <= now or (expires_at - now).days > 366
        ):
            raise FiscalValidationError("invalid governed validity window")
        command_key = "sales-governance-command:" + digest([self.namespace, command])
        request_pin = self._pin([
            head_key, expected, action, data, actor, evidence, expires_at.isoformat(),
        ])
        replay = self.store.reserve_configuration_command(self.scope, command_key, request_pin)
        if replay is not None:
            return dict(replay)
        head = self.store.configuration_receipt(self.scope, head_key)
        previous: dict[str, Any] | None = None
        prior_data: dict[str, Any] | None = None
        if head is None:
            if expected != 0 or action != "propose":
                raise PersistenceConflictError("governed record version conflict")
            prior = self.store.reserve_configuration_command(
                self.scope, head_key, digest([head_key, "head"]),
            )
            if prior is not None:
                raise PersistenceConflictError("governed record already exists")
        else:
            previous, prior_data = self._record(head_key, head)
            if previous["version"] != expected:
                raise PersistenceConflictError("governed record version conflict")
        if action == "propose":
            if data is None:
                raise FiscalValidationError("governed draft requires explicit data")
            if kind == "review":
                if review_validator is None:
                    raise FiscalValidationError("operation review validator required")
                review_validator(data)
            else:
                validate_catalog(self.uow, self.scope, kind, data, instant=now)
            state = "draft"
        else:
            if data is not None or previous is None or prior_data is None:
                raise FiscalValidationError("decisions reference existing immutable facts")
            allowed = {"approve": "draft", "reject": "draft", "revoke": "approved"}
            if previous["state"] != allowed[action]:
                raise PersistenceConflictError("invalid governed state transition")
            if action == "approve":
                if datetime.fromisoformat(previous["expires_at"]) <= now:
                    raise PersistenceConflictError("governed proposal expired")
                if previous["actor"] == actor:
                    raise FiscalValidationError("proposal and approval must be segregated")
                if expires_at > datetime.fromisoformat(previous["expires_at"]):
                    raise FiscalValidationError("approval cannot extend draft validity")
                if kind == "review":
                    if review_validator is None:
                        raise FiscalValidationError("operation review validator required")
                    review_validator(prior_data)
                else:
                    validate_catalog(self.uow, self.scope, kind, prior_data, instant=now)
            data = prior_data
            state = {"approve": "approved", "reject": "rejected", "revoke": "revoked"}[action]
        metadata: dict[str, Any] = {
            "contract_version": CONTRACT, "kind": kind, "external_id": external_id,
            "version": expected + 1, "state": state, "actor": actor, "evidence": evidence,
            "recorded_at": now.astimezone(UTC).isoformat(),
            "expires_at": expires_at.astimezone(UTC).isoformat(),
            "binding_id": self.binding, "previous_pin": previous["pin"] if previous else None,
        }
        pin = self._pin([head_key, metadata, data])
        record = metadata | {
            "pin": pin, "ciphertext": self._seal(data, canonical([head_key, metadata])),
        }
        revision_key = head_key + ":" + str(expected + 1)
        if self.store.reserve_configuration_command(self.scope, revision_key, pin) is not None:
            raise PersistenceConflictError("governed revision already exists")
        self.store.complete_configuration_command(self.scope, revision_key, record)
        pointer = {"version": expected + 1, "pin": pin}
        if head is None:
            self.store.complete_configuration_command(self.scope, head_key, pointer)
        elif not self.store.replace_configuration_receipt(self.scope, head_key, head, pointer):
            raise PersistenceConflictError("governed record changed")
        receipt = self.public(record)
        self.store.complete_configuration_command(self.scope, command_key, receipt)
        return receipt
