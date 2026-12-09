"""Service SDK contract and pre-transport rejection."""

import pytest
from test_sdk import RecordingTransport, client

from fm_fiscal_sdk.client import BridgeClient, SDKValidationError


def test_prepare_service_normalizes_exact_headers_and_retries_identically():
    transport = RecordingTransport(failures=1)
    response = client(transport).prepare_service(
        b'{"synthetic":true}', correlation_id=" trace ", idempotency_key=" k ",
        causation_id=" cause ",
    )
    assert response.status_code == 202
    first, retry = transport.requests
    assert first == retry
    assert first.path == "/v1/services/preparations"
    assert first.method == "POST"
    assert first.body == b'{"synthetic":true}'
    assert first.headers["X-FM-Environment"] == "homologation"
    assert first.headers["X-Correlation-Id"] == "trace"
    assert first.headers["Idempotency-Key"] == "k"
    assert first.headers["X-Causation-Id"] == "cause"


@pytest.mark.parametrize(("field", "value"), [
    ("correlation_id", " "), ("correlation_id", "unknown"), ("correlation_id", "c" * 257),
    ("idempotency_key", ""), ("idempotency_key", "k" * 257),
    ("causation_id", " "), ("causation_id", "c" * 257),
])
def test_invalid_service_headers_never_reach_transport(field, value):
    transport = RecordingTransport()
    args = {"correlation_id": "trace", "idempotency_key": "key", "causation_id": "cause"}
    with pytest.raises(SDKValidationError):
        client(transport).prepare_service(b"{}", **(args | {field: value}))
    assert transport.requests == []


def test_service_header_boundaries_and_production_denial():
    transport = RecordingTransport()
    sdk = client(transport)
    sdk.prepare_service(b"{}", correlation_id="c" * 256, idempotency_key="k" * 256)
    assert "X-Causation-Id" not in transport.requests[0].headers
    production = BridgeClient(
        transport=transport, workload_credential_id="synthetic", bearer_secret="synthetic-token",
        host_namespace="fm.example", tenant_id="tenant-demo", unit_id="unit-demo",
        environment="PRODUCTION",
    )
    with pytest.raises(SDKValidationError, match="HOMOLOGATION"):
        production.prepare_service(b"{}", correlation_id="trace", idempotency_key="key")
    assert len(transport.requests) == 1
