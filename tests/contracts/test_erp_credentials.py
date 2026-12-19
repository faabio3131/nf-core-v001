"""ERP-04: real canonical vault/egress/admin boundaries with synthetic provider I/O."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs
from uuid import uuid4

import google_crc32c
import psycopg
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from kordena_fiscal.connectors.omie_v1_api import OMIE_PRODUCT_URL, detail_request, read_contract
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.control_plane.webhook_policy import DurableWebhookEgressPolicy
from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalBindingRegistry,
    FiscalEnvironment,
    FiscalUnitId,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.integrations import odoo19 as od
from kordena_fiscal.integrations.contaazul_oauth import TOKEN_URL, SandboxOAuth
from kordena_fiscal.integrations.contaazul_sync import (
    ORIGIN,
    SCOPES,
    Capture,
    ContaAzulInstallation,
    collect,
    read,
    rename_in_sandbox,
)
from kordena_fiscal.integrations.contaazul_v1 import (
    MANIFEST,
    ReviewRequired,
    SandboxIngress,
    sandbox_registry,
)
from kordena_fiscal.integrations.erp_contract import (
    ErpInstallationBinding,
    canonical_erp_json,
)
from kordena_fiscal.integrations.erp_credentials import (
    ErpCredentialAdministration,
    ErpCredentialError,
    ErpCredentialGateway,
    ErpCredentialGrant,
    ErpCredentialMethod,
    VerifiedErpToken,
    credential_destination_id,
    credential_provider_id,
    credential_reference,
)
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress, ErpIngressError
from kordena_fiscal.integrations.erp_mapping import ErpMappingEngine, MappedErpFacts
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.integrations.erp_sdk import (
    build_mapping_candidate,
    build_sandbox_candidate,
    compare_connector_versions,
)
from kordena_fiscal.integrations.omie_authenticated_source import (
    OmieAuthenticatedCatalogue,
    OmieDispatchError,
    OmieIdentityProof,
    OmieSandboxReadBudget,
)
from kordena_fiscal.integrations.omie_installation import OmieSandboxInstallationAuthority
from kordena_fiscal.integrations.omie_pull import OmieSandboxPull
from kordena_fiscal.integrations.omie_v1 import (
    OMIE_SANDBOX_SHA256,
    OmieFactProof,
    OmieReviewRequired,
    omie_sandbox_registry,
)
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.persistence.sqlite import SqliteFiscalDatabase
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    HumanIdentityService,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.security.human_mfa import HumanMfaService, InMemoryHumanMfaStore
from kordena_fiscal.security.s2s import (
    CallerIdentity,
    FiscalCapability,
    FixedWindowRateLimiter,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    InMemoryWebhookKeyRing,
    S2SAuthorizer,
    WebhookSecurity,
    WorkloadAuthenticator,
    WorkloadCredentialRecord,
)
from kordena_fiscal.security.secret_binding import SecretBinding
from kordena_fiscal.security.secrets import SecretResolutionError
from kordena_fiscal.vault import ExternalFiscalSecretVault
from kordena_fiscal.vault.google_secret_manager import (
    DurableGsmReader,
    GoogleFiscalSecretClient,
    GsmPayload,
    encode_gsm_envelope,
)

# isort: split
# Load the commercial DTO after persistence has finished importing its stores.
from kordena_fiscal.control_plane.commercial import WebhookDestinationConfig

CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "erp" / "v1"
API_KEY = b"synthetic-api-key-only"
OAUTH_TOKEN = b"synthetic-oauth-access-token-only"
SIGNING_KEY = b"synthetic-jwt-test-key-not-for-real-use"
URL = "https://erp.example.test/api/facts"
RESOURCE = "projects/nfcore-synthetic/secrets/erp-sandbox"
OPERATION = "purchase-read"
CORRELATION = "erp04-correlation"


class _Authority:
    def __init__(self, selection, grant):
        self.selection = selection
        self.grant = grant

    def resolve_active(self, scope):
        return self.selection

    def current(self, selection, operation_id):
        return self.grant


class _Dns:
    def __init__(self, hostname="erp.example.test"):
        self.hostname = hostname
        self.result = ("93.184.216.34",)
        self.calls = 0
        self.next_result = None

    def addresses(self, hostname):
        assert hostname == self.hostname
        self.calls += 1
        value = self.result
        if self.next_result is not None:
            self.result = self.next_result
        return value


class _Access:
    def __init__(self, binding, material):
        self.calls = []
        self.callback = lambda: None
        self.set_material(binding, material)

    def set_material(self, binding, material):
        data = encode_gsm_envelope(binding, material)
        self.payload = GsmPayload(binding.version_name, data, google_crc32c.value(data))

    def access(self, name):
        self.calls.append(name)
        self.callback()
        return self.payload


class _Audit:
    def __init__(self):
        self.events = []

    def record(self, event):
        self.events.append(event)


def _b64(value: bytes) -> bytes:
    return base64.urlsafe_b64encode(value).rstrip(b"=")


def _jwt(now: datetime) -> bytes:
    # Synthetic HS256 fixture only. The gateway never selects a JWT algorithm
    # from a provider token; a real adapter must implement its pinned verifier.
    header = _b64(b'{"alg":"HS256","typ":"JWT"}')
    claims = _b64(canonical_erp_json({
        "iss": "synthetic-issuer", "aud": "synthetic-audience",
        "scope": "orders.read", "nbf": int((now - timedelta(seconds=10)).timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }))
    body = header + b"." + claims
    return body + b"." + _b64(hmac.digest(SIGNING_KEY, body, "sha256"))


class _Verifier:
    def __init__(self, now):
        self.proof = VerifiedErpToken(
            "synthetic-issuer", "synthetic-audience", frozenset({"orders.read"}),
            now - timedelta(seconds=10), now + timedelta(minutes=10),
        )
        self.calls = 0

    def verify_oauth2(self, token, grant, now):
        self.calls += 1
        if token != OAUTH_TOKEN:
            raise ErpCredentialError("synthetic OAuth token is not active")
        return self.proof

    def verify_jwt(self, token, grant, now):
        self.calls += 1
        header, body, signature = token.split(b".")
        if (
            header != _b64(b'{"alg":"HS256","typ":"JWT"}')
            or not hmac.compare_digest(
                signature, _b64(hmac.digest(SIGNING_KEY, header + b"." + body, "sha256")),
            )
        ):
            raise ErpCredentialError("synthetic JWT signature denied")
        claims = json.loads(base64.urlsafe_b64decode(body + b"=" * (-len(body) % 4)))
        assert claims["iss"] == "synthetic-issuer"
        assert claims["aud"] == "synthetic-audience"
        assert claims["scope"] == "orders.read"
        return self.proof


def _client_certificate(now, *, client_auth=True, expired=False):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic ERP client")])
    end = now - timedelta(seconds=1) if expired else now + timedelta(hours=1)
    usage = ExtendedKeyUsageOID.CLIENT_AUTH if client_auth else ExtendedKeyUsageOID.SERVER_AUTH
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(hours=2)).not_valid_after(end)
        .add_extension(x509.ExtendedKeyUsage([usage]), critical=True)
        .sign(key, hashes.SHA256())
    )
    return pkcs12.serialize_key_and_certificates(
        b"synthetic", key, cert, None, serialization.NoEncryption(),
    )


class _World:
    def __init__(self, database, method=ErpCredentialMethod.API_KEY, *,
                 tenant_id="erp04-tenant", ca_product=None, od_profile=None, od_kind="product",
                 totvs=None, sap=None):
        self.db = database
        self.now = datetime.now(UTC)
        # A shared PostgreSQL database retains each test's canonical binding.
        # Isolate both host identity and binding ID per synthetic tenant.
        self.host = HostScope(
            HostNamespace("synthetic-erp"), f"external-{tenant_id}", "external-unit",
        )
        account_binding = FiscalAccountBinding(
            f"binding-{tenant_id}", self.host,
            FiscalAccountId(tenant_id), FiscalUnitId("erp04-unit"),
        )
        self.scope = account_binding.to_execution_scope(
            environment=FiscalEnvironment.HOMOLOGATION, correlation_id=CORRELATION,
        )
        self.binding = ErpInstallationBinding(
            scope=self.scope, provider="synthetic-erp", product="Synthetic ERP",
            product_version="1.0", installation_id="installation-1",
            external_account_id="account-1", external_company_id="company-1",
            external_branch_id="branch-1",
        )
        manifests = json.loads((CONTRACT / "examples/connector-manifests.json").read_bytes())
        manifest = manifests["manifests"][0]
        raw = canonical_erp_json(manifest)
        digest = hashlib.sha256(raw).hexdigest()
        source = hashlib.sha256((CONTRACT / "schemas/erp-facts.schema.json").read_bytes())
        registry = ErpConnectorRegistry(
            [(raw, digest)], approved_source_contracts={"erp-facts-v1": source.hexdigest()},
        )
        self.operation = OPERATION
        self.url = URL
        self.read_scope = "orders.read"
        self.hostname = "erp.example.test"
        profile = manifest["configuration_profile"]
        if method is ErpCredentialMethod.OMIE_APP_PAIR:
            self.binding = replace(
                self.binding, provider="omie", product="Omie ERP", product_version="v1",
                external_company_id="11222333000181",
            )
            registry = omie_sandbox_registry()
            digest = OMIE_SANDBOX_SHA256
            profile = "omie.v1-internal-sandbox"
            self.operation = "read-product"
            self.url = OMIE_PRODUCT_URL
            self.read_scope = "products.read"
            self.hostname = "app.omie.com.br"
        if totvs:
            adapter, profile_tv, customer = totvs
            key = profile_tv.key
            self.binding = replace(
                self.binding, provider=key.provider, product=key.product,
                product_version=key.product_version, external_company_id="11222333000181",
                external_account_id=profile_tv.account, external_branch_id=profile_tv.branch,
            )
            registry = adapter.registry()
            digest = adapter.manifest
            profile = adapter.resource + ".internal-sandbox"
            self.operation = "read-partner"
            self.url = adapter.route(profile_tv, customer)[0]
            self.hostname = profile_tv.hostname
        if od_profile:
            self.binding = replace(
                self.binding, provider="odoo", product="Odoo Custom", product_version="19.0",
                external_company_id="11222333000181", external_account_id=od_profile.database,
                external_branch_id=str(od_profile.company),
            )
            registry = od.sandbox_registry()
            digest = od.MANIFEST
            profile = "odoo.19-internal-sandbox"
            self.operation = "read-" + od_kind
            self.url = od_profile.url(od_kind)
            self.hostname = od_profile.host
        if ca_product:
            self.binding = replace(
                self.binding, provider="contaazul", product="Conta Azul", product_version="v1",
                external_company_id="11222333000181",
            )
            registry = sandbox_registry()
            digest = MANIFEST
            profile = "contaazul.v1-internal-sandbox"
            self.operation = "read-product"
            self.url = ORIGIN + "/" + ca_product
            self.hostname = "api-v2.contaazul.com"
        self.selection = ErpInstallationSelection(
            self.binding, digest, profile,
            "cfg.erp04", 1, frozenset({self.operation}), True,
        )
        self.method = method
        self.reference = credential_reference(self.binding, method)
        token_method = method in {ErpCredentialMethod.OAUTH2, ErpCredentialMethod.JWT}
        self.grant = ErpCredentialGrant(
            selection=self.selection, operation_id=self.operation, method=method,
            workload_id="nfcore-worker", caller_id="erp04-caller",
            consent_reference="consent.synthetic", consent_revision=1,
            required_scopes=frozenset({self.read_scope}),
            consented_scopes=frozenset({self.read_scope}), consent_active=True,
            valid_from=self.now - timedelta(minutes=1), expires_at=self.now + timedelta(hours=2),
            secret_revision=1, canonical_version="v1", destination_url=self.url,
            issuer="synthetic-issuer" if token_method else None,
            audience="synthetic-audience" if token_method else None,
        )
        self.authority = _Authority(self.selection, self.grant)
        self.runtime = ErpConnectorRuntime(registry, self.authority, sandbox_enabled=True)
        self.secret = SecretBinding(
            reference_id=self.reference.reference_id, tenant_id=self.scope.tenant_id,
            unit_id=self.scope.unit_id, purpose="provider-authentication",
            runtime_environment="test", fiscal_environment="homologation",
            provider_id=self.reference.provider_id, workload_id="nfcore-worker",
            kind="credentials", canonical_version="v1", resource=RESOURCE,
            cloud_version="1", not_after=self.now + timedelta(hours=1),
        )
        self.destination = credential_destination_id(self.binding, method, self.operation)
        with database() as uow:
            uow.control_plane.add_organization(
                FiscalOrganization(self.scope.tenant_id, "Synthetic organization"),
            )
            uow.control_plane.add_unit(
                FiscalUnitRegistration(self.scope.tenant_id, self.scope.unit_id, "Synthetic unit"),
            )
            if (method is ErpCredentialMethod.OMIE_APP_PAIR or ca_product
                    or od_profile or totvs or sap):
                uow.bindings.add(account_binding)
            uow.control_plane.add_secret_reference(self.reference)
            uow.secret_bindings.put(self.secret, expected_revision=0)
            uow.commercial.put_webhook_destination(WebhookDestinationConfig(
                self.destination, self.scope.tenant_id, self.scope.unit_id,
                self.scope.environment, self.url,
            ))
            version = uow.commercial.advance_configuration_version(
                self.scope, "webhooks", self.destination, 0,
            )
            uow.commercial.record_webhook_approval(
                self.scope, self.destination, status="approved", version=version,
                expires_at=(self.now + timedelta(hours=1)).isoformat(),
                url_sha256=hashlib.sha256(self.url.encode()).hexdigest(),
                requested_by="synthetic-requester", approved_by="synthetic-reviewer",
            )
            uow.commit()
        if method is ErpCredentialMethod.OAUTH2:
            self.material = OAUTH_TOKEN
        elif method is ErpCredentialMethod.JWT:
            self.material = _jwt(self.now)
        elif method is ErpCredentialMethod.MTLS:
            self.material = _client_certificate(self.now)
        elif method is ErpCredentialMethod.OMIE_APP_PAIR:
            self.material = canonical_erp_json({
                "app_key": "synthetic-omie-key", "app_secret": "synthetic-omie-material",
            })
        else:
            self.material = API_KEY
        self.access = _Access(self.secret, self.material)
        self.audit = _Audit()
        reader = DurableGsmReader(
            uow_factory=database, access=self.access, environment="test",
            workload_id="nfcore-worker", allowed_resources=frozenset({RESOURCE}),
            clock=lambda: self.now,
        )
        self.vault = ExternalFiscalSecretVault(
            client=GoogleFiscalSecretClient(reader), audit=self.audit,
        )
        self.dns = _Dns(self.hostname)
        self.egress = DurableWebhookEgressPolicy(database, self.dns)
        self.identity = CallerIdentity(
            caller_id="erp04-caller", host_namespace=self.host.namespace,
            capabilities=frozenset({FiscalCapability.CAPABILITIES_READ}),
            scope_grants=(HostScopeGrant(self.host.tenant_id, self.host.unit_id),),
            environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
        )
        self.record = WorkloadCredentialRecord.from_secret(
            credential_id="erp04-workload", caller=self.identity, secret="synthetic-" * 5,
            valid_from=self.now - timedelta(hours=1), expires_at=self.now + timedelta(hours=1),
        )
        self.authenticator = WorkloadAuthenticator((self.record,))
        self.caller = self.authenticator.authenticate(
            credential_id=self.record.credential_id, presented_secret="synthetic-" * 5,
            now=self.now,
        )
        self.authorizer = S2SAuthorizer(
            bindings=FiscalBindingRegistry((account_binding,)),
            audit_sink=InMemorySecurityAuditSink(),
        )
        self.verifier = _Verifier(self.now)

    def gateway(self, **changes):
        args = dict(
            runtime=self.runtime, grants=self.authority, unit_of_work_factory=self.db,
            vault=self.vault, egress=self.egress, authenticator=self.authenticator,
            authorizer=self.authorizer, runtime_environment="test",
            workload_id="nfcore-worker", oauth2=self.verifier, jwt=self.verifier,
            enabled=True, clock=lambda: self.now,
        )
        args.update(changes)
        return ErpCredentialGateway(**args)

    def prepare(self, gateway=None, **changes):
        args = dict(
            caller=self.caller, host_scope=self.host, correlation_id=CORRELATION,
            installation_id=self.binding.installation_id, operation_id=self.operation,
        )
        args.update(changes)
        return (gateway or self.gateway()).prepare(**args)

    def revoke_egress(self):
        with self.db() as uow:
            uow.commercial.record_webhook_approval(
                self.scope, self.destination, status="revoked", version=None,
                expires_at=None, url_sha256=None,
            )
            uow.commit()


@pytest.fixture
def db(tmp_path):
    database = SqliteFiscalDatabase(tmp_path / "erp04-synthetic.sqlite3")
    database.initialize()
    return database


@pytest.mark.parametrize("method", list(ErpCredentialMethod))
def test_prepare_methods_reuses_governed_vault_and_pinned_egress(db, method):
    world = _World(db, method)
    with world.prepare() as prepared:
        assert prepared.method is method
        assert prepared.connection.address == "93.184.216.34"
        assert prepared.connection.hostname == world.hostname
        if method is ErpCredentialMethod.OMIE_APP_PAIR:
            with pytest.raises(ErpCredentialError):
                prepared.header()
            with pytest.raises(ErpCredentialError):
                prepared.client_pkcs12()
            with prepared.omie_product_detail_body(71) as body:
                assert repr(body) == "SecretMaterial(<redacted>)"
                assert json.loads(body.reveal()) == {
                    "call": "ConsultarProduto", "param": [{"codigo_produto": 71}],
                    **json.loads(world.material),
                }
            with pytest.raises(SecretResolutionError):
                body.reveal()
            with prepared.omie_product_page_body(1, 20) as page:
                assert json.loads(page.reveal())["call"] == "ListarProdutos"
            with pytest.raises(SecretResolutionError):
                page.reveal()
        elif method is ErpCredentialMethod.MTLS:
            assert prepared.header() is None
            assert prepared.client_pkcs12() == world.material
        else:
            header = ("X-API-Key", API_KEY) if method is ErpCredentialMethod.API_KEY else (
                "Authorization", b"Bearer " + world.material,
            )
            assert prepared.header() == header
        assert repr(prepared) == "ErpPreparedCredential(<redacted; sandbox only>)"
    with pytest.raises(SecretResolutionError):
        prepared.header()
    assert world.access.calls == [world.secret.version_name]
    assert world.dns.calls == 2
    assert [event.outcome for event in world.audit.events] == ["resolved"]
    assert API_KEY.decode() not in repr(world.audit.events)
    if method in {ErpCredentialMethod.OAUTH2, ErpCredentialMethod.JWT}:
        assert world.verifier.calls == 1
    if method is ErpCredentialMethod.OMIE_APP_PAIR:
        with pytest.raises(SecretResolutionError), prepared.omie_product_detail_body(71):
            pytest.fail("closed body credential escaped")


@pytest.mark.parametrize(
    "axis",
    ["tenant", "unit", "host", "environment", "account", "company", "branch",
     "installation", "provider", "product", "version", "method"],
)
def test_vault_reference_is_disjoint_for_every_identity_axis(db, axis):
    world = _World(db)
    binding = world.binding
    changes = {
        "tenant": {"tenant_id": "other-tenant"}, "unit": {"unit_id": "other-unit"},
        "host": {"host_namespace": "other-host"},
        "environment": {"environment": FiscalEnvironment.PRODUCTION},
    }
    if axis in changes:
        candidate = replace(binding, scope=replace(binding.scope, **changes[axis]))
    elif axis == "method":
        assert credential_reference(binding, ErpCredentialMethod.JWT) != world.reference
        return
    else:
        fields = {
            "account": "external_account_id", "company": "external_company_id",
            "branch": "external_branch_id", "installation": "installation_id",
            "provider": "provider", "product": "product", "version": "product_version",
        }
        candidate = replace(binding, **{fields[axis]: "different"})
    assert credential_provider_id(candidate, world.method) != world.reference.provider_id
    assert credential_reference(candidate, world.method) != world.reference


@pytest.mark.parametrize(
    "case",
    ["consent", "expired", "scope", "workload", "caller", "pin", "missing", "inactive",
     "installation", "operation", "host", "external_tenant", "s2s_revoked", "disabled",
     "production_runtime", "staging_runtime"],
)
def test_reject_before_secret_resolution(db, case):
    world = _World(db)
    args = {}
    changes = {}
    grant = world.grant
    if case == "consent":
        world.authority.grant = replace(grant, consent_active=False)
    elif case == "expired":
        world.authority.grant = replace(grant, expires_at=world.now)
    elif case == "scope":
        world.authority.grant = replace(grant, consented_scopes=frozenset({"other.read"}))
    elif case == "workload":
        world.authority.grant = replace(grant, workload_id="foreign-worker")
    elif case == "caller":
        world.authority.grant = replace(grant, caller_id="foreign-caller")
    elif case == "pin":
        world.authority.grant = replace(grant, secret_revision=2)
    elif case == "missing":
        world.authority.grant = None
    elif case == "inactive":
        world.authority.selection = replace(world.selection, active=False)
    elif case == "installation":
        args["installation_id"] = "other-installation"
    elif case == "operation":
        args["operation_id"] = "other-operation"
    elif case == "host":
        args["host_scope"] = replace(world.host, namespace=HostNamespace("other-host"))
    elif case == "external_tenant":
        args["host_scope"] = replace(world.host, tenant_id="other-tenant")
    elif case == "s2s_revoked":
        changes["authenticator"] = WorkloadAuthenticator((replace(world.record, revoked=True),))
    elif case == "disabled":
        changes["enabled"] = False
    elif case == "production_runtime":
        changes["runtime_environment"] = "production"
    elif case == "staging_runtime":
        changes["runtime_environment"] = "staging"
    with pytest.raises(ErpCredentialError), world.prepare(world.gateway(**changes), **args):
        pytest.fail("denied credential escaped")
    assert world.access.calls == []


@pytest.mark.parametrize(
    "addresses",
    [
        ("127.0.0.1",), ("10.1.2.3",), ("169.254.169.254",), ("100.64.0.1",),
        ("::1",), ("fc00::1",), ("::ffff:127.0.0.1",),
        ("93.184.216.34", "192.168.1.1"), (),
    ],
)
def test_real_egress_policy_rejects_ssrf_without_reading_secret(db, addresses):
    world = _World(db)
    world.dns.result = addresses
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("denied credential escaped")
    assert world.access.calls == []


@pytest.mark.parametrize("case", ["consent", "revoked_egress", "dns_drift", "secret_rotation"])
def test_revalidate_after_secret_or_dns_operation(db, case):
    world = _World(db)
    if case == "consent":
        world.access.callback = lambda: setattr(
            world.authority, "grant", replace(world.grant, consent_active=False),
        )
    elif case == "revoked_egress":
        world.access.callback = world.revoke_egress
    elif case == "dns_drift":
        world.dns.next_result = ("8.8.8.8",)
    else:
        def rotate():
            with db() as uow:
                uow.secret_bindings.put(
                    replace(world.secret, revision=2, canonical_version="v2", cloud_version="2"),
                    expected_revision=1,
                )
                uow.commit()
        world.access.callback = rotate
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("changed credential escaped")
    assert len(world.access.calls) == 1


@pytest.mark.parametrize("method", [ErpCredentialMethod.OAUTH2, ErpCredentialMethod.JWT])
@pytest.mark.parametrize("case", ["issuer", "audience", "extra_scope", "missing_scope", "expiry"])
def test_token_verified_claims_are_checked_against_current_consent(db, method, case):
    world = _World(db, method)
    change = {
        "issuer": {"issuer": "other"},
        "audience": {"audience": "other"},
        "extra_scope": {"scopes": frozenset({"orders.read", "orders.write"})},
        "missing_scope": {"scopes": frozenset({"other.read"})},
        "expiry": {"expires_at": world.now},
    }[case]
    world.verifier.proof = replace(world.verifier.proof, **change)
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("invalid proof escaped")


@pytest.mark.parametrize("case", ["no_oauth_verifier", "no_jwt_verifier", "jwt_signature",
                                 "api_header_injection", "mtls_server_only", "mtls_expired"])
def test_credential_material_and_verifiers_fail_closed(db, case):
    method = {
        "no_oauth_verifier": ErpCredentialMethod.OAUTH2,
        "no_jwt_verifier": ErpCredentialMethod.JWT,
        "jwt_signature": ErpCredentialMethod.JWT,
        "api_header_injection": ErpCredentialMethod.API_KEY,
        "mtls_server_only": ErpCredentialMethod.MTLS,
        "mtls_expired": ErpCredentialMethod.MTLS,
    }[case]
    world = _World(db, method)
    changes = {}
    if case == "no_oauth_verifier":
        changes["oauth2"] = None
    elif case == "no_jwt_verifier":
        changes["jwt"] = None
    elif case == "jwt_signature":
        body = world.material.rsplit(b".", 1)[0] + b".invalid_signature"
        world.access.set_material(world.secret, body)
    elif case == "api_header_injection":
        world.access.set_material(world.secret, b"synthetic\r\nHost: wrong.example")
    elif case == "mtls_server_only":
        world.access.set_material(world.secret, _client_certificate(world.now, client_auth=False))
    else:
        world.access.set_material(world.secret, _client_certificate(world.now, expired=True))
    with pytest.raises(ErpCredentialError), world.prepare(world.gateway(**changes)):
        pytest.fail("invalid credential escaped")


def _admin(world, *, tenant=None, unit=None, role=PortalRole.OWNER, platform=True, mfa=True):
    account = HumanAccount(
        account_id="erp04-admin", email="erp04-admin@example.test",
        password_hash="synthetic-unused-hash", tenant_id=tenant or world.scope.tenant_id,
        role=role, unit_ids=frozenset({unit or world.scope.unit_id}), platform_admin=platform,
    )
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((account,)),
        sessions=InMemoryWebSessionRepository(), password_hasher=ScryptPasswordHasher(),
    )
    session = identity.issue_session(account, now=world.now)
    actor = identity.authenticate_session(session_token=session.session_token, now=world.now)
    store = InMemoryHumanMfaStore()
    if mfa:
        # Existing MFA authority is exercised; OTP ceremony is covered by its own suite.
        store.record_step_up(actor.session_id, account.account_id, world.now)
    service = HumanMfaService(store=store, encryption_key=bytes(range(32)))
    admin = ErpCredentialAdministration(
        runtime=world.runtime, grants=world.authority, unit_of_work_factory=world.db,
        identity=identity, mfa=service, runtime_environment="test",
        enabled=True, clock=lambda: world.now,
    )
    return admin, dict(
        session_token=session.session_token, csrf_token=session.csrf_token, scope=world.scope,
        installation_id=world.binding.installation_id, operation_id=OPERATION,
        expected_revision=1,
    )


@pytest.mark.parametrize("case", ["csrf", "tenant", "unit", "role", "platform", "mfa"])
def test_rotation_requires_real_session_rbac_csrf_and_mfa(db, case):
    world = _World(db)
    change = {
        "csrf": {}, "tenant": {"tenant": "other-tenant"}, "unit": {"unit": "other-unit"},
        "role": {"role": PortalRole.AUDITOR}, "platform": {"platform": False},
        "mfa": {"mfa": False},
    }[case]
    admin, args = _admin(world, **change)
    if case == "csrf":
        args["csrf_token"] = "wrong"
    with pytest.raises(ErpCredentialError):
        admin.change(**args)
    with db() as uow:
        assert uow.secret_bindings.get(world.reference.reference_id) == world.secret


def _rotation_lifecycle(database):
    world = _World(database)
    admin, args = _admin(world)
    target = replace(world.secret, revision=2, canonical_version="v2", cloud_version="2")
    admin.change(**args, replacement=target)
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("old grant must not read rotated material")
    with pytest.raises(ErpCredentialError):
        admin.change(**args, replacement=target)
    world.authority.grant = replace(
        world.grant, secret_revision=2, canonical_version="v2", consent_revision=2,
    )
    world.access.set_material(target, b"synthetic-rotated-key")
    with world.prepare() as prepared:
        assert prepared.header() == ("X-API-Key", b"synthetic-rotated-key")
    args["expected_revision"] = 2
    admin.change(**args)
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("revoked credential must not escape")
    with database() as uow:
        binding = uow.secret_bindings.get(world.reference.reference_id)
        assert binding is not None and binding.state == "revoked" and binding.revision == 3
        events = uow.control_plane.list_audit(world.scope.tenant_id)
        matching = [event for event in events if event.target_id == world.reference.reference_id]
        assert len(matching) == 2
    assert world.access.calls == [target.version_name]


def test_rotation_and_revocation_durable_sqlite(db):
    _rotation_lifecycle(db)


def test_rotation_and_revocation_durable_postgres():
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    # Same isolated disposable test schema pattern as vault scope certification.
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")
    database = PostgresFiscalDatabase(dsn)
    database.initialize()
    try:
        _rotation_lifecycle(database)
    finally:
        database.close()


def _sdk_credential_journey(database):
    """An SDK upgrade cannot inherit the prior version's vault or egress grant."""
    world = _World(database, tenant_id=f"sdk-credentials-{uuid4().hex}")
    descriptor = world.runtime.resolve_facts(
        world.scope, world.binding.installation_id, OPERATION,
    ).descriptor
    pins = {"erp-facts-v1": hashlib.sha256(
        (CONTRACT / "schemas/erp-facts.schema.json").read_bytes(),
    ).hexdigest()}

    def candidate(version):
        return build_sandbox_candidate(
            provider=world.binding.provider, product=world.binding.product,
            product_version=version, revision="1.0.0",
            configuration_profile=descriptor.configuration_profile,
            source_reference=descriptor.source_reference, source_sha256=descriptor.source_sha256,
            approved_source_contracts=pins, operations=descriptor.operations,
        )

    old, new = candidate("1.0"), candidate("2.0")
    assert compare_connector_versions(old.descriptor, new.descriptor).compatible
    registry = ErpConnectorRegistry(
        [(old.manifest, old.sha256), (new.manifest, new.sha256)],
        approved_source_contracts=pins,
    )
    world.authority.selection = replace(world.selection, manifest_sha256=old.sha256)
    world.authority.grant = replace(world.grant, selection=world.authority.selection)
    world.runtime = ErpConnectorRuntime(registry, world.authority, sandbox_enabled=True)
    with world.prepare() as prepared:
        assert prepared.header() == ("X-API-Key", API_KEY)
    assert world.access.calls == [world.secret.version_name]

    # An explicit configuration upgrade does not authorize use of old secrets.
    updated = replace(world.binding, product_version="2.0")
    selected = replace(
        world.authority.selection, binding=updated, manifest_sha256=new.sha256,
        configuration_revision=2,
    )
    world.authority.selection = selected
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("old credential grant must not authorize upgraded selection")
    world.authority.grant = replace(
        world.authority.grant, selection=selected, consent_revision=2,
    )
    reference = credential_reference(updated, world.method)
    destination = credential_destination_id(updated, world.method, OPERATION)
    assert reference != world.reference and destination != world.destination
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("version two has no approved secret binding")
    assert world.access.calls == [world.secret.version_name]

    # Simulate explicit trusted provisioning, using exactly the existing stores.
    secret = replace(
        world.secret, reference_id=reference.reference_id, provider_id=reference.provider_id,
        canonical_version="sdk-v2", cloud_version="2",
    )
    with database() as uow:
        uow.control_plane.add_secret_reference(reference)
        uow.secret_bindings.put(secret, expected_revision=0)
        uow.commercial.put_webhook_destination(WebhookDestinationConfig(
            destination, world.scope.tenant_id, world.scope.unit_id,
            world.scope.environment, URL,
        ))
        version = uow.commercial.advance_configuration_version(
            world.scope, "webhooks", destination, 0,
        )
        uow.commercial.record_webhook_approval(
            world.scope, destination, status="approved", version=version,
            expires_at=(world.now + timedelta(hours=1)).isoformat(),
            url_sha256=hashlib.sha256(URL.encode()).hexdigest(),
            requested_by="synthetic-requester", approved_by="synthetic-reviewer",
        )
        uow.commit()
    world.authority.grant = replace(world.authority.grant, canonical_version="sdk-v2")
    world.access.set_material(secret, b"sdk-version-two-synthetic")
    resolved = world.runtime.resolve_facts(world.scope, updated.installation_id, OPERATION)
    fixture = json.loads((CONTRACT / "examples/mapping-fixtures.json").read_bytes())["cases"][0]
    profile = build_mapping_candidate(
        world.runtime, resolved, mapping_id="sdk-credential-mapping", revision=2,
        record_kind="purchase", rules=fixture["rules"],
    )
    engine = ErpMappingEngine(
        world.runtime, mapping=profile.profile, approved_sha256=profile.sha256,
    )
    source = canonical_erp_json(fixture["source"])
    with world.prepare() as prepared:
        # Synthetic in-process adapter, no outbound request.
        assert prepared.header() == ("X-API-Key", b"sdk-version-two-synthetic")
        mapped = engine.map(
            world.scope, updated.installation_id, OPERATION, source,
            observed_at="2026-12-01T12:05:00Z",
            delivery={"mode": "api", "request_id": "sdk-credential-v2"},
        )
        assert isinstance(mapped, MappedErpFacts)
        assert mapped.envelope.payload()["source"]["product_version"] == "2.0"
        restored = engine.reconstruct_source(
            world.scope, updated.installation_id, OPERATION, mapped,
        )
        assert restored == source
    with pytest.raises(SecretResolutionError):
        prepared.header()
    world.authority.grant = replace(world.authority.grant, consent_active=False)
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("revoked consent must prevent credential preparation")
    assert world.access.calls == [world.secret.version_name, secret.version_name]


def test_sdk_version_upgrade_credential_mapping_sqlite(db):
    _sdk_credential_journey(db)


def test_sdk_version_upgrade_credential_mapping_postgresql():
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    # Use a unique synthetic tenant; no schema reset for this new test.
    database = PostgresFiscalDatabase(dsn)
    database.initialize()
    try:
        _sdk_credential_journey(database)
    finally:
        database.close()


@pytest.mark.parametrize("case", ["foreign_provider", "wrong_method", "wrong_url", "wrong_scope"])
def test_omie_pair_denies_wrong_contract_before_secret_resolution(db, case):
    if case == "foreign_provider":
        world = _World(db)
        world.authority.grant = replace(world.grant, method=ErpCredentialMethod.OMIE_APP_PAIR)
    else:
        world = _World(db, ErpCredentialMethod.OMIE_APP_PAIR)
        changes = {
            "wrong_method": {"method": ErpCredentialMethod.API_KEY},
            "wrong_url": {"destination_url": URL},
            "wrong_scope": {
                "required_scopes": frozenset({"orders.read"}),
                "consented_scopes": frozenset({"orders.read"}),
            },
        }
        world.authority.grant = replace(world.grant, **changes[case])
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("credential escaped provider operation pin")
    assert world.access.calls == []


@pytest.mark.parametrize("material", [
    b'{"app_key":"synthetic","app_secret":"synthetic","extra":"private-marker"}',
    b'{"app_key":"synthetic","app_key":"second","app_secret":"private-marker"}',
    b'{"app_key":"synthetic","app_secret":123}',
    b'{"app_key":"synthetic","app_secret":"private-marker\\n"}',
    b'{"app_key":"synthetic"}',
    b"private-marker",
])
def test_omie_pair_rejects_malformed_vault_material_without_exposing_it(db, material):
    world = _World(db, ErpCredentialMethod.OMIE_APP_PAIR)
    world.access.set_material(world.secret, material)
    with pytest.raises(ErpCredentialError) as error, world.prepare():
        pytest.fail("invalid pair escaped")
    assert "private-marker" not in str(error.value)
    assert "private-marker" not in repr(world.audit.events)


@pytest.mark.parametrize("change", ["consent", "egress", "dns", "rotation"])
def test_omie_pair_rechecks_authorities_after_vault_access(db, change):
    world = _World(db, ErpCredentialMethod.OMIE_APP_PAIR)
    if change == "consent":
        world.access.callback = lambda: setattr(
            world.authority, "grant", replace(world.grant, consent_active=False),
        )
    elif change == "egress":
        world.access.callback = world.revoke_egress
    elif change == "dns":
        world.dns.next_result = ("8.8.8.8",)
    else:
        def rotate():
            with db() as uow:
                uow.secret_bindings.put(
                    replace(world.secret, revision=2, canonical_version="v2", cloud_version="2"),
                    expected_revision=1,
                )
                uow.commit()
        world.access.callback = rotate
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("changed Omie credential escaped")


def test_omie_body_preparation_does_not_accept_other_credential_methods(db):
    world = _World(db)
    with world.prepare() as prepared:
        with pytest.raises(ErpCredentialError), prepared.omie_product_detail_body(71):
            pytest.fail("foreign credential escaped")


def _persist_inventory_installation(
    world, operations=frozenset({"read-product"}), *, ca=None, odoo=None, totvs=None, sap=None
):
    account = HumanAccount(
        account_id="omie-admin", email="omie-admin@example.test",
        password_hash="synthetic-unused-hash", tenant_id=world.scope.tenant_id,
        role=PortalRole.OWNER, unit_ids=frozenset({world.scope.unit_id}), platform_admin=True,
    )
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((account,)),
        sessions=InMemoryWebSessionRepository(), password_hasher=ScryptPasswordHasher(),
    )
    session = identity.issue_session(account, now=world.now)
    actor = identity.authenticate_session(session_token=session.session_token, now=world.now)
    store = InMemoryHumanMfaStore()
    store.record_step_up(actor.session_id, account.account_id, world.now)
    factory = ContaAzulInstallation if ca else OmieSandboxInstallationAuthority
    if odoo:
        factory = od.Installation
    if totvs:
        factory = totvs[0]
    if sap:
        factory = sap[0]
    authority = factory(
        world.db, world.host, identity, HumanMfaService(
            store=store, encryption_key=bytes(range(32)),
        ), runtime_environment="test", enabled=True, clock=lambda: world.now,
    )
    args = dict(
        binding=world.binding, active=True, expected_revision=0,
        session_token=session.session_token, csrf_token=session.csrf_token,
        workload_id=world.grant.workload_id, caller_id=world.grant.caller_id,
        valid_from=world.now - timedelta(minutes=1),
        expires_at=world.now + timedelta(hours=1),
        secret_revision=1, canonical_version="v1", operations=operations,
    )
    if ca:
        args.pop("operations")
        args.update(ca)
    if odoo:
        args.update(odoo)
    if totvs:
        args.pop("operations")
        args.update(totvs[1])
    if sap:
        args = {k: args[k] for k in (
            "binding", "active", "expected_revision", "session_token", "csrf_token"
        )}
        args.update(sap[1])
    selected = authority.configure(**args)
    registry = sandbox_registry() if ca else omie_sandbox_registry()
    if odoo:
        registry = od.sandbox_registry()
    if totvs or sap:
        registry = factory.registry()
    world.runtime = ErpConnectorRuntime(registry, authority, sandbox_enabled=True)
    world.authority = authority
    return authority, selected, args


def test_omie_persisted_installation_is_same_authority_for_grant_and_selection(db):
    world = _World(db, ErpCredentialMethod.OMIE_APP_PAIR)
    authority, selected, args = _persist_inventory_installation(world)
    assert authority.resolve_active(world.scope) == selected
    grant = authority.current(selected, "read-product")
    assert grant is not None and grant.secret_revision == 1
    with world.prepare() as prepared:
        assert prepared.selection == selected
        assert prepared.secret_revision == 1
        prepared.assert_current()
    with pytest.raises(OmieReviewRequired):
        authority.configure(**args)
    with pytest.raises(OmieReviewRequired):
        authority.configure(**{**args, "expected_revision": 1, "csrf_token": "invalid"})
    paused = authority.configure(**{**args, "expected_revision": 1, "active": False})
    assert paused.configuration_revision == 2
    assert authority.current(selected, "read-product") is None
    assert authority.resolve_active(world.scope) is None
    with pytest.raises(ErpCredentialError), world.prepare():
        pytest.fail("paused installation credential escaped")


def test_omie_prepared_context_rejects_revocation_before_dispatch(db):
    world = _World(db, ErpCredentialMethod.OMIE_APP_PAIR)
    authority, selected, args = _persist_inventory_installation(world)
    with world.prepare() as prepared:
        assert prepared.selection == selected
        authority.configure(**{**args, "expected_revision": 1, "active": False})
        with pytest.raises(ErpCredentialError):
            prepared.assert_current()


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
@pytest.mark.parametrize("scenario", ["replay", "missing-proof", "pause", "425"])
def test_authenticated_omie_catalogue_durable_journey(db, backend, scenario):
    database = db
    if backend == "postgres":
        dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
        if not dsn:
            pytest.skip("real PostgreSQL CI DSN is required")
        database = PostgresFiscalDatabase(dsn)
        database.initialize()
    try:
        world = _World(
            database, ErpCredentialMethod.OMIE_APP_PAIR, tenant_id=f"omie-{uuid4().hex}",
        )
        authority, selected, args = _persist_inventory_installation(world)
        proof = OmieIdentityProof(
            world.binding.external_account_id, world.binding.external_company_id,
            world.binding.external_branch_id, selected.configuration_revision, 1, "v1",
        )

        class Proof:
            def current(self, selection, now):
                if scenario == "missing-proof" or selection != selected:
                    return None
                return proof

        security = WebhookSecurity(
            key_resolver=InMemoryWebhookKeyRing(
                active_key_id="test-key", keys={"test-key": b"o" * 32},
            ), signing_key_id="test-key",
        )

        class Security:
            def verification_security(self, resolved):
                return security if resolved.selection == selected else None

        page = {"pagina": 1, "total_de_paginas": 1, "registros": 1,
                "total_de_registros": 1, "produto_servico_cadastro": [
                    {"codigo_produto": 71},
                ]}
        product = {"codigo_produto": 71, "codigo": "SKU-71", "descricao": "Synthetic",
                   "unidade": "UN", "inativo": "N"}
        payloads = iter([page, product])
        connection = Mock()
        response = connection.getresponse.return_value
        response.status = 425 if scenario == "425" else 200

        def read(_maximum):
            result = next(payloads)
            if scenario == "pause":
                authority.configure(**{**args, "expected_revision": 1, "active": False})
            return canonical_erp_json(result)

        response.read.side_effect = read
        factory = Mock(return_value=connection)
        tick = [100.0]
        budget = OmieSandboxReadBudget(clock=lambda: tick[0])
        ingress = ErpDurableIngress(
            world.runtime, database, Security(),
            limiter=FixedWindowRateLimiter(max_requests=100, window_seconds=60),
        )

        def pull():
            return OmieSandboxPull(
                world.runtime, ingress, OmieAuthenticatedCatalogue(
                    world.runtime, world.gateway(), Proof(), budget, world.caller,
                    world.host, lambda: world.now, connection_factory=factory,
                    runtime_environment="test", enabled=True,
                ), database, security, lambda: world.now,
                limit=1, enabled=True, runtime_environment="test",
            )

        job = (world.scope, world.binding.installation_id, "catalogue")
        if scenario != "replay":
            with pytest.raises((
                OmieReviewRequired, ErpRegistryError, ErpCredentialError, OmieDispatchError,
            )):
                pull().pull_next(*job, 0, now=world.now)
            assert connection.request.call_count == (0 if scenario == "missing-proof" else 1)
            if scenario == "425":
                with pytest.raises(OmieDispatchError):
                    pull().pull_next(*job, 0, now=world.now)
                assert connection.request.call_count == 1
            return

        resolved = world.runtime.resolve_facts(
            world.scope, world.binding.installation_id, "read-product",
        )
        request = ingress.next_page_request(
            world.scope, world.binding.installation_id, "read-product", "catalogue", 0,
        )
        assert request is not None
        transport = pull().transport(resolved)
        assert transport is not None
        captured, _ = transport.fetch(request)
        with pytest.raises(ErpIngressError, match="no matching committed checkpoint"):
            ingress.assert_committed_packet(
                world.scope, world.binding.installation_id, "read-product", request,
                captured, expected_resolution=resolved,
            )
        assert connection.request.call_count == 2
        for call in connection.request.call_args_list:
            assert call.args == ("POST", "/api/v1/geral/produtos/")
            assert "Authorization" not in call.kwargs["headers"]
            assert json.loads(call.kwargs["body"])["app_key"] == "synthetic-omie-key"
        for call in factory.call_args_list:
            assert call.args[0].address == "93.184.216.34"
            assert call.args[0].hostname == "app.omie.com.br"
        world.now += timedelta(seconds=1)
        receipt = pull().pull_next(*job, 0, now=world.now)
        assert receipt is not None and receipt.next_cursor is None
        assert ingress.assert_committed_packet(
            world.scope, world.binding.installation_id, "read-product", request,
            captured, expected_resolution=resolved,
        ) is None
        changed = json.loads(captured)
        changed["records"] = []
        with pytest.raises(ErpIngressError, match="no matching committed checkpoint"):
            ingress.assert_committed_packet(
                world.scope, world.binding.installation_id, "read-product", request,
                canonical_erp_json(changed), expected_resolution=resolved,
            )
        replay = pull().pull_next(*job, 0, now=world.now)
        assert replay is not None and replay.replay
        assert replay.checkpoint_id == receipt.checkpoint_id
        assert connection.request.call_count == 2
        world.now += timedelta(seconds=61)
        tick[0] += 61
        payloads = iter([page, product])
        repeated = pull().pull_next(
            world.scope, world.binding.installation_id, "catalogue-rescan", 0,
            now=world.now,
        )
        assert repeated is not None and repeated.records[0].semantic_replay
        assert repeated.records[0].outbox_entry_id == receipt.records[0].outbox_entry_id
        assert connection.request.call_count == 4
    finally:
        if backend == "postgres":
            database.close()


@pytest.mark.parametrize("status,delay", [(425, 1800), (429, 60), (204, None), (406, None)])
def test_omie_budget_respects_provider_cooldown_and_addon_denial(status, delay):
    tick = [100.0]
    budget = OmieSandboxReadBudget(clock=lambda: tick[0])
    body = detail_request(71, app_key="synthetic-app", app_secret="synthetic-material")
    other = detail_request(72, app_key="synthetic-app", app_secret="synthetic-material")
    fail = Mock(side_effect=OmieDispatchError(status))
    with pytest.raises(OmieDispatchError):
        budget.run(body, fail)
    send = Mock(return_value=b"{}")
    with pytest.raises(OmieDispatchError):
        budget.run(other, send)
    assert send.call_count == 0
    tick[0] += delay if delay is not None else 90_000
    if delay is None:
        with pytest.raises(OmieDispatchError):
            budget.run(other, send)
        assert send.call_count == 0
    else:
        assert budget.run(other, send) == b"{}"
        assert send.call_count == 1


def test_omie_budget_shared_app_and_duplicate_reads():
    tick = [100.0]
    budget = OmieSandboxReadBudget(max_per_minute=2, max_per_day=3, clock=lambda: tick[0])
    send = Mock(return_value=b"{}")

    def body(identifier, key="synthetic-app"):
        return detail_request(identifier, app_key=key, app_secret="synthetic-material")

    budget.run(body(71), send)
    with pytest.raises(OmieDispatchError):
        budget.run(body(71), send)
    budget.run(body(72), send)
    with pytest.raises(OmieDispatchError):
        budget.run(body(73), send)
    budget.run(body(71, "other-app"), send)
    tick[0] += 60
    budget.run(body(71), send)
    with pytest.raises(OmieDispatchError):
        budget.run(body(72), send)
    assert send.call_count == 4


@pytest.mark.parametrize("operation", ["read-company", "read-partner", "read-sale", "read-payment"])
def test_omie_complementary_grant_fixed_destination_and_body(db, operation):
    world = _World(db, ErpCredentialMethod.OMIE_APP_PAIR)
    authority, selected, _ = _persist_inventory_installation(world, frozenset({operation}))
    contract = read_contract(operation)
    assert contract is not None
    url, scope, call, field = contract
    grant = authority.current(selected, operation)
    assert grant is not None and grant.destination_url == url
    assert grant.required_scopes == frozenset({scope})
    assert authority.current(selected, "read-product") is None
    destination = credential_destination_id(world.binding, world.method, operation)
    with db() as uow:
        uow.commercial.put_webhook_destination(WebhookDestinationConfig(
            destination, world.scope.tenant_id, world.scope.unit_id, world.scope.environment, url,
        ))
        version = uow.commercial.advance_configuration_version(
            world.scope, "webhooks", destination, 0,
        )
        uow.commercial.record_webhook_approval(
            world.scope, destination, status="approved", version=version,
            expires_at=(world.now + timedelta(hours=1)).isoformat(),
            url_sha256=hashlib.sha256(url.encode()).hexdigest(),
            requested_by="synthetic-requester", approved_by="synthetic-reviewer",
        )
        uow.commit()
    with world.prepare(operation_id=operation) as prepared:
        with pytest.raises(ErpCredentialError), prepared.omie_product_detail_body(71):
            pytest.fail("foreign product read escaped")
        if operation == "read-payment":
            with prepared.omie_receipt_page_body(world.now.date(), world.now.date(), 0, 10) as body:
                wire = json.loads(body.reveal())
                assert wire["call"] == call and wire["param"][0]["ultimo_codigo_baixa"] == 0
        else:
            with prepared.omie_record_body(operation, 71) as body:
                wire = json.loads(body.reveal())
                assert wire["call"] == call and wire["param"] == [{field: 71}]
        prepared.assert_current()


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
@pytest.mark.parametrize(("kind", "identifier", "scan"), [
    ("company", 8, "detail"), ("partner", 41, "detail"), ("sale", 91, "detail"),
    ("payment", 101, "detail"), ("partner", 41, "changes"), ("sale", 91, "changes"),
    ("partner", 41, "drift"), ("sale", 91, "drift"),
    ("partner", 41, "reconcile"), ("sale", 91, "reconcile"),
])
def test_omie_complementary_authenticated_durable_journey(db, backend, kind, identifier, scan):
    database = db
    if backend == "postgres":
        dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
        if not dsn:
            pytest.skip("real PostgreSQL CI DSN is required")
        database = PostgresFiscalDatabase(dsn)
        database.initialize()
    try:
        world = _World(
            database, ErpCredentialMethod.OMIE_APP_PAIR, tenant_id=f"omie-{uuid4().hex}",
        )
        operation = f"read-{kind}"
        authority, selected, args = _persist_inventory_installation(world, frozenset({operation}))
        contract = read_contract(operation)
        assert contract is not None
        url, _, call_name, field = contract
        destination = credential_destination_id(world.binding, world.method, operation)
        with database() as uow:
            uow.commercial.put_webhook_destination(WebhookDestinationConfig(
                destination, world.scope.tenant_id, world.scope.unit_id,
                world.scope.environment, url,
            ))
            version = uow.commercial.advance_configuration_version(
                world.scope, "webhooks", destination, 0,
            )
            uow.commercial.record_webhook_approval(
                world.scope, destination, status="approved", version=version,
                expires_at=(world.now + timedelta(hours=1)).isoformat(),
                url_sha256=hashlib.sha256(url.encode()).hexdigest(),
                requested_by="synthetic-requester", approved_by="synthetic-reviewer",
            )
            uow.commit()
        proof = OmieIdentityProof(
            world.binding.external_account_id, world.binding.external_company_id,
            world.binding.external_branch_id, selected.configuration_revision, 1, "v1",
        )

        class Identity:
            def current(self, selection, now):
                return proof if selection == selected else None

        class Evidence:
            def current(self, resolved, fact_kind, raw, now):
                assert resolved.selection == selected and fact_kind == kind
                return OmieFactProof(
                    world.binding.identity_material, hashlib.sha256(raw).hexdigest(),
                    role="customer", brl_confirmed=True, receivable_id=201, order_id=91,
                    payment_method="verified-bank-receipt", received_at=world.now,
                )

        security = WebhookSecurity(
            key_resolver=InMemoryWebhookKeyRing(
                active_key_id="test-key", keys={"test-key": b"o" * 32},
            ), signing_key_id="test-key",
        )

        class Security:
            def verification_security(self, resolved):
                return security if resolved.selection == selected else None

        value = json.loads((CONTRACT / "examples/omie-v1-fixtures.json").read_text())[kind]
        stream = f"detail-{identifier}-scan"
        if kind == "sale":
            value["pedido_venda_produto"]["infoCadastro"]["dFat"] = (
                world.now.strftime("%d/%m/%Y")
            )
        if kind == "payment":
            value["data_baixa"] = world.now.strftime("%d/%m/%Y")
            stream = f"receipts-{world.now:%Y%m%d}-{world.now:%Y%m%d}-scan"
            payloads = [
                {
                    "success": True, "dados": [value], "quantidade": 1,
                    "valor_total": 20, "proximo_codigo_baixa": identifier,
                },
                {
                    "success": True, "dados": [{**value, "codigo_baixa": identifier + 1}],
                    "quantidade": 1, "valor_total": 20, "proximo_codigo_baixa": 0,
                },
            ]
        elif scan != "detail":
            day = world.now - timedelta(days=1)
            stream = f"changes-{day:%Y%m%d}-{day:%Y%m%d}-scan"
            stamp = day.strftime("%d/%m/%Y")
            if kind == "sale":
                row = value["pedido_venda_produto"]
                row["infoCadastro"].update({"dInc": stamp, "dAlt": stamp, "dFat": stamp})
            else:
                row = value
                row["info"] = {"dInc": stamp, "dAlt": stamp}
            second_value = json.loads(json.dumps(value))
            second_row = (
                second_value["pedido_venda_produto"] if kind == "sale" else second_value
            )
            if scan in {"changes", "reconcile"}:
                if kind == "sale":
                    second_row["cabecalho"]["codigo_pedido"] = identifier + 1
                else:
                    second_row["codigo_cliente_omie"] = identifier + 1
            list_field = "pedido_venda_produto" if kind == "sale" else "clientes_cadastro"
            payloads = [
                {"pagina": 1, "registros": 1, "total_de_paginas": 2,
                 "total_de_registros": 2, list_field: [row]},
                value,
                {"pagina": 2, "registros": 1, "total_de_paginas": 2,
                 "total_de_registros": 2, list_field: [second_row]},
                second_value,
            ]
        else:
            payloads = [value]
        connection = Mock()
        response = connection.getresponse.return_value
        response.status = 200
        response.read.side_effect = [
            json.dumps(item, separators=(",", ":")).encode() for item in payloads
        ]
        factory = Mock(return_value=connection)
        tick = [100.0]
        budget = OmieSandboxReadBudget(clock=lambda: tick[0])
        ingress = ErpDurableIngress(
            world.runtime, database, Security(),
            limiter=FixedWindowRateLimiter(max_requests=100, window_seconds=60),
        )

        def pull(evidence):
            return OmieSandboxPull(
                world.runtime, ingress, OmieAuthenticatedCatalogue(
                    world.runtime, world.gateway(), Identity(), budget, world.caller,
                    world.host, lambda: world.now, connection_factory=factory,
                    runtime_environment="test", enabled=True,
                ), database, security, lambda: world.now,
                limit=1, enabled=True, runtime_environment="test", evidence=evidence,
            )

        job = (world.scope, world.binding.installation_id, stream)
        if kind != "company":
            with pytest.raises(OmieReviewRequired):
                pull(None).pull_next(*job, 0, now=world.now, operation_id=operation)
            assert connection.request.call_count == 0
        first = pull(Evidence()).pull_next(*job, 0, now=world.now, operation_id=operation)
        assert first is not None and len(first.records) == 1
        replay = pull(Evidence()).pull_next(*job, 0, now=world.now, operation_id=operation)
        assert replay is not None and replay.replay and replay.checkpoint_id == first.checkpoint_id
        assert connection.request.call_count == (1 if scan == "detail" else 2)
        wire = json.loads(connection.request.call_args.kwargs["body"])
        assert wire["call"] == call_name and "Authorization" not in (
            connection.request.call_args.kwargs["headers"]
        )
        assert connection.request.call_args.args == ("POST", url.removeprefix(
            "https://app.omie.com.br",
        ))
        if kind == "payment":
            assert wire["param"][0]["ultimo_codigo_baixa"] == 0
            assert first.next_cursor == "omie-receipts-v1:101"
            second = pull(Evidence()).pull_next(*job, 1, now=world.now, operation_id=operation)
            assert second is not None and second.next_cursor is None
            assert second.records[0].outbox_entry_id != first.records[0].outbox_entry_id
            assert connection.request.call_count == 2
            assert json.loads(connection.request.call_args.kwargs["body"])["param"][0][
                "ultimo_codigo_baixa"
            ] == identifier
        elif scan != "detail":
            assert wire["param"] == [{field: identifier}]
            assert first.next_cursor == f"omie-changes-v1:1:2:2:{identifier}"
            listing = json.loads(connection.request.call_args_list[0].kwargs["body"])
            assert listing["call"] == ("ListarPedidos" if kind == "sale" else "ListarClientes")
            assert listing["param"][0]["filtrar_por_data_de"] == stamp
            assert listing["param"][0]["filtrar_por_data_ate"] == stamp
            if scan == "drift":
                with pytest.raises(OmieReviewRequired, match="scan drift"):
                    pull(Evidence()).pull_next(*job, 1, now=world.now, operation_id=operation)
                with pytest.raises(ErpIngressError):
                    ingress.next_page_request(
                        world.scope, world.binding.installation_id, operation, stream, 2,
                    )
                assert connection.request.call_count == 3
            else:
                second = pull(Evidence()).pull_next(
                    *job, 1, now=world.now, operation_id=operation,
                )
                assert second is not None and second.next_cursor is None
                assert second.records[0].outbox_entry_id != first.records[0].outbox_entry_id
                assert connection.request.call_count == 4
                if scan == "reconcile":
                    rescan = stream + "-again"
                    with pytest.raises(OmieReviewRequired):
                        pull(Evidence()).reconcile_change_window(
                            world.scope, world.binding.installation_id, operation, stream, rescan,
                        )
                    world.now += timedelta(seconds=61)
                    tick[0] += 61
                    response.read.side_effect = [
                        json.dumps(item, separators=(",", ":")).encode() for item in payloads
                    ]
                    for seq in (0, 1):
                        assert pull(Evidence()).pull_next(
                            world.scope, world.binding.installation_id, rescan, seq,
                            now=world.now, operation_id=operation,
                        ) is not None
                    compared = pull(Evidence()).reconcile_change_window(
                        world.scope, world.binding.installation_id, operation, stream, rescan,
                    )
                    assert compared.matching and compared.unchanged_count == 2
                    assert connection.request.call_count == 8
                    third = stream + "-different"
                    world.now += timedelta(seconds=61)
                    tick[0] += 61
                    if kind == "sale":
                        second_row["cabecalho"]["codigo_pedido"] = identifier + 2
                    else:
                        second_row["codigo_cliente_omie"] = identifier + 2
                    response.read.side_effect = [
                        json.dumps(item, separators=(",", ":")).encode() for item in payloads
                    ]
                    for seq in (0, 1):
                        assert pull(Evidence()).pull_next(
                            world.scope, world.binding.installation_id, third, seq,
                            now=world.now, operation_id=operation,
                        ) is not None
                    compared = pull(Evidence()).reconcile_change_window(
                        world.scope, world.binding.installation_id, operation, stream, third,
                    )
                    assert not compared.matching and compared.unchanged_count == 1
                    assert compared.absent == (str(identifier + 1),)
                    assert compared.appeared == (str(identifier + 2),)
                    assert not compared.changed
                    assert connection.request.call_count == 12
        else:
            assert wire["param"] == [{field: identifier}]
            assert first.next_cursor is None
        authority.configure(**{**args, "expected_revision": 1, "active": False})
        count = connection.request.call_count
        with pytest.raises((ErpRegistryError, ErpCredentialError, OmieReviewRequired)):
            pull(Evidence()).pull_next(*job, 0, now=world.now, operation_id=operation)
        assert connection.request.call_count == count
    finally:
        if backend == "postgres":
            database.close()


@pytest.fixture(params=["sqlite", "postgres"])
def ca_storage(request, db):
    if request.param == "sqlite":
        yield db
        return
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL CI DSN is required")
    database = PostgresFiscalDatabase(dsn)
    database.initialize()
    try:
        yield database
    finally:
        database.close()


@pytest.mark.parametrize("mode", ["ok", "wrong-scope", "wrong-account", "timeout", "denied",
                                  "expired", "revoke", "ambiguous", "rate", "changed"])
def test_contaazul_governed_inventory(ca_storage, mode):
    db = ca_storage
    pid = "c6fa0770-6e83-41a4-a4c3-8a0d23fa6069"
    world = _World(db, ErpCredentialMethod.OAUTH2, ca_product=pid, tenant_id=f"ca-{uuid4().hex}")
    world.verifier.proof = replace(world.verifier.proof, scopes=SCOPES)
    product = {"id": pid, "codigo_sku": "CA1", "nome": "Antes", "status": "ATIVO",
               "fiscal": {"unidade_medida": {"descricao": "UN"}}}
    before = hashlib.sha256(canonical_erp_json(product)).hexdigest()
    body = canonical_erp_json({"nome": "Depois"})
    approval = (before, hashlib.sha256(body).hexdigest())
    authority, selected, args = _persist_inventory_installation(world, ca={
        "resource_id": pid, "issuer": "synthetic-issuer", "audience": "synthetic-audience",
        "rename": None if mode == "denied" else approval,
    })
    capture = Capture(selected, pid, world.now, world.now, world.now.strftime("%Y-%m"), "ca-1")

    class Inventory:
        calls = 0

        def account(self):
            b = selected.binding
            return ("wrong" if mode == "wrong-account" else b.external_account_id,
                    b.external_company_id, b.external_branch_id)

        def get(self, url):
            assert url == world.url
            return (429 if mode == "rate" else 200), canonical_erp_json(product)

        def patch(self, url, payload):
            assert url == world.url and payload == body
            self.calls += 1
            if mode != "ambiguous":
                product["nome"] = "Depois"
            if mode in {"ambiguous", "timeout"}:
                raise TimeoutError
            return 204, b""

    provider = Inventory()
    if mode == "wrong-scope":
        world.verifier.proof = replace(world.verifier.proof, scopes=frozenset({"openid"}))
    if mode == "expired":
        world.now += timedelta(hours=2)
    if mode in {"wrong-scope", "expired"}:
        with pytest.raises(ErpCredentialError), world.prepare():
            pytest.fail("credential unexpectedly issued")
        return
    with world.prepare() as credential:
        if mode == "revoke":
            authority.configure(**{**args, "active": False, "expected_revision": 1})
            with pytest.raises(ErpCredentialError):
                read(capture, credential, provider)
            return
        if mode == "changed":
            product["nome"] = "Outro"
        if mode in {"wrong-account", "rate", "denied", "ambiguous", "changed"}:
            for _ in range(2):
                with pytest.raises(ReviewRequired):
                    rename_in_sandbox(capture, credential, provider, authority,
                                      before_sha256=before, name="Depois")
            assert provider.calls == int(mode == "ambiguous")
            return
        for _ in range(2):
            rename_in_sandbox(capture, credential, provider, authority,
                              before_sha256=before, name="Depois")
        assert provider.calls == 1
        security = WebhookSecurity(
            key_resolver=InMemoryWebhookKeyRing(
                active_key_id="test-key", keys={"test-key": b"s" * 32},
            ), signing_key_id="test-key",
        )

        class Signature:
            def verification_security(self, resolved):
                return security if resolved.selection == selected else None

        ingress = SandboxIngress(world.runtime, ErpDurableIngress(
            world.runtime, db, Signature(),
            limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
        ), security)
        first = collect(capture, credential, provider, ingress)
        replay = collect(capture, credential, provider, ingress)
        assert replay.delivery_replay and first.outbox_entry_id == replay.outbox_entry_id


@pytest.mark.parametrize("mode", ["normal", "expiry", "revoke", "scope", "rotation", "vault"])
def test_ca_oauth_single_use_and_refresh(ca_storage, mode):
    db = ca_storage
    pid = str(uuid4())
    world = _World(db, ErpCredentialMethod.OAUTH2, ca_product=pid, tenant_id=f"ca-{uuid4().hex}")
    authority, selected, args = _persist_inventory_installation(world, ca={
        "resource_id": pid, "issuer": "synthetic-issuer", "audience": "synthetic-audience",
    })
    stored = []
    attempts = []

    def rotate(selection, pair, revision):
        assert selection == selected and revision == 1
        assert "SYNTHETIC" not in repr(pair)
        stored.append(pair)
        return mode != "vault"

    def post(url, basic, body):
        assert url == TOKEN_URL
        assert basic == b"Basic " + base64.b64encode(b"synthetic-audience:synthetic-secret")
        fields = parse_qs(body.decode())
        attempts.append(fields["grant_type"][0])
        if mode == "revoke":
            authority.configure(**{**args, "expected_revision": 1, "active": False})
        return 200, canonical_erp_json({
            "access_token": "SYNTHETIC-ACCESS", "token_type": "Bearer", "expires_in": 3600,
            "refresh_token": "SYNTHETIC-" + str(1 if mode == "rotation" else len(attempts)),
            "scope": "openid" if mode == "scope" else " ".join(sorted(SCOPES)),
        })

    flow = SandboxOAuth(
        authority, client_id="synthetic-audience", redirect="https://callback.example.test/ca",
        transport=post, verify_and_rotate=rotate,
    )
    url = flow.begin(selected)
    state = parse_qs(url.split("?")[1])["state"][0]
    kwargs = {"state": state, "code": "test-only", "secret": "synthetic-secret"}
    if mode == "expiry":
        world.now += timedelta(minutes=6)
    if mode in {"expiry", "scope", "revoke", "vault"}:
        with pytest.raises(ReviewRequired):
            flow.exchange(selected, **kwargs)
        assert len(attempts) == int(mode != "expiry")
        assert len(stored) == int(mode == "vault")
        return
    flow.exchange(selected, **kwargs)
    with pytest.raises(ReviewRequired):
        flow.exchange(selected, **kwargs)
    refresh = dict(previous=stored[0].refresh, secret="synthetic-secret")
    if mode == "rotation":
        with pytest.raises(ReviewRequired):
            flow.refresh(selected, **refresh)
    else:
        flow.refresh(selected, **refresh)
        assert stored[-1].refresh == "SYNTHETIC-2"
    with pytest.raises(ReviewRequired):
        flow.refresh(selected, **refresh)
    assert attempts == ["authorization_code", "refresh_token"]


OD_PROFILE = od.Profile("example.odoo.com", "db-erp", 7, "a" * 64)


@pytest.mark.parametrize(
    "change",
    [
        {"version": "18.0"},
        {"edition": "Standard"},
        {"modules": ("sale",)},
        {"host": "localhost"},
        {"company": True},
        {"database": "db/other"},
        {"doc_sha256": "unknown"},
    ],
)
def test_odoo_discovery(change):
    with pytest.raises(od.ReviewRequired):
        replace(OD_PROFILE, **change).validate()


@pytest.mark.parametrize(
    "mode",
    [
        "product",
        "company",
        "sale",
        "partner",
        "timeout",
        "revoked",
        "wrong-company",
        "wrong-db",
        "foreign-record",
        "ambiguous",
        "denied",
        "doc-change",
        "http",
        "total",
        "duplicate",
        "forbidden",
        "scope",
        "inactive",
        "stale",
        "approval",
    ],
)
def test_odoo_internal(ca_storage, mode):
    kind = (
        mode
        if mode in {"company", "partner"}
        else ("sale" if mode in {"sale", "total"} else "product")
    )
    profile = OD_PROFILE
    world = _World(ca_storage, tenant_id=f"od-{uuid4().hex}", od_profile=profile, od_kind=kind)
    record = 7 if kind == "company" else 9
    c = [7, "Empresa"]
    row = {
        "company": dict(id=7, name="Empresa", country_id=[3, "Brasil"], vat="11222333000181"),
        "product": dict(
            id=9, name="Produto", active=True, company_id=c, default_code="ABC", uom_id=[1, "UN"]
        ),
        "partner": dict(
            id=9,
            name="Cliente",
            company_id=c,
            customer_rank=1,
            supplier_rank=0,
            vat="11222333000181",
        ),
        "sale": dict(
            id=9,
            company_id=c,
            partner_id=[8, "C"],
            currency_id=[1, "BRL"],
            state="sale",
            date_order="2026-12-14 12:00:00",
            order_line=[10],
            amount_tax=0,
            amount_untaxed=20,
            amount_total=21 if mode == "total" else 20,
        ),
    }[kind]
    line = dict(
        id=10,
        company_id=c,
        order_id=[9, "V"],
        product_id=[5, "Item"],
        product_uom_id=[1, "UN"],
        product_uom_qty=2,
        price_unit=10,
        price_subtotal=20,
        discount=0,
    )
    approval = None
    if kind == "product" and mode != "denied":
        approval = (
            hashlib.sha256(canonical_erp_json([row])).hexdigest(),
            hashlib.sha256(od.payload(profile, kind, record, "XYZ")).hexdigest(),
        )
    authority, selected, args = _persist_inventory_installation(
        world, frozenset({world.operation}), odoo=dict(profile=profile, approval=approval)
    )
    if mode == "inactive":
        row["active"] = False
    if mode == "foreign-record":
        row["id"] = 11
    if mode == "wrong-company":
        row["company_id"] = [5, "Outra"]
    if mode == "stale":
        row["name"] = "Changed"

    class Service:
        writes = 0

        def identity(self):
            return (
                replace(profile, database="other") if mode == "wrong-db" else profile,
                world.binding.external_company_id,
            )

        def post(self, url, database, body):
            assert database == profile.database
            data = json.loads(body)
            assert data["context"] == {"allowed_company_ids": [7]} and data["ids"] == [record]
            if url == world.url:
                if mode == "http":
                    return 403, b""
                if mode == "duplicate":
                    return 200, b'[{"id":9,"id":9}]'
                return 200, canonical_erp_json([row])
            assert url == profile.url("product", "write") and data["vals"] == {
                "default_code": "XYZ"
            }
            self.writes += 1
            if mode != "ambiguous":
                row.update(data["vals"])
            if mode in {"timeout", "ambiguous"}:
                raise TimeoutError
            return 200, b"true"

    service = Service()
    capture = od.Capture(selected, profile, kind, record)
    security = WebhookSecurity(
        key_resolver=InMemoryWebhookKeyRing(active_key_id="test-key", keys={"test-key": b"s" * 32}),
        signing_key_id="test-key",
    )

    class Signature:
        def verification_security(self, resolved):
            return security if resolved.selection == selected else None

    ingress = ErpDurableIngress(
        world.runtime,
        ca_storage,
        Signature(),
        limiter=FixedWindowRateLimiter(max_requests=20, window_seconds=60),
    )
    with world.prepare() as key:
        assert key.header() == ("Authorization", b"Bearer " + API_KEY)
        if mode == "revoked":
            authority.configure(**{**args, "active": False, "expected_revision": 1})
            with pytest.raises(ErpCredentialError):
                capture.read(key, service)
            return
        if mode == "doc-change":
            service.identity = lambda: (
                replace(profile, doc_sha256="b" * 64),
                world.binding.external_company_id,
            )
            capture = replace(capture, profile=service.identity()[0])
            with pytest.raises(ErpCredentialError):
                capture.read(key, service)
            return
        if mode == "scope":
            capture = replace(capture, selection=replace(selected, configuration_revision=2))
            with pytest.raises(ErpCredentialError):
                capture.read(key, service)
            return
        if mode == "forbidden":
            with pytest.raises(od.ReviewRequired):
                profile.url("sale", "unlink")
            return
        if mode in {"denied", "ambiguous", "approval", "stale"}:
            for _ in range(2):
                with pytest.raises(od.ReviewRequired):
                    capture.return_sku(
                        key, service, authority, "BAD" if mode == "approval" else "XYZ"
                    )
            assert service.writes == int(mode == "ambiguous")
            return
        if mode in {"product", "timeout"}:
            for _ in range(2):
                capture.return_sku(key, service, authority, "XYZ")
            assert service.writes == 1

        def collect_record():
            return capture.collect(
                key,
                service,
                world.runtime,
                ingress,
                security,
                captured_at=world.now,
                observed_at=world.now,
                competence="2026-12",
                request_id="od-1",
                evidence=od.LineEvidence(selected, profile, record, (canonical_erp_json([line]),))
                if kind == "sale"
                else None,
            )

        if mode in {
            "wrong-company",
            "foreign-record",
            "wrong-db",
            "inactive",
            "http",
            "duplicate",
            "total",
        }:
            with pytest.raises(od.ErpContractError):
                collect_record()
            return
        first = collect_record()
        second = collect_record()
        assert first.outbox_entry_id == second.outbox_entry_id and second.delivery_replay
