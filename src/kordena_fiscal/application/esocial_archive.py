"""Opt-in internal fixture archive. No runtime transport or production composition."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from os import urandom
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from kordena_fiscal.application.esocial_sandbox import (
    enqueue_esocial_simulation,
    isolated_esocial_simulation_worker,
)
from kordena_fiscal.application.monthly_payroll import digest
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.signing.esocial_xmldsig import _material, verify_esocial_sandbox_xml
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault
from kordena_fiscal.xml.esocial_schema import EsocialSandboxSchemas


@dataclass(frozen=True)
class SyntheticPlan:
    """Trusted server fixture manifest. No keys, scopes or predecessors from HTTP."""

    key: bytes = field(repr=False)
    queue: FiscalUnitOfWorkFactory
    # Each pre-reviewed, scoped source maps to a logical event and exact parent sources.
    fixtures: dict[str, tuple[str, tuple[str, ...]]]
    certificate_sha256: str

    def _ready(self, store: Payroll) -> None:
        if (
            store.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or not store.scope.host_namespace
            or len(self.key) != 32
            or not store.conn.execute(
                "SELECT 1 WHERE row_security_active('fm_dp_esocial')"
            ).fetchone()
        ):
            raise Conflict("ESOCIAL_SANDBOX_REQUIRED")
        store.lock()

    def history(self, store: Payroll) -> list[dict[str, Any]]:
        self._ready(store)
        return [
            dict(
                event=code,
                source=src,
                revision=rev,
                xml_sha256=proof,
                status=status,
                receipt=receipt,
                recorded_at=at.isoformat(),
                simulated=True,
            )
            for code, src, rev, proof, status, receipt, at in store.conn.execute("""
                SELECT code,source,revision,proof,status,receipt,recorded_at
                FROM fm_dp_esocial ORDER BY sequence_no DESC LIMIT 200""")
        ]

    def archive(self, store: Payroll, source: str, code: str, signed: bytes) -> bytes:
        self._ready(store)
        if source not in self.fixtures:
            raise Conflict("ESOCIAL_FIXTURE_REQUIRED")
        logical, parents = self.fixtures[source]
        if not logical or (code != "S-1000" and not parents):
            raise Conflict("ESOCIAL_PRECEDENCE")
        for parent in parents:
            if (
                parent not in self.fixtures
                or not store.conn.execute(
                    """
                SELECT 1 FROM fm_dp_esocial WHERE source=%s AND status='simulated'
                AND revision=(SELECT max(revision) FROM fm_dp_esocial WHERE logical_id=%s)
                AND logical_id=%s""",
                    (parent, self.fixtures[parent][0], self.fixtures[parent][0]),
                ).fetchone()
            ):
                raise Conflict("ESOCIAL_PRECEDENCE")
        last = store.conn.execute(
            """SELECT source,revision,proof,sealed,code FROM fm_dp_esocial
            WHERE logical_id=%s ORDER BY sequence_no DESC LIMIT 1""",
            (logical,),
        ).fetchone()

        def aad(revision: int, proof: str) -> bytes:
            return json.dumps(
                [
                    "esocial/1",
                    store.scope.identity_material,
                    logical,
                    source,
                    code,
                    revision,
                    proof,
                    parents,
                ],
                separators=(",", ":"),
            ).encode()

        if last and last[0] == source:
            _, rev, proof, sealed, old_code = last
            raw = bytes(sealed)
            restored = AESGCM(self.key).decrypt(raw[:12], raw[12:], aad(rev, proof))
            if sha256(restored).hexdigest() != proof or old_code != code:
                raise Conflict("ESOCIAL_INTEGRITY")
            return restored
        if store.conn.execute("SELECT 1 FROM fm_dp_esocial WHERE source=%s", (source,)).fetchone():
            raise Conflict("STALE_PAYROLL_REFERENCE")
        revision = last[1] + 1 if last else 1
        nonce = urandom(12)
        proof = sha256(signed).hexdigest()
        sealed = nonce + AESGCM(self.key).encrypt(nonce, signed, aad(revision, proof))
        store.conn.execute(
            """INSERT INTO fm_dp_esocial
            (host,tenant,unit,environment,logical_id,source,revision,proof,sealed,code,actor,correlation,status,parents)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'stored',%s)""",
            (
                *store.scope.identity_material,
                logical,
                source,
                revision,
                proof,
                sealed,
                code,
                store.actor,
                store.scope.correlation_id,
                digest(parents),
            ),
        )
        return signed

    def simulate(
        self,
        store: Payroll,
        *,
        source: str,
        code: str,
        signed: bytes,
        issuer: str,
        vault: EncryptedA1Vault,
        schemas: EsocialSandboxSchemas,
        now: datetime,
    ) -> dict[str, Any]:
        from cryptography.hazmat.primitives import hashes

        self._ready(store)
        scope = store.scope
        _, cert = _material(vault.resolve(scope=scope, issuer_cnpj=issuer))
        if cert.fingerprint(hashes.SHA256()).hex() != self.certificate_sha256:
            raise Conflict("ESOCIAL_FIXTURE_REQUIRED")
        employer = ("1", issuer[:8])
        verify_esocial_sandbox_xml(
            code, signed, scope=scope, employer=employer, certificate=cert, schemas=schemas
        )
        row = store.conn.execute(
            """SELECT status,receipt,proof FROM fm_dp_esocial
            WHERE source=%s AND code=%s ORDER BY sequence_no DESC LIMIT 1""",
            (source, code),
        ).fetchone()
        if not row or row[2] != sha256(signed).hexdigest():
            raise Conflict("ESOCIAL_INTEGRITY")
        if row[0] == "simulated":
            return dict(source=source, event=code, receipt=row[1], simulated=True)
        item = enqueue_esocial_simulation(
            self.queue,
            scope=scope,
            code=code,
            signed_xml=signed,
            employer=employer,
            certificate=cert,
            schemas=schemas,
            now=now,
        )
        isolated_esocial_simulation_worker(self.queue, scope=scope).run_once(now=now)
        with self.queue() as uow:
            entry = uow.outbox.get(item.entry.entry_id)
            if (
                not entry
                or entry.scope.identity_material != scope.identity_material
                or entry.completion_reference != "simulated-esocial:" + item.entry.entry_id
            ):
                raise Conflict("ESOCIAL_SIMULATION_PENDING")
            receipt = entry.completion_reference
        store.conn.execute(
            """INSERT INTO fm_dp_esocial
            (host,tenant,unit,environment,logical_id,source,revision,proof,sealed,code,
            actor,correlation,status,receipt,parents)
            SELECT host,tenant,unit,environment,logical_id,source,revision,proof,sealed,code,
            %s,%s,'simulated',%s,parents FROM fm_dp_esocial WHERE source=%s AND status='stored'""",
            (store.actor, scope.correlation_id, receipt, source),
        )
        return dict(source=source, event=code, receipt=receipt, simulated=True)
