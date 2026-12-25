"""Governed production binding of the Command events secret: references only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kordena_fiscal.control_plane.models import ControlPlanePermission
from kordena_fiscal.web import production_command_binding_admin as admin

PROJECT = "fm-core-live"
NOW = datetime(2026, 12, 25, 21, 0, tzinfo=UTC)
PATH = "/internal/production/command-events-binding"


class SecretAdmin:
    def __init__(self) -> None:
        self.puts: list[tuple[object, int]] = []

    def put(self, *, actor, binding, expected_revision, correlation_id):
        self.puts.append((binding, expected_revision))


class Store:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def configure(self, *, actor, binding, expected_revision, now):
        self.calls.append(
            {"actor": actor, "binding": binding, "expected": expected_revision, "now": now}
        )
        return (expected_revision or 0) + 1


def _source(**extra: str) -> dict[str, str]:
    return {
        "NFCORE_ENVIRONMENT": "production",
        admin.ADMIN_FLAG: admin.ADMIN_MODE,
        "NFCORE_GSM_PROJECT_ID": PROJECT,
        "NFCORE_GSM_PROJECT_NUMBER": "123456789012",
        "NFCORE_GSM_ALLOWED_PROJECTS": PROJECT,
        "NFCORE_GSM_API_SERVICE_ACCOUNT": f"nfcore-api@{PROJECT}.iam.gserviceaccount.com",
        "NFCORE_GSM_WORKER_SERVICE_ACCOUNT": f"nfcore-worker@{PROJECT}.iam.gserviceaccount.com",
        # The API's own GSM identity probe, which production already pins.
        "NFCORE_API_GSM_TENANT_ID": "platform",
        "NFCORE_API_GSM_UNIT_ID": "api",
        "NFCORE_API_GSM_SIGNING_REFERENCE": "sec_nfcore_api_identity_probe",
        "NFCORE_API_GSM_SIGNING_VERSION": "1",
        "NFCORE_API_GSM_PROVIDER_ID": "google-secret-manager",
        "NFCORE_API_GSM_RESOURCE": f"projects/{PROJECT}/secrets/nfcore-api-probe",
        "NFCORE_API_GSM_CLOUD_VERSION": "1",
        **extra,
    }


def _body(**override: object) -> dict[str, object]:
    return {
        "key_id": "nfcore-command-events-v1",
        "binding_id": "command-nfcore-production",
        "reference_id": "sec_nfcore_command_events_v1",
        "resource": f"projects/{PROJECT}/secrets/nfcore-command-events-v1",
        "cloud_version": "1",
        "secret_version": 1,
        "not_after": (NOW + timedelta(days=365)).isoformat(),
        "enabled": True,
        "secret_expected_revision": 0,
        "command_expected_revision": None,
        **override,
    }


def _client(monkeypatch: pytest.MonkeyPatch, source: dict[str, str], verifier=None):
    actor = SimpleNamespace(account=SimpleNamespace(account_id="platform-admin-1"))
    monkeypatch.setattr(admin, "_platform_actor", lambda *_: (actor, object()))
    monkeypatch.setattr(admin, "_csrf", lambda *_: None)
    secrets, store = SecretAdmin(), Store()
    app = FastAPI()
    app.include_router(
        admin.create_production_command_binding_router(
            object(), secrets, object(), store=store, verifier=verifier,
            environ=source, clock=lambda: NOW,
        )
    )
    return TestClient(app), secrets, store


def test_admin_binds_pinned_gsm_reference_and_command_row(monkeypatch):
    def unreadable(database, source):
        raise RuntimeError("no GSM identity in this test")

    client, secrets, store = _client(monkeypatch, _source(), verifier=unreadable)
    response = client.post(PATH, json=_body())
    assert response.status_code == 200
    assert response.json() == {
        "status": "bound",
        "key_id": "nfcore-command-events-v1",
        "reference_id": "sec_nfcore_command_events_v1",
        "secret_revision": 1,
        "command_revision": 1,
        "verified": False,
    }
    (secret, expected), = secrets.puts
    command = store.calls[0]["binding"]
    assert expected == 0
    # The secret binding carries exactly the scope the receiver resolves with.
    assert (secret.tenant_id, secret.unit_id, secret.purpose) == (
        command.scope.tenant_id, command.scope.unit_id, command.scope.purpose,
    )
    assert secret.workload_id == "nfcore-api"
    assert secret.kind == "signature"
    assert secret.provider_id == "google-secret-manager"
    assert secret.runtime_environment == "production"
    assert secret.fiscal_environment is None
    assert secret.canonical_version == command.secret_version == 1
    assert (command.product_id, command.environment) == ("nfcore", "production")
    permissions = store.calls[0]["actor"].permissions
    assert ControlPlanePermission.SECRET_REFERENCE_WRITE in permissions
    assert ControlPlanePermission.COMMERCIAL_CONFIG_WRITE in permissions


@pytest.mark.parametrize(
    "source",
    [
        _source(**{admin.ADMIN_FLAG: ""}),
        _source(NFCORE_ENVIRONMENT="staging"),
    ],
)
def test_route_is_off_by_default_and_outside_production(monkeypatch, source):
    # Also covers a production API without its pinned GSM identity.
    client, secrets, store = _client(monkeypatch, source)
    response = client.post(PATH, json=_body())
    assert response.status_code == 403
    assert secrets.puts == [] and store.calls == []


@pytest.mark.parametrize(
    "override",
    [
        {"resource": "projects/other-project/secrets/leak"},
        {"resource": f"projects/{PROJECT}/secrets/a/versions/1"},
        {"secret_version": 0},
        {"secret_expected_revision": -1},
        {"command_expected_revision": 0},
        {"enabled": "yes"},
        {"not_after": (NOW - timedelta(seconds=1)).isoformat()},
        {"not_after": (NOW + timedelta(days=500)).isoformat()},
        {"not_after": "2027-12-25T00:00:00"},
        {"key_id": "bad key"},
        {"secret": "c2VjcmV0"},
    ],
)
def test_invalid_or_secret_bearing_requests_write_nothing(monkeypatch, override):
    client, secrets, store = _client(monkeypatch, _source())
    body = _body(**override)
    response = client.post(PATH, json=body)
    assert response.status_code == 409
    assert response.json() == {"detail": "COMMAND_BINDING_DENIED"}
    assert secrets.puts == [] and store.calls == []


def test_configured_key_is_read_once_through_the_production_resolver(monkeypatch):
    seen: list[object] = []

    def verifier(database, source):
        seen.append(source["NFCORE_PRODUCTION_COMMAND_KEY_ID"])
        return object()

    # The key is probed before it is configured, so a wrong binding never
    # becomes an API that refuses to start.
    client, _, _ = _client(monkeypatch, _source(), verifier=verifier)
    assert client.post(PATH, json=_body()).json()["verified"] is True
    assert seen == ["nfcore-command-events-v1"]


def test_unreadable_gsm_version_reports_unverified_without_detail(monkeypatch):
    def verifier(database, source):
        raise RuntimeError("synthetic-private-backend-error")

    source = _source(
        NFCORE_PRODUCTION_COMMAND_MODE="scoped-production-command-gsm-v1",
        NFCORE_PRODUCTION_COMMAND_KEY_ID="nfcore-command-events-v1",
    )
    client, _, _ = _client(monkeypatch, source, verifier=verifier)
    response = client.post(PATH, json=_body())
    assert response.status_code == 200
    assert response.json()["verified"] is False
    assert "synthetic" not in response.text


def test_disabling_the_key_keeps_the_audit_path_and_skips_the_read(monkeypatch):
    source = _source(
        NFCORE_PRODUCTION_COMMAND_MODE="scoped-production-command-gsm-v1",
        NFCORE_PRODUCTION_COMMAND_KEY_ID="nfcore-command-events-v1",
    )
    client, _, store = _client(
        monkeypatch, source, verifier=lambda *_: pytest.fail("read while disabled"),
    )
    response = client.post(
        PATH, json=_body(enabled=False, secret_expected_revision=1, command_expected_revision=1)
    )
    assert response.status_code == 200
    assert response.json()["status"] == "disabled"
    assert store.calls[0]["binding"].enabled is False
