"""Sealed per-unit fiscal settings (NFS-e defaults and NFC-e CSC) for the portal.

Self-service configuration needs no new server step: the documents use the same
deployment-owned 256-bit key and directory as the encrypted A1 Vault
(``NFCORE_A1_VAULT_DIR`` / ``NFCORE_A1_VAULT_KEY_BASE64``), in their own
subdirectory and file family, under a distinct AES-GCM associated-data domain,
so they can never be read as, or confused with, an A1 record.

Each document is bound to host, tenant, unit, environment and kind. Nothing is
written in plaintext; the CSC never leaves this module except to the caller
that needs it, and is never returned to the browser after it is saved.

Documents saved by the portal are immutable versions: each configuration version
committed in the database has its own sealed file, with the version in the
AES-GCM associated data, and a save never rewrites the file of a version that
is already committed. Readers select the version the database committed, so a
transaction that fails after the Vault write cannot change the effective
settings. Files saved before versioning (no version in the name) are still read
as the committed version when no versioned file exists for it.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from kordena_fiscal.domain import ExecutionScope, FiscalValidationError

FISCAL_SETTINGS_DOMAIN = "nfcore-fiscal-settings-v1"
FISCAL_SETTINGS_KINDS = frozenset({"nfse", "nfce"})
_MAGIC = b"NFFS\x01"
_MAX_DOCUMENT_BYTES = 64 * 1024
_SUBDIRECTORY = "fiscal-settings"


class FiscalSettingsVaultUnavailable(FiscalValidationError):
    """Sealed fiscal settings are unavailable for the authorized scope."""


class EncryptedFiscalSettingsVault:
    """Encrypted file driver for per-unit fiscal settings; key supplied out of band."""

    def __init__(self, *, directory: str | Path, master_key: bytes) -> None:
        if len(master_key) != 32:
            raise ValueError("Fiscal settings Vault requires a 32-byte external key")
        self._key = AESGCM(master_key)
        # Command fingerprints of secret values use a keyed MAC, never a bare hash.
        self._mac_key = hmac.new(
            master_key, b"nfcore-fiscal-settings-fingerprint-v1", hashlib.sha256,
        ).digest()
        root = Path(directory)
        if root.is_symlink():
            raise FiscalSettingsVaultUnavailable("Vault directory is not trusted")
        self._directory = root / _SUBDIRECTORY
        if self._directory.is_symlink():
            raise FiscalSettingsVaultUnavailable("Fiscal settings directory is not trusted")
        self._directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self._directory, 0o700)

    @classmethod
    def from_environ(
        cls, environ: Mapping[str, str] | None = None,
    ) -> EncryptedFiscalSettingsVault | None:
        source = os.environ if environ is None else environ
        directory = source.get("NFCORE_A1_VAULT_DIR")
        key_string = source.get("NFCORE_A1_VAULT_KEY_BASE64")
        if not directory and not key_string:
            return None
        if not directory or not key_string:
            raise FiscalSettingsVaultUnavailable("Vault exige diretório e chave externa")
        try:
            master_key = base64.b64decode(key_string, validate=True)
        except (ValueError, binascii.Error):
            raise FiscalSettingsVaultUnavailable("Chave de proteção do cofre inválida") from None
        return cls(directory=directory, master_key=master_key)

    @staticmethod
    def _aad(scope: ExecutionScope, kind: str, version: int | None = None) -> bytes:
        if kind not in FISCAL_SETTINGS_KINDS:
            raise FiscalSettingsVaultUnavailable("Unknown fiscal settings kind")
        if scope.host_namespace is None:
            raise FiscalSettingsVaultUnavailable("Escopo autenticado sem host namespace")
        binding: list[object] = [
            FISCAL_SETTINGS_DOMAIN, scope.host_namespace, scope.tenant_id, scope.unit_id,
            scope.environment.value, kind,
        ]
        if version is not None:
            if type(version) is not int or version < 1:
                raise FiscalSettingsVaultUnavailable("Invalid fiscal settings version")
            binding.append(version)
        return json.dumps(binding, ensure_ascii=True, separators=(",", ":")).encode("ascii")

    def _path(self, scope: ExecutionScope, kind: str, version: int | None) -> Path:
        stem = hashlib.sha256(self._aad(scope, kind)).hexdigest()
        if version is None:
            return self._directory / (stem + ".settings.enc")
        return self._directory / f"{stem}.v{version}.settings.enc"

    def reference_suffix(self, scope: ExecutionScope, kind: str) -> str:
        """Opaque, scope-derived suffix for a non-secret control-plane reference."""
        return hashlib.sha256(self._aad(scope, kind)).hexdigest()[:40]

    def fingerprint(self, payload: bytes) -> str:
        """Keyed fingerprint for idempotency of commands that carry a secret."""
        return hmac.new(self._mac_key, payload, hashlib.sha256).hexdigest()

    def write(
        self, *, scope: ExecutionScope, kind: str, document: Mapping[str, Any],
        version: int | None = None,
    ) -> None:
        """Seal ``document``; with ``version`` it becomes that immutable version.

        The caller writes a version only while it holds the database row lock that
        advanced the configuration to it, so no committed version is overwritten.
        """
        aad = self._aad(scope, kind, version)
        content = json.dumps(
            {"version": 1, "document": dict(document)},
            ensure_ascii=True, sort_keys=True, separators=(",", ":"),
        ).encode("ascii")
        if len(content) > _MAX_DOCUMENT_BYTES:
            raise FiscalSettingsVaultUnavailable("Fiscal settings document exceeds bound")
        nonce = secrets.token_bytes(12)
        sealed = _MAGIC + nonce + self._key.encrypt(nonce, content, aad)
        destination = self._path(scope, kind, version)
        if destination.is_symlink():
            raise FiscalSettingsVaultUnavailable("Fiscal settings destination is not trusted")
        descriptor, temporary = tempfile.mkstemp(
            dir=self._directory, prefix=".nfcore-settings-", suffix=".tmp",
        )
        try:
            with os.fdopen(descriptor, "wb") as output:
                if hasattr(os, "fchmod"):
                    os.fchmod(output.fileno(), 0o600)
                else:  # pragma: no cover - non-POSIX fallback
                    os.chmod(temporary, 0o600)
                output.write(sealed)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, destination)
            os.chmod(destination, 0o600)
        except OSError:
            raise FiscalSettingsVaultUnavailable("Fiscal settings were not stored") from None
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def discard(self, *, scope: ExecutionScope, kind: str, version: int) -> None:
        """Remove an uncommitted version after its transaction failed (best effort)."""
        path = self._path(scope, kind, version)
        try:
            if path.is_file() and not path.is_symlink():
                path.unlink()
        except OSError:
            pass  # an orphan version is never selected: the database did not commit it

    def read(
        self, *, scope: ExecutionScope, kind: str, version: int | None = None,
    ) -> dict[str, Any] | None:
        """None means nothing stored for this exact scope; corruption raises.

        With ``version`` (the one committed in the database) the immutable file of
        that version is read; version 0 means never committed. A version saved
        before versioning existed falls back to the unversioned file.
        """
        if version is not None:
            if type(version) is not int or version < 0:
                raise FiscalSettingsVaultUnavailable("Invalid fiscal settings version")
            if version == 0:
                return None
            versioned = self._path(scope, kind, version)
            if versioned.is_symlink():
                raise FiscalSettingsVaultUnavailable("Fiscal settings record is not trusted")
            if versioned.exists():
                return self._open(versioned, self._aad(scope, kind, version))
        return self._open(self._path(scope, kind, None), self._aad(scope, kind))

    def _open(self, path: Path, aad: bytes) -> dict[str, Any] | None:
        if path.is_symlink():
            raise FiscalSettingsVaultUnavailable("Fiscal settings record is not trusted")
        if not path.exists():
            return None
        try:
            if not path.is_file():
                raise ValueError
            with path.open("rb") as stream:
                sealed = stream.read(2 * _MAX_DOCUMENT_BYTES + 1)
            if not sealed.startswith(_MAGIC) or len(sealed) > 2 * _MAX_DOCUMENT_BYTES:
                raise ValueError
            plaintext = self._key.decrypt(sealed[5:17], sealed[17:], aad)
            record = json.loads(plaintext)
            if not isinstance(record, dict) or record.get("version") != 1:
                raise ValueError
            document = record.get("document")
            if not isinstance(document, dict):
                raise ValueError
            return document
        except (ValueError, TypeError, KeyError, json.JSONDecodeError, OSError, InvalidTag):
            raise FiscalSettingsVaultUnavailable(
                "Configuração fiscal indisponível ou inválida"
            ) from None

    def __repr__(self) -> str:
        return "<EncryptedFiscalSettingsVault redacted>"
