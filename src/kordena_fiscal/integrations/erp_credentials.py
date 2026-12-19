"""ERP-04: credential preparation through the existing security authorities.

No network dispatch or authorization server. Sandbox only; provider-specific
OAuth exchange/refresh and token verification are explicit adapter ports.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Protocol

from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID

from kordena_fiscal.connectors.omie_v1_api import (
    change_request,
    decode_omie_app_pair,
    list_request,
    read_contract,
    receipt_request,
    record_request,
)
from kordena_fiscal.control_plane import SecretReference, SecretReferenceKind
from kordena_fiscal.control_plane.webhook_policy import (
    ApprovedWebhookConnection,
    WebhookDispatchPolicy,
    normalize_webhook_url,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, HostScope
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.runtime.secret_manager import SecretBindingAdministration
from kordena_fiscal.security.human_identity import HumanIdentityService, PortalPermission
from kordena_fiscal.security.human_mfa import HumanMfaService
from kordena_fiscal.security.s2s import (
    AuthenticatedCaller,
    FiscalCapability,
    S2SAuthorizer,
    WorkloadAuthenticator,
)
from kordena_fiscal.security.secret_binding import SecretBinding
from kordena_fiscal.security.secrets import SecretMaterial
from kordena_fiscal.vault import (
    EphemeralProviderCredentialsMaterial,
    FiscalSecretVault,
    SecretResolutionContext,
    SecretResolutionService,
    SecretUsagePurpose,
)

_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
_BEARER = re.compile(rb"[A-Za-z0-9._~+/-]+={0,2}")
_JWT = re.compile(rb"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
_HEADER = re.compile(rb"[\x21-\x7e]{1,4096}")


class ErpCredentialError(ErpContractError):
    """Safe denial with no external material in diagnostics."""


class ErpCredentialMethod(StrEnum):
    API_KEY = "api_key"
    OAUTH2 = "oauth2"
    JWT = "jwt"
    MTLS = "mtls"
    OMIE_APP_PAIR = "omie_app_pair"


def _aware(value: datetime) -> bool:
    return (
        isinstance(value, datetime)
        and value.tzinfo is not None
        and value.utcoffset() is not None
    )


def _token(value: object) -> bool:
    return isinstance(value, str) and _TOKEN.fullmatch(value) is not None


def _scopes(values: frozenset[str]) -> bool:
    return (
        isinstance(values, frozenset)
        and 0 < len(values) <= 64
        and all(_token(value) for value in values)
    )


def credential_provider_id(
    binding: ErpInstallationBinding, method: ErpCredentialMethod,
) -> str:
    """Reuse provider-scoped Vault partition; include host and installation and version."""
    if not isinstance(binding, ErpInstallationBinding) or not isinstance(
        method, ErpCredentialMethod,
    ):
        raise ErpCredentialError("ERP credential partition is invalid")
    return "erp-" + hashlib.sha256(canonical_erp_json([
        "nfcore.erp.credential/v1", *binding.identity_material,
        binding.product_version, method.value,
    ])).hexdigest()


def credential_reference(
    binding: ErpInstallationBinding, method: ErpCredentialMethod,
) -> SecretReference:
    provider = credential_provider_id(binding, method)
    scope = binding.scope
    return SecretReference(
        reference_id="ref:erp/" + provider,
        kind=SecretReferenceKind.CREDENTIALS,
        tenant_id=scope.tenant_id,
        unit_id=scope.unit_id,
        environment=scope.environment,
        provider_id=provider,
    )


def credential_destination_id(
    binding: ErpInstallationBinding, method: ErpCredentialMethod, operation_id: str,
) -> str:
    if not _token(operation_id):
        raise ErpCredentialError("ERP operation identifier is invalid")
    return "erp-" + hashlib.sha256(canonical_erp_json([
        "nfcore.erp.egress/v1", credential_provider_id(binding, method), operation_id,
    ])).hexdigest()


@dataclass(frozen=True, slots=True)
class ErpCredentialGrant:
    """Read-only projection of approved operation and current consent.

    Must be supplied by the trusted authority, never deserialized from ERP JSON.
    Required scopes come from the operation contract, consented scopes from
    the governed installation, secret revision from existing vault metadata.
    """

    selection: ErpInstallationSelection
    operation_id: str
    method: ErpCredentialMethod
    workload_id: str
    caller_id: str
    consent_reference: str
    consent_revision: int
    required_scopes: frozenset[str]
    consented_scopes: frozenset[str]
    consent_active: bool
    valid_from: datetime
    expires_at: datetime
    secret_revision: int
    canonical_version: str
    destination_url: str
    issuer: str | None = None
    audience: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.selection, ErpInstallationSelection)
            or not isinstance(self.method, ErpCredentialMethod)
            or not all(_token(x) for x in (
                self.operation_id, self.workload_id, self.caller_id,
                self.consent_reference, self.canonical_version,
            ))
            or not _scopes(self.required_scopes)
            or not _scopes(self.consented_scopes)
            or type(self.consent_active) is not bool
            or type(self.consent_revision) is not int
            or self.consent_revision < 1
            or type(self.secret_revision) is not int
            or self.secret_revision < 1
            or not _aware(self.valid_from)
            or not _aware(self.expires_at)
            or self.expires_at <= self.valid_from
        ):
            raise ErpCredentialError("ERP credential grant metadata is invalid")
        canonical, _, _ = normalize_webhook_url(self.destination_url)
        if canonical != self.destination_url:
            raise ErpCredentialError("ERP credential destination is not canonical")
        if self.method in {ErpCredentialMethod.OAUTH2, ErpCredentialMethod.JWT}:
            if not all(
                isinstance(v, str) and 0 < len(v) <= 256 and v.strip() == v
                and all(32 < ord(ch) < 127 for ch in v)
                for v in (self.issuer, self.audience)
            ):
                raise ErpCredentialError("ERP token issuer and audience must be pinned")
        elif self.issuer is not None or self.audience is not None:
            raise ErpCredentialError("ERP non-token method cannot claim token authority")

    def assert_consent(self, now: datetime) -> None:
        if (
            not _aware(now) or not self.consent_active
            or not self.valid_from <= now < self.expires_at
            or not self.required_scopes.issubset(self.consented_scopes)
        ):
            raise ErpCredentialError("ERP consent is unavailable or scope is denied")


class ErpCredentialGrantAuthority(Protocol):
    def current(
        self, selection: ErpInstallationSelection, operation_id: str,
    ) -> ErpCredentialGrant | None: ...


@dataclass(frozen=True, slots=True)
class VerifiedErpToken:
    """Evidence from a trusted contract-specific verifier, not decoded claims."""

    issuer: str
    audience: str
    scopes: frozenset[str]
    not_before: datetime
    expires_at: datetime


class ErpOAuth2Verifier(Protocol):
    """Validate a pre-issued token; provider exchange/refresh stays with its adapter."""

    def verify_oauth2(
        self, token: bytes, grant: ErpCredentialGrant, now: datetime,
    ) -> VerifiedErpToken: ...


class ErpJwtVerifier(Protocol):
    """Verify signature, algorithm, trusted key and claims; decoding is insufficient."""

    def verify_jwt(
        self, token: bytes, grant: ErpCredentialGrant, now: datetime,
    ) -> VerifiedErpToken: ...


class ErpPreparedCredential:
    """Redacted short-lived material; NOT authorization to dispatch network I/O."""

    __slots__ = ("method", "connection", "_material", "_grant", "_revalidate")

    def __init__(
        self, method: ErpCredentialMethod, connection: ApprovedWebhookConnection, material: bytes,
        *, grant: ErpCredentialGrant | None = None,
        revalidate: Callable[[], None] | None = None,
    ) -> None:
        self.method = method
        self.connection = connection
        self._material = SecretMaterial(material)
        self._grant = grant
        self._revalidate = revalidate

    @property
    def secret_revision(self) -> int | None:
        return None if self._grant is None else self._grant.secret_revision

    @property
    def canonical_version(self) -> str | None:
        return None if self._grant is None else self._grant.canonical_version

    @property
    def selection(self) -> ErpInstallationSelection | None:
        return None if self._grant is None else self._grant.selection

    def assert_current(self) -> None:
        self._material.reveal()
        if self._revalidate is None:
            raise ErpCredentialError("ERP dispatch revalidation unavailable")
        self._revalidate()

    def assert_oauth_operation(
        self, selection: ErpInstallationSelection, operation: str, destination: str,
        scopes: frozenset[str],
    ) -> None:
        grant = self._grant
        if (
            grant is None or self.method is not ErpCredentialMethod.OAUTH2
            or grant.method is not self.method or grant.selection != selection
            or grant.operation_id != operation or grant.required_scopes != scopes
            or grant.consented_scopes != scopes or grant.destination_url != destination
            or self.connection.canonical_url != destination
        ):
            raise ErpCredentialError("OAuth operation differs from approved grant")
        self.assert_current()

    def assert_odoo_read(
        self, selection: ErpInstallationSelection, operation: str, url: str, fingerprint: str,
    ) -> None:
        g = self._grant
        if (
            g is None or g.selection != selection or selection.binding.provider != "odoo"
            or self.method is not ErpCredentialMethod.API_KEY or g.method is not self.method
            or g.operation_id != operation or g.destination_url != url
            or self.connection.canonical_url != url
            or g.required_scopes != frozenset({operation, "deployment." + fingerprint})
            or g.consented_scopes != g.required_scopes
            or not _BEARER.fullmatch(self._material.reveal())
        ):
            raise ErpCredentialError("Odoo deployment or key mismatch")
        self.assert_current()

    def header(self) -> tuple[str, bytes] | None:
        value = self._material.reveal()
        if self.method is ErpCredentialMethod.MTLS:
            return None
        if self.method is ErpCredentialMethod.OMIE_APP_PAIR:
            raise ErpCredentialError("ERP body credential cannot be used as a header")
        if self.method is ErpCredentialMethod.API_KEY:
            if self._grant and self._grant.selection.binding.provider == "odoo":
                self.assert_current()
                if not _BEARER.fullmatch(value):
                    raise ErpCredentialError("Odoo API key invalid")
                return "Authorization", b"Bearer " + value
            return "X-API-Key", value
        return "Authorization", b"Bearer " + value

    def _omie_pair(self, operation: str) -> tuple[str, str]:
        contract = read_contract(operation)
        if (
            self.method is not ErpCredentialMethod.OMIE_APP_PAIR
            or self._grant is None or self._grant.operation_id != operation
            or contract is None or self.connection.canonical_url != contract[0]
        ):
            raise ErpCredentialError("ERP credential is not for this Omie read")
        return decode_omie_app_pair(self._material.reveal())

    @contextmanager
    def omie_product_detail_body(self, identifier: int) -> Iterator[SecretMaterial]:
        """Prepare a fixed read body; use only within the active gateway context."""
        with self.omie_record_body("read-product", identifier) as body:
            yield body

    @contextmanager
    def omie_record_body(self, operation: str, identifier: int) -> Iterator[SecretMaterial]:
        app_key, app_secret = self._omie_pair(operation)
        with SecretMaterial(
            record_request(operation, identifier, app_key=app_key, app_secret=app_secret),
        ) as body:
            yield body

    @contextmanager
    def omie_receipt_page_body(
        self, start: date, end: date, cursor: int, limit: int,
    ) -> Iterator[SecretMaterial]:
        app_key, app_secret = self._omie_pair("read-payment")
        with SecretMaterial(
            receipt_request(start, end, cursor, limit, app_key=app_key, app_secret=app_secret),
        ) as body:
            yield body

    @contextmanager
    def omie_change_page_body(
        self, operation: str, start: date, end: date, page: int, limit: int,
    ) -> Iterator[SecretMaterial]:
        app_key, app_secret = self._omie_pair(operation)
        with SecretMaterial(change_request(
            operation, start, end, page, limit, app_key=app_key, app_secret=app_secret,
        )) as body:
            yield body

    @contextmanager
    def omie_product_page_body(self, page: int, limit: int) -> Iterator[SecretMaterial]:
        app_key, app_secret = self._omie_pair("read-product")
        with SecretMaterial(
            list_request(page, limit, app_key=app_key, app_secret=app_secret),
        ) as body:
            yield body

    def client_pkcs12(self) -> bytes:
        if self.method is not ErpCredentialMethod.MTLS:
            raise ErpCredentialError("ERP credential is not client TLS material")
        return self._material.reveal()

    def close(self) -> None:
        self._material.close()

    def __repr__(self) -> str:
        return "ErpPreparedCredential(<redacted; sandbox only>)"


def _current_grant(
    runtime: ErpConnectorRuntime,
    authority: ErpCredentialGrantAuthority,
    scope: ExecutionScope,
    installation_id: str,
    operation_id: str,
) -> ErpCredentialGrant:
    resolved = runtime.resolve(scope, installation_id, operation_id)
    if (
        resolved.descriptor.engine != "canonical_facts_sandbox"
        or resolved.operation.capability != "facts.validation"
        or resolved.operation.protocol != "in_process"
    ):
        raise ErpCredentialError("ERP credential sandbox cannot activate provider operations")
    grant = authority.current(resolved.selection, operation_id)
    if (
        not isinstance(grant, ErpCredentialGrant)
        or grant.selection != resolved.selection
        or grant.operation_id != operation_id
    ):
        raise ErpCredentialError("ERP credential grant is not current for this installation")
    if (
        resolved.descriptor.key.provider == "omie"
        or grant.method is ErpCredentialMethod.OMIE_APP_PAIR
    ):
        key = resolved.descriptor.key
        contract = read_contract(operation_id)
        if (
            (key.provider, key.product, key.product_version) != ("omie", "Omie ERP", "v1")
            or grant.method is not ErpCredentialMethod.OMIE_APP_PAIR
            or contract is None
            or grant.destination_url != contract[0]
            or grant.required_scopes != frozenset({contract[1]})
        ):
            raise ErpCredentialError("ERP Omie credential contract differs")
    return grant


def _assert_binding(
    binding: SecretBinding | None,
    grant: ErpCredentialGrant,
    environment: str,
    now: datetime,
    *,
    require_active: bool = True,
) -> SecretBinding:
    ref = credential_reference(grant.selection.binding, grant.method)
    if (
        binding is None
        or binding.reference_id != ref.reference_id
        or binding.tenant_id != ref.tenant_id
        or binding.unit_id != ref.unit_id
        or binding.fiscal_environment != ref.environment.value
        or binding.provider_id != ref.provider_id
        or binding.kind != "credentials"
        or binding.purpose != SecretUsagePurpose.PROVIDER_AUTHENTICATION.value
        or binding.workload_id != grant.workload_id
        or binding.runtime_environment != environment
        or binding.revision != grant.secret_revision
        or binding.canonical_version != grant.canonical_version
        or (require_active and (
            binding.state != "active"
            or (binding.not_after is not None and binding.not_after <= now)
        ))
    ):
        raise ErpCredentialError("ERP vault binding is absent, stale or outside its partition")
    return binding


def _assert_token(proof: VerifiedErpToken, grant: ErpCredentialGrant, now: datetime) -> None:
    if (
        not isinstance(proof, VerifiedErpToken)
        or proof.issuer != grant.issuer
        or proof.audience != grant.audience
        or not _scopes(proof.scopes)
        or not grant.required_scopes.issubset(proof.scopes)
        or not proof.scopes.issubset(grant.consented_scopes)
        or not _aware(proof.not_before)
        or not _aware(proof.expires_at)
        or not proof.not_before <= now < proof.expires_at <= grant.expires_at
    ):
        raise ErpCredentialError("ERP token proof is invalid or exceeds consent")


class ErpCredentialGateway:
    """Compose registry, S2S, vault and egress; no provider calls or fiscal effects."""

    def __init__(
        self,
        *,
        runtime: ErpConnectorRuntime,
        grants: ErpCredentialGrantAuthority,
        unit_of_work_factory: FiscalUnitOfWorkFactory,
        vault: FiscalSecretVault,
        egress: WebhookDispatchPolicy,
        authenticator: WorkloadAuthenticator,
        authorizer: S2SAuthorizer,
        runtime_environment: str,
        workload_id: str,
        oauth2: ErpOAuth2Verifier | None = None,
        jwt: ErpJwtVerifier | None = None,
        enabled: bool = False,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if runtime_environment not in {"test", "development", "staging", "production"}:
            raise ErpCredentialError("ERP credential runtime environment is invalid")
        if type(enabled) is not bool or not _token(workload_id):
            raise ErpCredentialError("ERP credential composition is invalid")
        self._runtime = runtime
        self._grants = grants
        self._factory = unit_of_work_factory
        self._resolver = SecretResolutionService(
            unit_of_work_factory=unit_of_work_factory, vault=vault,
        )
        self._egress = egress
        self._authenticator = authenticator
        self._authorizer = authorizer
        self._environment = runtime_environment
        self._workload = workload_id
        self._oauth2 = oauth2
        self._jwt = jwt
        self._enabled = enabled
        self._clock = clock or (lambda: datetime.now(UTC))

    def _binding(self, grant: ErpCredentialGrant, now: datetime) -> SecretBinding:
        ref = credential_reference(grant.selection.binding, grant.method)
        with self._factory() as uow:
            current = uow.secret_bindings.get(ref.reference_id)
            unit = uow.control_plane.get_unit(ref.tenant_id, ref.unit_id)
            reference = uow.control_plane.get_secret_reference(
                ref.tenant_id, ref.unit_id, ref.environment, ref.kind,
                provider_id=ref.provider_id,
            )
        if (
            reference != ref or unit is None
            or ref.environment not in unit.enabled_environments
        ):
            raise ErpCredentialError("ERP canonical vault reference is unavailable")
        return _assert_binding(current, grant, self._environment, now)

    def _destination(
        self, grant: ErpCredentialGrant, now: datetime,
    ) -> ApprovedWebhookConnection:
        binding = grant.selection.binding
        dest = credential_destination_id(binding, grant.method, grant.operation_id)
        result = self._egress.authorize(binding.scope, dest, grant.destination_url, now)
        canonical, hostname, path = normalize_webhook_url(grant.destination_url)
        if (
            not isinstance(result, ApprovedWebhookConnection)
            or result.canonical_url != canonical
            or result.hostname != hostname
            or result.path != path
            or type(result.version) is not int or result.version < 1
        ):
            raise ErpCredentialError("ERP egress result differs from the approved destination")
        return result

    def _validate_material(
        self, material: bytes, grant: ErpCredentialGrant, now: datetime,
    ) -> datetime | None:
        if type(material) is not bytes or not 0 < len(material) <= 65_536:
            raise ErpCredentialError("ERP credential material is malformed")
        if grant.method is ErpCredentialMethod.API_KEY:
            if _HEADER.fullmatch(material) is None:
                raise ErpCredentialError("ERP API key is not a safe header value")
        elif grant.method is ErpCredentialMethod.OMIE_APP_PAIR:
            decode_omie_app_pair(material)
        elif grant.method is ErpCredentialMethod.OAUTH2:
            if self._oauth2 is None or len(material) > 4096 or not _BEARER.fullmatch(material):
                raise ErpCredentialError("ERP OAuth2 verifier or token is unavailable")
            proof = self._oauth2.verify_oauth2(material, grant, now)
            _assert_token(proof, grant, now)
            return proof.expires_at
        elif grant.method is ErpCredentialMethod.JWT:
            if self._jwt is None or len(material) > 8192 or not _JWT.fullmatch(material):
                raise ErpCredentialError("ERP JWT verifier or signed token is unavailable")
            proof = self._jwt.verify_jwt(material, grant, now)
            _assert_token(proof, grant, now)
            return proof.expires_at
        elif grant.method is ErpCredentialMethod.MTLS:
            # The PKCS#12 parser associates the certificate with its private key.
            # The future transport must enforce peer trust, SNI and pinned address.
            try:
                key, cert, _ = pkcs12.load_key_and_certificates(material, None)
                if key is None or cert is None:
                    raise ValueError
                usage = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
                if (
                    ExtendedKeyUsageOID.CLIENT_AUTH not in usage
                    or not cert.not_valid_before_utc <= now < cert.not_valid_after_utc
                ):
                    raise ValueError
                return cert.not_valid_after_utc
            except Exception:
                raise ErpCredentialError("ERP client TLS credential is invalid") from None
        else:
            raise ErpCredentialError("ERP credential method is not supported")
        return None

    @contextmanager
    def prepare(
        self,
        *,
        caller: AuthenticatedCaller,
        host_scope: HostScope,
        correlation_id: str,
        installation_id: str,
        operation_id: str,
    ) -> Iterator[ErpPreparedCredential]:
        if not self._enabled or self._environment not in {"test", "development"}:
            raise ErpCredentialError("ERP credential sandbox is disabled")
        try:
            now = self._clock()
            if not _aware(now):
                raise ErpCredentialError("ERP credential clock is invalid")
            self._authenticator.revalidate(caller, now=now)
            if not any(
                g.tenant_id == host_scope.tenant_id and g.unit_id == host_scope.unit_id
                for g in caller.identity.scope_grants
            ):
                raise ErpCredentialError("ERP credential sandbox requires exact S2S scope")
            authorized = self._authorizer.authorize(
                caller=caller, host_scope=host_scope, environment=FiscalEnvironment.HOMOLOGATION,
                capability=FiscalCapability.CAPABILITIES_READ, correlation_id=correlation_id,
                now=now,
            )
            scope = authorized.scope
            if scope.environment is not FiscalEnvironment.HOMOLOGATION:
                raise ErpCredentialError("ERP credential sandbox cannot use production")
            grant = _current_grant(
                self._runtime, self._grants, scope, installation_id, operation_id,
            )
            grant.assert_consent(now)
            if grant.workload_id != self._workload or grant.caller_id != caller.identity.caller_id:
                raise ErpCredentialError("ERP credential grant is not for this workload")
            initial = self._binding(grant, now)
            connection = self._destination(grant, now)
            ref = credential_reference(grant.selection.binding, grant.method)
            context = SecretResolutionContext(
                scope, SecretUsagePurpose.PROVIDER_AUTHENTICATION,
                SecretReferenceKind.CREDENTIALS, self._workload, ref.provider_id,
            )
            material = self._resolver.resolve(context)
            if (
                not isinstance(material, EphemeralProviderCredentialsMaterial)
                or material.reference_id != ref.reference_id
            ):
                raise ErpCredentialError("ERP vault returned another credential reference")
            current_time = self._clock()
            grant.assert_consent(current_time)
            material_expiry = self._validate_material(
                material.credential_bytes, grant, current_time,
            )
            final_time = self._clock()
            self._authenticator.revalidate(caller, now=final_time)
            grant.assert_consent(final_time)
            if self._destination(grant, final_time) != connection:
                raise ErpCredentialError("ERP egress changed during preparation")
            # Re-read all authorities AFTER both secret and DNS operations.
            final_time = self._clock()
            self._authenticator.revalidate(caller, now=final_time)
            grant.assert_consent(final_time)
            confirmed = self._authorizer.authorize(
                caller=caller, host_scope=host_scope, environment=FiscalEnvironment.HOMOLOGATION,
                capability=FiscalCapability.CAPABILITIES_READ, correlation_id=correlation_id,
                now=final_time,
            )
            if confirmed.scope != scope:
                raise ErpCredentialError("ERP canonical binding changed during preparation")
            if (
                _current_grant(self._runtime, self._grants, scope, installation_id, operation_id)
                != grant or self._binding(grant, final_time) != initial
            ):
                raise ErpCredentialError("ERP authorization changed during preparation")
            # Token expiry may be shorter than the grant: revalidate at final time.
            if material_expiry is not None and final_time >= material_expiry:
                raise ErpCredentialError("ERP credential expired during preparation")
            def assert_current() -> None:
                try:
                    current_time = self._clock()
                    self._authenticator.revalidate(caller, now=current_time)
                    grant.assert_consent(current_time)
                    if self._destination(grant, current_time) != connection:
                        raise ErpCredentialError("ERP egress changed before dispatch")
                    current_time = self._clock()
                    self._authenticator.revalidate(caller, now=current_time)
                    grant.assert_consent(current_time)
                    current_scope = self._authorizer.authorize(
                        caller=caller, host_scope=host_scope,
                        environment=FiscalEnvironment.HOMOLOGATION,
                        capability=FiscalCapability.CAPABILITIES_READ,
                        correlation_id=correlation_id, now=current_time,
                    ).scope
                    if (
                        current_scope != scope
                        or _current_grant(
                            self._runtime, self._grants, scope, installation_id, operation_id,
                        ) != grant
                        or self._binding(grant, current_time) != initial
                        or (material_expiry is not None and current_time >= material_expiry)
                    ):
                        raise ErpCredentialError("ERP authorization changed before dispatch")
                except ErpCredentialError:
                    raise
                except Exception:
                    raise ErpCredentialError("ERP dispatch authorization denied") from None

            prepared = ErpPreparedCredential(
                grant.method, connection, material.credential_bytes,
                grant=grant, revalidate=assert_current,
            )
        except ErpCredentialError:
            raise
        except Exception:
            raise ErpCredentialError("ERP credential authorization denied or unavailable") from None
        try:
            yield prepared
        finally:
            prepared.close()


class ErpCredentialAdministration:
    """Sandbox metadata lifecycle through existing CAS/audit; no cloud secret writes."""

    def __init__(
        self,
        *,
        runtime: ErpConnectorRuntime,
        grants: ErpCredentialGrantAuthority,
        unit_of_work_factory: FiscalUnitOfWorkFactory,
        identity: HumanIdentityService,
        mfa: HumanMfaService,
        runtime_environment: str,
        enabled: bool = False,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._runtime = runtime
        self._grants = grants
        self._identity = identity
        self._mfa = mfa
        if type(enabled) is not bool:
            raise ErpCredentialError("ERP administration enablement is invalid")
        self._enabled = enabled
        self._environment = runtime_environment
        self._clock = clock or (lambda: datetime.now(UTC))
        self._admin = SecretBindingAdministration(unit_of_work_factory, clock=self._clock)

    def change(
        self,
        *,
        session_token: str,
        csrf_token: str,
        scope: ExecutionScope,
        installation_id: str,
        operation_id: str,
        expected_revision: int,
        replacement: SecretBinding | None = None,
    ) -> None:
        """Rotate to pre-provisioned version, or revoke locally if replacement is None."""
        if (
            not self._enabled or self._environment not in {"test", "development"}
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
            or type(expected_revision) is not int or expected_revision < 1
        ):
            raise ErpCredentialError("ERP credential administration is outside sandbox")
        try:
            now = self._clock()
            if not _aware(now):
                raise ErpCredentialError("ERP credential clock is invalid")
            human = self._identity.authenticate_session(session_token=session_token, now=now)
            self._identity.assert_csrf(human, csrf_token)
            human.assert_permission(PortalPermission.INTEGRATION_MANAGE, unit_id=scope.unit_id)
            if (
                human.tenant_id != scope.tenant_id
                or not human.account.is_platform_admin
                or not self._mfa.has_recent_step_up(human.session_id, now)
            ):
                raise ErpCredentialError("ERP credential administration requires scoped MFA")
            grant = _current_grant(
                self._runtime, self._grants, scope, installation_id, operation_id,
            )
            ref = credential_reference(grant.selection.binding, grant.method)
            current = _assert_binding(
                self._admin.current_binding(ref.reference_id), grant, self._environment, now,
                require_active=False,
            )
            if current.state != "active" or current.revision != expected_revision:
                raise ErpCredentialError("ERP credential revision is stale or revoked")
            if replacement is None:
                target = replace(current, state="revoked", revision=current.revision + 1)
            else:
                grant.assert_consent(now)
                updated_grant = replace(
                    grant, secret_revision=current.revision + 1,
                    canonical_version=str(replacement.canonical_version),
                )
                target = _assert_binding(replacement, updated_grant, self._environment, now)
                if (
                    target.canonical_version == current.canonical_version
                    or (target.resource, target.cloud_version)
                    == (current.resource, current.cloud_version)
                ):
                    raise ErpCredentialError("ERP rotation requires a different pinned version")
            if _current_grant(
                self._runtime, self._grants, scope, installation_id, operation_id,
            ) != grant:
                raise ErpCredentialError("ERP credential grant changed during administration")
            self._admin.put(
                actor=human, binding=target, expected_revision=expected_revision,
                correlation_id=scope.correlation_id,
            )
        except ErpCredentialError:
            raise
        except Exception:
            raise ErpCredentialError("ERP credential administration denied") from None
