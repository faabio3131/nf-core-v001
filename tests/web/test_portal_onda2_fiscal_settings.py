"""Onda 2: self-service NFS-e defaults and NFC-e CSC per unit and environment.

Synthetic values only. The CSC is sealed in the Vault, returned masked, and
never appears in HTTP responses, command receipts, audit or the Vault file.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kordena_fiscal.control_plane import SecretReferenceKind
from kordena_fiscal.control_plane.durable import DurableControlPlaneService
from kordena_fiscal.control_plane.models import AdminPrincipal, ControlPlanePermission
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.vault.fiscal_settings import (
    EncryptedFiscalSettingsVault,
    FiscalSettingsVaultUnavailable,
)
from kordena_fiscal.web import create_app
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER
from kordena_fiscal.web.portal_runtime import DurableHumanPortalExecutor

from .test_cl06_customer_journey import EMAIL, PASSWORD, TENANT_ID, _identity_stack

SYNTHETIC_CSC = "SYNTHETICCSC0000ABCD1234"
NFSE = {"iss_rate": "2", "national_taxation_code": "010101",
        "municipal_service_code": "1.01", "iss_withheld": False}


def _client(
    tmp_path: Path, *, vault: bool = True,
) -> tuple[TestClient, SqliteFiscalDatabase, str, Path]:
    database = SqliteFiscalDatabase(tmp_path / "onda2-settings.sqlite3")
    database.initialize()
    DurableControlPlaneService(database).onboard_organization(
        actor=AdminPrincipal(
            actor_id="commercial-provisioner",
            permissions=frozenset({ControlPlanePermission.ORGANIZATION_WRITE}),
            global_scope=True,
        ),
        tenant_id=TENANT_ID, legal_name="Commercial Tenant Ltda",
        correlation_id="onda2-settings-provisioning",
    )
    vault_dir = tmp_path / "vault"
    sealed = (
        EncryptedFiscalSettingsVault(directory=vault_dir, master_key=b"\x11" * 32)
        if vault else None
    )
    identity, _recovery, _accounts, _sessions = _identity_stack()
    portal = DurableHumanPortalExecutor(database, fiscal_settings_vault=sealed)
    web = TestClient(
        create_app(human_identity=identity, portal_executor=portal),
        base_url="https://nfcore.test",
    )
    assert web.post("/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}
                    ).status_code == 200
    csrf = web.cookies.get(CSRF_COOKIE)
    assert csrf
    assert web.post(
        "/v1/portal/operations/onboardUnit",
        headers={CSRF_HEADER: csrf, "Idempotency-Key": "onda2-unit"},
        json={"unit_id": "matriz", "display_name": "Matriz"},
    ).status_code == 200
    return web, database, csrf, vault_dir


def _post(web: TestClient, csrf: str, operation: str, values: dict[str, object], *,
          version: int = 0, key: str = "k-1", environment: str = "homologation"):
    return web.post(
        f"/v1/portal/operations/{operation}",
        headers={CSRF_HEADER: csrf, "Idempotency-Key": key},
        json={"unit_id": "matriz", "environment": environment,
              "expected_version": version, "values": values},
    )


def _read(web: TestClient) -> dict[str, object]:
    response = web.get("/v1/portal/fiscal-settings?unit_id=matriz&environment=homologation")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_nfse_defaults_are_versioned_replayed_and_validated(tmp_path: Path) -> None:
    web, _database, csrf, _vault = _client(tmp_path)
    empty = _read(web)
    assert empty["vault_available"] is True
    assert empty["nfse"] == {"configured": False, "version": 0}
    assert empty["usage"] == "prefill_only_reviewed_per_document"

    first = _post(web, csrf, "configureNfseDefaults", NFSE)
    assert first.status_code == 200, first.text
    assert first.json()["version"] == 1 and first.json()["iss_rate"] == "2.00"
    assert first.json()["replay"] is False
    replay = _post(web, csrf, "configureNfseDefaults", NFSE)
    assert replay.json()["version"] == 1 and replay.json()["replay"] is True
    stale = _post(web, csrf, "configureNfseDefaults", {**NFSE, "iss_rate": "3"}, key="k-2")
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "FISCAL_SETTINGS_CONFLICT"
    reused = _post(web, csrf, "configureNfseDefaults", {**NFSE, "iss_rate": "3"}, version=1)
    assert reused.status_code == 409  # same key, different data
    second = _post(web, csrf, "configureNfseDefaults",
                   {**NFSE, "iss_rate": "5.00", "iss_withheld": True}, version=1, key="k-3")
    assert second.status_code == 200, second.text
    nfse = _read(web)["nfse"]
    assert nfse["configured"] is True and nfse["version"] == 2
    assert nfse["iss_rate"] == "5.00" and nfse["iss_withheld"] is True
    assert nfse["national_taxation_code"] == "010101"
    assert nfse["municipal_service_code"] == "1.01"

    for bad in ({**NFSE, "iss_rate": "1.50"}, {**NFSE, "iss_rate": "5.01"},
                {**NFSE, "national_taxation_code": "0101"},
                {**NFSE, "iss_withheld": "false"}, {**NFSE, "extra": 1}):
        invalid = _post(web, csrf, "configureNfseDefaults", bad, version=2, key="bad")
        assert invalid.status_code == 400, bad
        assert invalid.json()["detail"]["code"] == "NFSE_DEFAULTS_INVALID"


def test_nfce_csc_is_sealed_masked_and_never_echoed(tmp_path: Path) -> None:
    web, database, csrf, vault_dir = _client(tmp_path)
    binding = web.post(
        "/v1/portal/operations/configureProviders",
        headers={CSRF_HEADER: csrf, "Idempotency-Key": "nfce-binding"},
        json={"unit_id": "matriz", "environment": "homologation", "expected_version": 0,
              "values": {"binding_id": "matriz-nfce-authorize", "document_kind": "nfce",
                         "state_code": "SP", "operation": "authorize",
                         "provider_id": "sefaz-sp-homologacao-nfce4", "enabled": True}},
    )
    assert binding.status_code == 200, binding.text

    saved = _post(web, csrf, "configureNfceCsc", {"csc_id": "1", "csc": SYNTHETIC_CSC})
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["csc_id"] == "000001" and body["csc_masked"] == "••••••••1234"
    assert body["readiness_references"] == 1
    assert SYNTHETIC_CSC not in saved.text
    replay = _post(web, csrf, "configureNfceCsc", {"csc_id": "1", "csc": SYNTHETIC_CSC})
    assert replay.status_code == 200 and replay.json()["replay"] is True
    assert SYNTHETIC_CSC not in replay.text

    read = web.get("/v1/portal/fiscal-settings?unit_id=matriz&environment=homologation")
    assert SYNTHETIC_CSC not in read.text
    nfce = read.json()["nfce"]
    assert nfce["csc_configured"] is True and nfce["csc_id"] == "000001"
    assert nfce["csc_masked"] == "••••••••1234" and "csc" not in nfce

    # Nothing persisted outside the sealed Vault holds the CSC in clear text.
    files = [path for path in vault_dir.rglob("*") if path.is_file()]
    assert files and all(SYNTHETIC_CSC.encode() not in path.read_bytes() for path in files)
    assert SYNTHETIC_CSC.encode() not in (tmp_path / "onda2-settings.sqlite3").read_bytes()
    with database.unit_of_work() as uow:
        reference = uow.control_plane.get_secret_reference(
            TENANT_ID, "matriz", FiscalEnvironment.HOMOLOGATION, SecretReferenceKind.CSC,
            provider_id="sefaz-sp-homologacao-nfce4",
        )
        audit = uow.control_plane.list_audit(TENANT_ID)
    assert reference is not None and reference.reference_id.startswith("ref:nfcore-csc-")
    assert all(SYNTHETIC_CSC not in repr(event) for event in audit)
    assert any(event.target_id == "nfce:v1" for event in audit)

    for bad in ({"csc_id": "1234567", "csc": SYNTHETIC_CSC},
                {"csc_id": "1", "csc": "short"},
                {"csc_id": "1", "csc": SYNTHETIC_CSC + "!"},
                {"csc": SYNTHETIC_CSC}):
        invalid = _post(web, csrf, "configureNfceCsc", bad, version=1, key="bad-csc")
        assert invalid.status_code == 400
        assert invalid.json()["detail"]["code"] == "NFCE_CSC_INVALID"
        assert SYNTHETIC_CSC not in invalid.text


def test_settings_fail_closed_without_vault_or_enabled_environment(tmp_path: Path) -> None:
    web, _database, csrf, _vault = _client(tmp_path, vault=False)
    assert _read(web)["vault_available"] is False
    missing = _post(web, csrf, "configureNfseDefaults", NFSE)
    assert missing.status_code == 503
    assert missing.json()["detail"]["code"] == "FISCAL_SETTINGS_VAULT_UNAVAILABLE"
    production = _post(web, csrf, "configureNfseDefaults", NFSE, environment="production")
    assert production.status_code == 409
    assert production.json()["detail"]["code"] == "ENVIRONMENT_NOT_ENABLED"
    other = web.get("/v1/portal/fiscal-settings?unit_id=outra&environment=homologation")
    assert other.status_code == 409


def test_vault_documents_are_bound_to_their_exact_scope(tmp_path: Path) -> None:
    vault = EncryptedFiscalSettingsVault(directory=tmp_path, master_key=b"\x22" * 32)
    scope = ExecutionScope(host_namespace="fm-nfcore", tenant_id="t-1", unit_id="u-1",
                           environment=FiscalEnvironment.HOMOLOGATION,
                           correlation_id="vault-scope-test")
    vault.write(scope=scope, kind="nfce", document={"csc_id": "000001", "csc": SYNTHETIC_CSC})
    assert vault.read(scope=scope, kind="nfce") == {"csc_id": "000001", "csc": SYNTHETIC_CSC}
    assert vault.read(scope=replace(scope, unit_id="u-2"), kind="nfce") is None
    assert vault.read(scope=scope, kind="nfse") is None
    other_key = EncryptedFiscalSettingsVault(directory=tmp_path, master_key=b"\x33" * 32)
    with pytest.raises(FiscalSettingsVaultUnavailable):
        other_key.read(scope=scope, kind="nfce")
    assert "SYNTHETIC" not in repr(vault)
