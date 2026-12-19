"""Opt-in internal fixture archive. No runtime transport or production composition."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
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
from kordena_fiscal.xml.esocial_schema import EsocialSandboxSchemas, _parse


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

        def aad(revision: int, proof: str, ref: str = source, event: str = code) -> bytes:
            label, dependencies = self.fixtures[ref]
            return json.dumps(
                [
                    "esocial/1",
                    store.scope.identity_material,
                    label,
                    ref,
                    event,
                    revision,
                    proof,
                    dependencies,
                ],
                separators=(",", ":"),
            ).encode()

        def fact(xml: bytes, tag: str) -> str:
            return str(_parse(xml).findtext(".//{*}" + tag) or "")

        issuer = fact(signed, "nrInsc")
        registrations = {e.text for e in _parse(signed).findall(".//{*}matricula")}
        matching: set[str] = set()
        pending = list(parents)
        visited: set[str] = set()
        codes: set[str] = set()
        while pending:
            parent = pending.pop()
            if parent in visited:
                continue
            if parent not in self.fixtures or parent == source:
                raise Conflict("ESOCIAL_PRECEDENCE")
            name, previous = self.fixtures[parent]
            stored = store.conn.execute(
                """
                SELECT source,code,parents,status,revision,proof,sealed FROM fm_dp_esocial
                WHERE logical_id=%s ORDER BY sequence_no DESC LIMIT 1""",
                (name,),
            ).fetchone()
            if (
                not stored
                or stored[0] != parent
                or stored[2] != digest(previous)
                or stored[3] != "simulated"
                or name == logical
            ):
                raise Conflict("ESOCIAL_PRECEDENCE")
            raw = bytes(stored[6])
            xml = AESGCM(self.key).decrypt(
                raw[:12], raw[12:], aad(stored[4], stored[5], parent, stored[1])
            )
            if sha256(xml).hexdigest() != stored[5] or fact(xml, "nrInsc") != issuer:
                raise Conflict("ESOCIAL_INTEGRITY")
            if (
                stored[1] == "S-2200"
                and fact(xml, "cpfTrab") == fact(signed, "cpfTrab")
                and fact(xml, "matricula") in registrations
            ):
                registrations.discard(fact(xml, "matricula"))
                matching.add("contract")
            if stored[1] == "S-1020" and fact(xml, "codLotacao") == fact(signed, "codLotacao"):
                matching.add("lotation")
            if stored[1] == "S-1200" and (
                fact(xml, "cpfTrab") == fact(signed, "cpfBenef")
                and fact(xml, "ideDmDev") == fact(signed, "ideDmDev")
                and fact(xml, "perApur") == fact(signed, "perRef")
                and _parse(xml).find(".//{*}infoPerAnt") is None
            ):
                matching.add("payment")
            if fact(xml, "perApur") == fact(signed, "perApur"):
                matching.add(stored[1])
            visited.add(parent)
            codes.add(stored[1])
            pending.extend(previous)
        required = {
            "S-2206": {"S-2200"},
            "S-2230": {"S-2200"},
            "S-2299": {"S-2200"},
            "S-1200": {"S-1010", "S-1020", "S-2200"},
            "S-1210": {"S-1200"},
        }.get(code, set())
        if (code != "S-1000" and "S-1000" not in codes) or not required.issubset(codes):
            raise Conflict("ESOCIAL_PRECEDENCE")
        if (
            code in {"S-2206", "S-2230", "S-2299", "S-1200"}
            and ("contract" not in matching or registrations)
            or code == "S-1200"
            and "lotation" not in matching
            or code == "S-1210"
            and "payment" not in matching
            or code == "S-1299"
            and any(
                fact(signed, tag) == "S" and predecessor not in matching
                for tag, predecessor in (("evtRemun", "S-1200"), ("evtPgtos", "S-1210"))
            )
        ):
            raise Conflict("ESOCIAL_PRECEDENCE")
        last = store.conn.execute(
            """SELECT source,revision,proof,sealed,code FROM fm_dp_esocial
            WHERE logical_id=%s ORDER BY sequence_no DESC LIMIT 1""",
            (logical,),
        ).fetchone()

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
            """SELECT status,receipt,proof,correlation FROM fm_dp_esocial
            WHERE source=%s AND code=%s ORDER BY sequence_no DESC LIMIT 1""",
            (source, code),
        ).fetchone()
        if not row or row[2] != sha256(signed).hexdigest():
            raise Conflict("ESOCIAL_INTEGRITY")
        if row[0] == "simulated":
            return dict(source=source, event=code, receipt=row[1], simulated=True)
        # A new HTTP correlation is not a new delivery. Replay with the exact
        # persisted enqueue scope, without relaxing the canonical outbox check.
        scope = replace(scope, correlation_id=row[3])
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
