"""HTTP conformance at the authenticated Bridge boundary, using isolated SQLite."""

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive import RetentionPolicyMetadata
from kordena_fiscal.domain import (
    FiscalAccountBinding,
    FiscalAccountId,
    FiscalUnitId,
    HostNamespace,
    HostScope,
)
from kordena_fiscal.gateway import FakeFiscalGateway, FiscalGatewayClient
from kordena_fiscal.operations import FakeFiscalOperationsGateway, FiscalOperationsClient
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.runtime.fiscal_runtime import (
    CanonicalBridgeRequestExecutor,
    CanonicalBridgeSecurityBoundary,
    CanonicalFiscalOperationPath,
)
from kordena_fiscal.runtime.internal_archive_handler import build_archive_reference_handler
from kordena_fiscal.runtime.provider_operation_wiring import build_provider_operation_handlers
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


@pytest.fixture
def bridge(tmp_path):
    filename = tmp_path / "conformance.sqlite"
    database = SqliteFiscalDatabase(filename)
    database.initialize()
    namespace = HostNamespace("test-consumer")
    with database() as uow:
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
    with TestClient(create_app(security=security, executor=CanonicalBridgeRequestExecutor(path)),
                    base_url="https://nfcore.test") as client:
        yield client, headers, filename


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
    client, headers, filename = bridge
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
