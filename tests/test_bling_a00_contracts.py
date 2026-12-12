"""G0 contracts are pure values and cannot impersonate fiscal authority."""
import hmac
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from kordena_fiscal.connectors.bling_webhook import BlingWebhookError, verify_order_notification
from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.integrations.bling_contracts import (
    BlingInstallationState,
    BlingInstallationView,
    BlingOrderPage,
    BlingRecoveryOutcome,
    BlingRecoveryResult,
)
from kordena_fiscal.integrations.erp_registry import ErpRegistryError
from kordena_fiscal.runtime.bling_universal import (
    BLING_KEY,
    bling_native_registry,
    require_bling_declared_operation,
)


def test_installed_state_is_explicit_and_safe() -> None:
    assert {state.value for state in BlingInstallationState} == {
        "not_configured", "connected", "needs_reauth", "paused", "error"
    }
    view = BlingInstallationView(
        installation_id="i-1", company_id="c-1", tenant_id="t-1", unit_id="u-1",
        environment=FiscalEnvironment.HOMOLOGATION,
        state=BlingInstallationState.NEEDS_REAUTH, health_code="token_expired",
        credential_status="unavailable", updated_at=datetime.now(UTC), revision=2,
    )
    assert not any("token" in field for field in view.__dataclass_fields__)
    assert view.state is BlingInstallationState.NEEDS_REAUTH


def test_invalid_contracts_refuse_mutations() -> None:
    with pytest.raises(ValueError):
        BlingInstallationView(
            installation_id="", company_id="c", tenant_id="t", unit_id="u",
            environment=FiscalEnvironment.HOMOLOGATION,
            state=BlingInstallationState.CONNECTED, health_code="ready",
            credential_status="available", updated_at=datetime.now(UTC), revision=1,
        )
    with pytest.raises(ValueError):
        BlingOrderPage(rows=(), next_cursor=None, limit=101)
    with pytest.raises(ValueError):
        BlingRecoveryResult(
            operation_id="x", installation_id="i", order_id=0,
            outcome=BlingRecoveryOutcome.BLOCKED, correlation_id="c",
        )

def test_native_fixture_matches_only_reviewed_provider_operations() -> None:
    root = Path(__file__).resolve().parents[1]
    fixture = json.loads(
        (root / "contracts/erp/v1/examples/bling-native-v3-fixtures.json").read_text()
    )
    source = json.loads((root / fixture["source_contract"]).read_text())
    descriptor = bling_native_registry().require(BLING_KEY)
    assert (
        fixture["source_sha256"] == source["official_openapi_sha256"] == descriptor.source_sha256
    )
    assert fixture["operations"] == source["operations"]
    assert {op.operation_id for op in descriptor.operations} == {
        *fixture["operations"], "receive_order_event",
    }
    assert fixture["provider_xml_import"] is source["result"]["provider_xml_import"] is False
    for operation in fixture["unsupported"]:
        with pytest.raises(ErpRegistryError):
            require_bling_declared_operation(operation)
    raw = json.dumps(fixture["event"]).encode()
    secret = b"synthetic-fixture-secret"
    signature = "sha256=" + hmac.digest(secret, raw, "sha256").hex()
    parsed = verify_order_notification(
        raw, signature, client_secret=secret, expected_company_id="synthetic-company",
    )
    assert parsed.order_id == fixture["event"]["data"]["id"]
    with pytest.raises(BlingWebhookError):
        verify_order_notification(
            raw, signature, client_secret=secret, expected_company_id="different-company",
        )
