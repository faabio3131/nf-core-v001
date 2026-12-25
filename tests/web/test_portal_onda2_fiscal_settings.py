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


# --- P2 da #755: cofre versionado e referência CSC por provedor ---------------------


def _bind_nfce(web: TestClient, csrf: str, binding_id: str, operation: str,
               provider_id: str) -> None:
    response = web.post(
        "/v1/portal/operations/configureProviders",
        headers={CSRF_HEADER: csrf, "Idempotency-Key": "bind-" + binding_id},
        json={"unit_id": "matriz", "environment": "homologation", "expected_version": 0,
              "values": {"binding_id": binding_id, "document_kind": "nfce",
                         "state_code": "SP", "operation": operation,
                         "provider_id": provider_id, "enabled": True}},
    )
    assert response.status_code == 200, response.text


def test_failed_transaction_after_vault_write_keeps_committed_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kordena_fiscal.persistence.ports import PersistenceStateError
    from kordena_fiscal.persistence.sqlite_control_plane import SqliteControlPlaneStore

    web, _database, csrf, vault_dir = _client(tmp_path)
    assert _post(web, csrf, "configureNfseDefaults", NFSE).status_code == 200
    assert _post(web, csrf, "configureNfceCsc",
                 {"csc_id": "1", "csc": SYNTHETIC_CSC}, key="csc-1").status_code == 200
    before = sorted(path.name for path in (vault_dir / "fiscal-settings").iterdir())

    # The audit write fails after the Vault already sealed the new version.
    original_audit = SqliteControlPlaneStore.append_audit

    def failing_audit(self, event):  # type: ignore[no-untyped-def]
        raise PersistenceStateError("synthetic audit failure")

    monkeypatch.setattr(SqliteControlPlaneStore, "append_audit", failing_audit)
    failed_nfse = _post(web, csrf, "configureNfseDefaults",
                        {**NFSE, "iss_rate": "5", "iss_withheld": True}, version=1, key="k-x")
    assert failed_nfse.status_code == 503
    failed_csc = _post(web, csrf, "configureNfceCsc",
                       {"csc_id": "2", "csc": "OTHERSYNTHETICCSC9999"}, version=1, key="csc-x")
    assert failed_csc.status_code == 503
    monkeypatch.setattr(SqliteControlPlaneStore, "append_audit", original_audit)

    settings = _read(web)
    assert settings["nfse"]["version"] == 1 and settings["nfse"]["iss_rate"] == "2.00"
    assert settings["nfse"]["iss_withheld"] is False
    assert settings["nfce"]["version"] == 1 and settings["nfce"]["csc_id"] == "000001"
    assert settings["nfce"]["csc_masked"] == "••••••••1234"
    # The uncommitted versions were discarded; the committed ones are untouched.
    assert sorted(path.name for path in (vault_dir / "fiscal-settings").iterdir()) == before

    # The failed attempt left nothing behind: the same version can be saved again.
    retry = _post(web, csrf, "configureNfseDefaults",
                  {**NFSE, "iss_rate": "5", "iss_withheld": True}, version=1, key="k-y")
    assert retry.status_code == 200, retry.text
    nfse = _read(web)["nfse"]
    assert nfse["version"] == 2 and nfse["iss_rate"] == "5.00" and nfse["iss_withheld"] is True


def test_failed_commit_never_changes_the_effective_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sqlite3

    from kordena_fiscal.persistence.sqlite import SqliteFiscalUnitOfWork

    web, _database, csrf, vault_dir = _client(tmp_path)
    assert _post(web, csrf, "configureNfseDefaults", NFSE).status_code == 200
    original_commit = SqliteFiscalUnitOfWork.commit

    def failing_commit(self):  # type: ignore[no-untyped-def]
        raise sqlite3.OperationalError("synthetic commit failure")

    monkeypatch.setattr(SqliteFiscalUnitOfWork, "commit", failing_commit)
    with pytest.raises(sqlite3.OperationalError):
        _post(web, csrf, "configureNfseDefaults", {**NFSE, "iss_rate": "4"},
              version=1, key="k-commit")
    monkeypatch.setattr(SqliteFiscalUnitOfWork, "commit", original_commit)

    # Whatever the Vault holds for the uncommitted version, reads follow the database.
    nfse = _read(web)["nfse"]
    assert nfse["version"] == 1 and nfse["iss_rate"] == "2.00"
    assert any(".v2." in path.name for path in (vault_dir / "fiscal-settings").iterdir())
    # A later successful save of that version replaces the orphan document.
    saved = _post(web, csrf, "configureNfseDefaults", {**NFSE, "iss_rate": "3"},
                  version=1, key="k-after")
    assert saved.status_code == 200, saved.text
    nfse = _read(web)["nfse"]
    assert nfse["version"] == 2 and nfse["iss_rate"] == "3.00"


def test_csc_reference_is_unique_per_nfce_provider(tmp_path: Path) -> None:
    web, database, csrf, _vault = _client(tmp_path)
    _bind_nfce(web, csrf, "matriz-nfce-authorize", "authorize", "sefaz-sp-homologacao-nfce4")
    _bind_nfce(web, csrf, "matriz-nfce-query", "query", "synthetic-nfce-consulta")
    saved = _post(web, csrf, "configureNfceCsc", {"csc_id": "1", "csc": SYNTHETIC_CSC})
    assert saved.status_code == 200, saved.text
    assert saved.json()["readiness_references"] == 2
    with database.unit_of_work() as uow:
        references = [
            uow.control_plane.get_secret_reference(
                TENANT_ID, "matriz", FiscalEnvironment.HOMOLOGATION, SecretReferenceKind.CSC,
                provider_id=provider,
            )
            for provider in ("sefaz-sp-homologacao-nfce4", "synthetic-nfce-consulta")
        ]
    assert all(reference is not None for reference in references)
    identifiers = {reference.reference_id for reference in references if reference}
    assert len(identifiers) == 2
    assert all(item.startswith("ref:nfcore-csc-") for item in identifiers)
    assert all(SYNTHETIC_CSC.lower() not in item for item in identifiers)

    # Saving again (new version) keeps one reference per provider, no key collision.
    again = _post(web, csrf, "configureNfceCsc",
                  {"csc_id": "2", "csc": "OTHERSYNTHETICCSC9999"}, version=1, key="csc-2")
    assert again.status_code == 200, again.text
    assert again.json()["readiness_references"] == 2
    assert _read(web)["nfce"]["csc_id"] == "000002"


def test_vault_versions_are_immutable_and_bound_to_their_version(tmp_path: Path) -> None:
    vault = EncryptedFiscalSettingsVault(directory=tmp_path, master_key=b"\x44" * 32)
    scope = ExecutionScope(host_namespace="fm-nfcore", tenant_id="t-1", unit_id="u-1",
                           environment=FiscalEnvironment.HOMOLOGATION,
                           correlation_id="vault-version-test")
    assert vault.read(scope=scope, kind="nfse", version=0) is None
    vault.write(scope=scope, kind="nfse", document={"iss_rate": "2.00"}, version=1)
    vault.write(scope=scope, kind="nfse", document={"iss_rate": "3.00"}, version=2)
    assert vault.read(scope=scope, kind="nfse", version=1) == {"iss_rate": "2.00"}
    assert vault.read(scope=scope, kind="nfse", version=2) == {"iss_rate": "3.00"}
    # Version 3 was never written and nothing legacy exists: not configured.
    assert vault.read(scope=scope, kind="nfse", version=3) is None

    # A version file moved under another version's name does not decrypt.
    directory = tmp_path / "fiscal-settings"
    v1 = next(path for path in directory.iterdir() if ".v1." in path.name)
    v2 = next(path for path in directory.iterdir() if ".v2." in path.name)
    v2.write_bytes(v1.read_bytes())
    with pytest.raises(FiscalSettingsVaultUnavailable):
        vault.read(scope=scope, kind="nfse", version=2)

    vault.discard(scope=scope, kind="nfse", version=2)
    assert not v2.exists() and v1.exists()
    vault.discard(scope=scope, kind="nfse", version=2)  # idempotent
    with pytest.raises(FiscalSettingsVaultUnavailable):
        vault.read(scope=scope, kind="nfse", version=-1)


def test_vault_reads_documents_saved_before_versioning(tmp_path: Path) -> None:
    vault = EncryptedFiscalSettingsVault(directory=tmp_path, master_key=b"\x55" * 32)
    scope = ExecutionScope(host_namespace="fm-nfcore", tenant_id="t-1", unit_id="u-1",
                           environment=FiscalEnvironment.HOMOLOGATION,
                           correlation_id="vault-legacy-test")
    # Unversioned document, as saved by the first Onda 2 deploy.
    vault.write(scope=scope, kind="nfce", document={"csc_id": "000001", "csc": SYNTHETIC_CSC})
    assert vault.read(scope=scope, kind="nfce", version=1) == {
        "csc_id": "000001", "csc": SYNTHETIC_CSC,
    }
    # Once a versioned document exists for the committed version, it wins.
    vault.write(scope=scope, kind="nfce", document={"csc_id": "000002", "csc": SYNTHETIC_CSC},
                version=2)
    assert vault.read(scope=scope, kind="nfce", version=2)["csc_id"] == "000002"
    assert vault.read(scope=scope, kind="nfce", version=1)["csc_id"] == "000001"


def test_failed_save_discards_its_vault_file_while_still_holding_the_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Codex P2 on #756: cleanup must run before the unit of work releases the lock."""
    from kordena_fiscal.persistence.ports import PersistenceStateError
    from kordena_fiscal.persistence.sqlite import SqliteFiscalUnitOfWork
    from kordena_fiscal.persistence.sqlite_control_plane import SqliteControlPlaneStore

    web, _database, csrf, _vault_dir = _client(tmp_path)
    assert _post(web, csrf, "configureNfseDefaults", NFSE).status_code == 200
    events: list[str] = []
    original_exit = SqliteFiscalUnitOfWork.__exit__
    original_discard = EncryptedFiscalSettingsVault.discard

    def tracking_exit(self, *args):  # type: ignore[no-untyped-def]
        events.append("unit_of_work_exit")
        return original_exit(self, *args)

    def tracking_discard(self, **kwargs):  # type: ignore[no-untyped-def]
        events.append("discard")
        return original_discard(self, **kwargs)

    def failing_audit(self, event):  # type: ignore[no-untyped-def]
        raise PersistenceStateError("synthetic audit failure")

    monkeypatch.setattr(SqliteFiscalUnitOfWork, "__exit__", tracking_exit)
    monkeypatch.setattr(EncryptedFiscalSettingsVault, "discard", tracking_discard)
    monkeypatch.setattr(SqliteControlPlaneStore, "append_audit", failing_audit)
    failed = _post(web, csrf, "configureNfseDefaults", {**NFSE, "iss_rate": "5"},
                   version=1, key="k-lock")
    assert failed.status_code == 503
    # The failed save's own unit of work is the last one to exit; the discard
    # happened before it, i.e. while its transaction still held the lock.
    last_exit = len(events) - 1 - events[::-1].index("unit_of_work_exit")
    assert "discard" in events and events.index("discard") < last_exit
