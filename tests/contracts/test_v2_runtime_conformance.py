"""HTTP conformance at the authenticated Bridge boundary, using isolated SQLite."""

import hashlib
import importlib
import json
import sqlite3
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.compliance import CapabilityReadinessService, JurisdictionCapabilityMatrix
from kordena_fiscal.compliance.capability_declarations_v1 import (
    CAPABILITY_DECLARATIONS,
    DECLARATION_VERSION,
)
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.control_plane.commercial import UnitModuleBinding
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ExecutionScope,
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalAddress,
    FiscalEnvironment,
    FiscalProfile,
    FiscalUnitId,
    HostNamespace,
    HostScope,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.gateway import FakeFiscalGateway, FakeGatewayMode, FiscalGatewayClient
from kordena_fiscal.operations import FakeFiscalOperationsGateway, FiscalOperationsClient
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.runtime.capability_handler import build_capability_query_handler
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.governed_sales_bridge import build_governed_handlers
from kordena_fiscal.runtime.internal_archive_handler import build_archive_reference_handler
from kordena_fiscal.runtime.provider_operation_wiring import build_provider_operation_handlers
from kordena_fiscal.runtime.sales_governance import MODULE_ID
from kordena_fiscal.runtime.sales_preparation import build_sales_preparation_handler
from kordena_fiscal.security.s2s import (
    CallerIdentity,
    FiscalCapability,
    HostScopeGrant,
    InMemorySecurityAuditSink,
    S2SAuthorizer,
    WorkloadAuthenticator,
    WorkloadCredentialRecord,
)
from kordena_fiscal.web import create_app
from kordena_fiscal.web.app import _OPERATION_PATHS, HttpContractError

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "contracts/v2"
SPEC = json.loads((V2 / "openapi.json").read_text(encoding="utf-8"))


def make_bridge(tmp_path, stack):
    filename = tmp_path / "conformance.sqlite"
    database = SqliteFiscalDatabase(filename)
    database.initialize()
    namespace = HostNamespace("fm.vendedor-ia")
    with database() as uow:
        uow.control_plane.add_organization(FiscalOrganization("account", "Synthetic"))
        uow.control_plane.add_unit(FiscalUnitRegistration(
            "account", "unit", "Synthetic", frozenset({FiscalEnvironment.HOMOLOGATION}),
        ))
        uow.commercial.put_module_binding(UnitModuleBinding(
            "account", "unit", FiscalEnvironment.HOMOLOGATION, MODULE_ID,
        ))
        uow.bindings.add(FiscalAccountBinding(
            binding_id="bridge-contract", host_scope=HostScope(namespace, "shop", "store"),
            fiscal_account_id=FiscalAccountId("account"), fiscal_unit_id=FiscalUnitId("unit"),
        ))
        uow.commit()
    application = FiscalApplicationService(database)
    handlers = build_provider_operation_handlers(
        FiscalOperationsClient(FakeFiscalOperationsGateway()), application=application,
        prepared_xml_gateway=FiscalGatewayClient(FakeFiscalGateway()),
        archive_retention=RetentionPolicyMetadata("synthetic", 1),
    )
    handlers["queryArchiveReference"] = build_archive_reference_handler(database)
    # The client-only configuration exposes events without the optional archive recorder.
    handlers.update(build_provider_operation_handlers(FiscalOperationsClient(
        FakeFiscalOperationsGateway(),
    )))
    handlers.update(build_governed_handlers(database, bytes(range(32))))
    handlers["prepareSalesSource"] = build_sales_preparation_handler(database)
    handlers["queryCapabilities"] = build_capability_query_handler(
        database,
        readiness=CapabilityReadinessService(JurisdictionCapabilityMatrix(CAPABILITY_DECLARATIONS)),
        clock=lambda: datetime.now(UTC),
    )
    path = CanonicalFiscalOperationPath(application, handlers=handlers)
    now = datetime.now(UTC)
    secret = "synthetic-conformance-" + "x" * 32
    identity = CallerIdentity(
        caller_id="contract-test", host_namespace=namespace,
        capabilities=frozenset(FiscalCapability), scope_grants=(HostScopeGrant("shop", "store"),),
    )
    credential = WorkloadCredentialRecord.from_secret(
        credential_id="contract-test", caller=identity, secret=secret,
        valid_from=now - timedelta(hours=1), expires_at=now + timedelta(hours=1),
    )
    security = CanonicalBridgeSecurityBoundary(
        authenticator=WorkloadAuthenticator((credential,)),
        authorizer=S2SAuthorizer(bindings=path, audit_sink=InMemorySecurityAuditSink()),
    )
    headers = {
        "Authorization": "Bearer " + secret, "X-FM-Workload-Credential-Id": "contract-test",
        "X-FM-Host-Namespace": namespace.value, "X-FM-Tenant-Id": "shop",
        "X-FM-Unit-Id": "store", "X-FM-Environment": "homologation",
        "X-Correlation-Id": "v2-contract-test",
    }
    app = create_app(security=security, executor=CanonicalBridgeRequestExecutor(path))
    original_handler = app.exception_handlers[HttpContractError]
    causes = []

    async def capture_cause(request, error):
        # State and shape errors may share a public 400. Preserve the real HTTP response.
        cause = error.__cause__
        while cause is not None:
            causes.append(str(cause))
            cause = cause.__cause__
        return await original_handler(request, error)

    app.add_exception_handler(HttpContractError, capture_cause)
    app.state.contract_error_causes = causes
    client = stack.enter_context(TestClient(app, base_url="https://nfcore.test"))
    return client, headers, filename, database


@pytest.fixture
def bridge_factory(tmp_path_factory):
    with ExitStack() as stack:
        yield lambda: make_bridge(tmp_path_factory.mktemp("v2"), stack)


@pytest.fixture
def bridge(bridge_factory):
    return bridge_factory()


def database_contents(filename):
    connection = sqlite3.connect(filename)
    try:
        return tuple(connection.iterdump())
    finally:
        connection.close()


@pytest.mark.parametrize("route", ["/v1/issuances", "/v1/reconciliations"])
@pytest.mark.parametrize("legacy", [
    {"contract_version": "1.0.0", "operation": {}, "document": {}},
    {"contract_version": "1.0.0"}, {"operation": {}}, {"document": {}},
])
@pytest.mark.parametrize("with_key", [True, False])
def test_legacy_request_has_no_durable_effect(bridge, route, legacy, with_key):
    client, headers, filename, _ = bridge
    if with_key:
        headers["Idempotency-Key"] = "legacy-key"
    before = database_contents(filename)
    response = client.post(route, headers=headers, json=legacy)
    assert response.status_code == 400
    assert response.json()["code"] == (
        "CONTRACT_MIGRATION_REQUIRED" if with_key else "MISSING_IDEMPOTENCY_KEY"
    )
    if with_key:
        assert "document_id" in response.json()["message"]
        assert "contracts/v2" in response.json()["message"]
    assert database_contents(filename) == before


def validator(ref):
    filename, fragment = ref.split("#/$defs/")
    schema = json.loads((V2 / filename).read_text(encoding="utf-8"))
    validator_schema = {"$defs": schema["$defs"], "$ref": "#/$defs/" + fragment}
    Draft202012Validator.check_schema(validator_schema)
    return Draft202012Validator(validator_schema)


def configure_state(database, operation, monkeypatch):
    scope = ExecutionScope("account", "unit", FiscalEnvironment.HOMOLOGATION,
                           "contract-setup", host_namespace="fm.vendedor-ia")
    if operation == "queryCapabilities":
        with database() as uow:
            uow.control_plane.add_profile(FiscalProfile(
                profile_id="contract-capability-profile",
                scope=scope,
                cnpj=Cnpj("11222333000181"),
                legal_name="Synthetic Capability Company",
                tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
                state_registration=StateRegistration(state_code="SP", number="110042490114"),
                primary_cnae=CnaeCode("6202300"),
                address=FiscalAddress(
                    street="Praca da Se", number="100", district="Se",
                    municipality_name="Sao Paulo",
                    jurisdiction=BrazilianJurisdiction("SP", "3550308"),
                    postal_code="01001000",
                ),
                effective_from=datetime.now(UTC) - timedelta(days=1),
            ))
            uow.commit()
    if operation in {"issueFiscalDocument", "reconcileFiscalOperation"}:
        # Reuse the repository's durable NFC-e setup with an uncertain provider result.
        monkeypatch.syspath_prepend(str(ROOT / "tests/issuance"))
        fixtures = importlib.import_module("test_nfce_orchestration")
        monkeypatch.setattr(fixtures, "_scope", lambda: scope)
        pipeline, *_ = fixtures._system(
            FakeGatewayMode.PENDING, application=FiscalApplicationService(database),
        )
        pipeline.issue(fixtures._command())
    if operation == "proposeGovernedFiscalRecord":
        # Keep the published proposal within its validity window on any CI date.
        class GovernanceClock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 3, tzinfo=UTC).astimezone(tz)

        monkeypatch.setattr(
            "kordena_fiscal.runtime.governed_sales_bridge.datetime", GovernanceClock,
        )
    if operation == "prepareSalesSource":
        # A well-shaped request reaches the real durable command conflict.
        command = "bridge-sale-command:" + hashlib.sha256(b"example-v2").hexdigest()
        with database() as uow:
            uow.commercial.reserve_configuration_command(scope, command, "f" * 64)
            uow.commit()


def test_route_inventory():
    expected = {(p, op) for p, op, _, _ in _OPERATION_PATHS}
    actual = {(p, value["post"]["operationId"]) for p, value in SPEC["paths"].items()}
    assert actual == expected
    assert {p.stem.removesuffix(".request") for p in (V2 / "examples").glob("*.request.json")} == {
        op for _, op in expected
    }


@pytest.mark.parametrize("path, operation, status, mutating", _OPERATION_PATHS)
def test_runtime_matches_published_example(bridge_factory, monkeypatch, path, operation,
                                           status, mutating):
    spec = SPEC["paths"][path]["post"]
    example = json.loads((V2 / "examples" / f"{operation}.request.json").read_text("utf-8"))
    extra = example | {"unexpected_extension_field": "synthetic"}
    schema = spec["requestBody"]["content"]["application/json"]["schema"]
    check = validator(schema["$ref"]) if "$ref" in schema else Draft202012Validator(schema)
    check.validate(example)

    def send(payload):
        client, headers, _, database = bridge_factory()
        configure_state(database, operation, monkeypatch)
        if mutating:
            headers["Idempotency-Key"] = "example-v2"
        response = client.post(path, json=payload, headers=headers)
        return response, client.app.state.contract_error_causes

    valid, causes = send(example)
    if operation == "prepareServiceSource":
        # This fixture is a sales-only host; the service use case is not granted.
        assert valid.status_code == 403, valid.text
        assert not check.is_valid(extra)
        modified, _ = send(extra)
        assert modified.status_code == 403, modified.text
        return
    if operation == "queryCapabilities":
        assert spec["x-runtime-availability"] == "configured"
        assert "200" in spec["responses"] and not check.is_valid(extra)
        assert valid.status_code == 200, valid.text
        response_ref = spec["responses"]["200"]["content"]["application/json"]["schema"]
        validator(response_ref["$ref"]).validate(valid.json())
        assert valid.json() == {
            "contract_version": "1.0.0",
            "readiness": "CONTRACT_ONLY",
            "capability_version": "undeclared",
            "capabilities": [],
            "correlation_id": "v2-contract-test",
            "provenance": f"nfcore:capability-declarations:v{DECLARATION_VERSION}:undeclared",
        }
        modified, _ = send(extra)
        assert (modified.status_code, modified.json()["code"]) == (400, "INVALID_FISCAL_REQUEST")
        return
    if operation == "prepareSalesSource":
        assert (valid.status_code, valid.json()["code"]) == (409, "NATIVE_SALE_CONTENT_CONFLICT")
    elif operation in {"prepareGovernedSalesSource", "readGovernedFiscalRecord"}:
        assert (valid.status_code, valid.json()["code"]) == (400, "FISCAL_GOVERNANCE_INVALID")
        assert "governed record not found" in causes, causes
    else:
        assert valid.status_code == status, valid.text
        response_ref = spec["responses"][str(status)]["content"]["application/json"]["schema"]
        validator(response_ref["$ref"]).validate(valid.json())
    modified, extra_causes = send(extra)
    if check.is_valid(extra):
        assert (modified.status_code, modified.json()) == (valid.status_code, valid.json())
    else:
        assert modified.status_code == 400, modified.text
        assert "governed record not found" not in extra_causes
        expected_code = {
            "issueFiscalDocument": "INVALID_FISCAL_REQUEST",
            "reconcileFiscalOperation": "INVALID_FISCAL_REQUEST",
            "prepareSalesSource": "SALES_PREPARATION_INVALID_FACTS",
            "readGovernedFiscalRecord": "FISCAL_GOVERNANCE_INVALID",
            "proposeGovernedFiscalRecord": "FISCAL_GOVERNANCE_INVALID",
            "prepareGovernedSalesSource": "FISCAL_GOVERNANCE_INVALID",
        }
        assert modified.json()["code"] == expected_code[operation]
