"""ERP-12C sandbox. OData v4 evidence and ERP-06 delivery. No live SAP client."""

from __future__ import annotations

import hashlib
import json
import re
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from importlib.resources import files
from typing import Any, Protocol
from xml.etree import ElementTree

from kordena_fiscal.control_plane.webhook_policy import normalize_webhook_url
from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress, ErpIngressReceipt
from kordena_fiscal.integrations.erp_installation_authority import ErpSandboxInstallationAuthority
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
)
from kordena_fiscal.security.s2s import WebhookSecurity


class Review(ErpContractError):
    """Unsupported or ambiguous deployment evidence."""


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for k, v in pairs:
        if k in data:
            raise Review("Duplicate field")
        data[k] = v
    return data


def _invalid(value: str) -> None:
    raise Review("Nonfinite number")


def decode(raw: bytes) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= 524288:
        raise Review("Invalid entity size")
    try:
        data = json.loads(
            raw.decode(), object_pairs_hook=_unique, parse_float=Decimal, parse_constant=_invalid
        )
        if isinstance(data, dict) and not any(k == "error" or "nextLink" in k for k in data):
            return data
    except (ValueError, ArithmeticError, RecursionError):
        pass
    raise Review("Invalid or partial entity")


@dataclass(frozen=True, slots=True)
class Deployment:
    hostname: str
    account: str
    branch: str
    release: str
    build: str
    edition: str
    metadata_sha256: str
    principal: str
    vault_revision: int

    def validate(self) -> None:
        url = f"https://{self.hostname}/metadata"
        if (
            normalize_webhook_url(url)[0] != url
            or normalize_webhook_url(url)[1] != self.hostname
            or not all(
                re.fullmatch(r"[A-Za-z0-9._-]{1,64}", v)
                for v in (self.account, self.branch, self.build, self.principal)
            )
            or not re.fullmatch("[0-9a-f]{64}", self.metadata_sha256)
            or type(self.vault_revision) is not int
            or self.vault_revision < 1
        ):
            raise Review("Invalid deployment")


@dataclass(frozen=True, slots=True)
class Attestation:
    """Supplied by a trusted verifier, never parsed from business JSON."""

    selection: ErpInstallationSelection
    deployment: Deployment
    method: str
    issued: datetime
    expires: datetime
    resource: str
    tls_verified: bool
    write_allowed: bool = False
    csrf_verified: bool = False
    # Trusted complete, accepted items and gross = net, without adjustments.
    verified_sale_sha256: str | None = None


class Authority(Protocol):
    def verify(self, selection: ErpInstallationSelection, resource: str) -> Attestation: ...


class Simulator(Protocol):
    def read(self, resource: str) -> tuple[int, bytes]: ...
    def patch(self, resource: str, etag: str, body: bytes) -> int: ...


class Installation(ErpSandboxInstallationAuthority, ABC):
    _error = Review
    source: str
    manifest: str
    entity_set: str
    kind: str
    method: str
    edit_field: str
    limit: int
    requirements: dict[str, dict[str, str]]

    @classmethod
    def registry(cls) -> ErpConnectorRegistry:
        root = files("kordena_fiscal.integrations").joinpath("erp_contracts")
        ref = cls._namespace + "-reviewed-subset"
        if sha(root.joinpath(ref + ".json").read_bytes()) != cls.source:
            raise Review("Source contract changed")
        return ErpConnectorRegistry(
            [(root.joinpath(cls._namespace + "-sandbox.json").read_bytes(), cls.manifest)],
            approved_source_contracts={ref: cls.source},
        )

    def _registry(self) -> ErpConnectorRegistry:
        return self.registry()

    @classmethod
    def metadata(cls, profile: Deployment, raw: bytes) -> None:
        profile.validate()
        if not 0 < len(raw) <= 2097152 or sha(raw) != profile.metadata_sha256:
            raise Review("Metadata pin differs")
        try:
            xml = raw.decode("utf-8")
            if "<!" in xml or "\x00" in xml:
                raise Review("Unsupported XML declaration")
            root = ElementTree.fromstring(xml)
        except (ValueError, ElementTree.ParseError):
            raise Review("Invalid metadata") from None
        ns = "{http://docs.oasis-open.org/odata/ns/edm}"
        if (
            root.tag != "{http://docs.oasis-open.org/odata/ns/edmx}Edmx"
            or root.get("Version") != "4.0"
        ):
            raise Review("Only OData 4.0")
        for name, fields in cls.requirements.items():
            sets = [v for v in root.iter(ns + "EntitySet") if v.get("Name") == name]
            if len(sets) != 1:
                raise Review("Entity set missing or ambiguous")
            types = [
                t
                for s in root.iter(ns + "Schema")
                for t in s.findall(ns + "EntityType")
                if f"{s.get('Namespace')}.{t.get('Name')}" == sets[0].get("EntityType")
            ]
            if len(types) != 1:
                raise Review("Type not resolved")
            props = types[0].findall(ns + "Property")
            actual = {v.get("Name"): v.get("Type") for v in props}
            if len(actual) != len(props) or any(actual.get(k) != v for k, v in fields.items()):
                raise Review("Required field type differs")

    @classmethod
    @abstractmethod
    def path(cls, profile: Deployment, identifier: str) -> str: ...

    @classmethod
    @abstractmethod
    def facts(
        cls, row: dict[str, Any], profile: Deployment, identifier: str, competence: str
    ) -> dict[str, Any]: ...

    def configure(
        self,
        binding: ErpInstallationBinding,
        *,
        profile: Deployment,
        metadata: bytes,
        identifier: str,
        active: bool,
        expected_revision: int,
        session_token: str,
        csrf_token: str,
        approval: tuple[str, str] | None = None,
    ) -> ErpInstallationSelection:
        self.metadata(profile, metadata)
        if (
            binding.external_account_id != profile.account
            or binding.external_branch_id != profile.branch
            or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            raise Review("Foreign SAP installation")
        self.path(profile, identifier)
        return self._change(
            binding,
            frozenset({"read-" + self.kind}),
            active=active,
            expected_revision=expected_revision,
            session_token=session_token,
            csrf_token=csrf_token,
            metadata={
                "deployment": asdict(profile),
                "identifier": identifier,
                "approval": list(approval) if approval is not None else None,
            },
        )

    def _validate_metadata(
        self, row: Mapping[str, object], selection: ErpInstallationSelection
    ) -> None:
        grant = row.get("grant")
        if (
            not isinstance(grant, dict)
            or selection.manifest_sha256 != self.manifest
            or selection.enabled_operations != frozenset({"read-" + self.kind})
        ):
            raise Review("Missing SAP grant")
        profile = Deployment(**grant["deployment"])
        profile.validate()
        if (
            profile.account != selection.binding.external_account_id
            or profile.branch != selection.binding.external_branch_id
        ):
            raise Review("Account differs")
        self.path(profile, grant["identifier"])
        a = grant["approval"]
        if a is not None and (
            not isinstance(a, list)
            or len(a) != 2
            or not all(isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v) for v in a)
        ):
            raise Review("Invalid approval")

    def check(
        self,
        s: ErpInstallationSelection,
        p: Deployment,
        identifier: str,
        consume: tuple[str, str] | None = None,
    ) -> datetime:
        scope = s.binding.scope
        with self._factory() as uow:
            if self.resolve_active_in_transaction(scope, uow) != s:
                raise Review("Consent revoked or changed")
            row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
            g = row.get("grant") if row else None
            if (
                not isinstance(g, dict)
                or g["deployment"] != asdict(p)
                or g["identifier"] != identifier
            ):
                raise Review("Resource not approved")
            if consume is not None:
                if g["approval"] != list(consume):
                    raise Review("Return not authorized")
                proof = {"revision": s.configuration_revision, "hashes": list(consume)}
                digest = sha(canonical_erp_json(proof))
                key = self._namespace + "-patch-" + digest
                if uow.commercial.reserve_configuration_command(scope, key, digest) is not None:
                    raise Review("Approval already consumed")
                uow.commercial.complete_configuration_command(scope, key, proof)
                uow.commit()
            return self._now(scope)


@dataclass(frozen=True, slots=True)
class Capture:
    install: Installation
    selection: ErpInstallationSelection
    deployment: Deployment
    identifier: str
    verifier: Authority
    simulator: Simulator

    def authorize(self, write: bool = False, raw: bytes | None = None) -> str:
        d = self.deployment
        path = self.install.path(d, self.identifier)
        url = f"https://{d.hostname}{path}"
        proof = self.verifier.verify(self.selection, url)
        now = self.install.check(self.selection, d, self.identifier)
        if (
            not isinstance(proof, Attestation)
            or (
                raw is not None
                and self.install.kind == "sale"
                and proof.verified_sale_sha256 != sha(raw)
            )
            or proof.resource != url
            or proof.deployment != d
            or proof.selection != self.selection
            or proof.method != self.install.method
            or proof.tls_verified is not True
            or proof.issued.utcoffset() is None
            or proof.expires.utcoffset() is None
            or not proof.issued <= now < proof.expires
            or (write and (proof.write_allowed is not True or proof.csrf_verified is not True))
        ):
            raise Review("SAP authorization or deployment evidence differs")
        return url

    def read(self, competence: str) -> tuple[bytes, dict[str, Any], dict[str, Any]]:
        url = self.authorize()
        try:
            status, raw = self.simulator.read(url)
        except OSError:
            raise Review("Read unavailable") from None
        if status != 200:
            raise Review("Provider denied read")
        row = decode(raw)
        try:
            facts = self.install.facts(row, self.deployment, self.identifier, competence)
        except (ValueError, KeyError, TypeError, ArithmeticError):
            raise Review("Unverified business facts") from None
        self.authorize(raw=raw)
        return raw, row, facts

    def collect(
        self,
        runtime: ErpConnectorRuntime,
        ingress: ErpDurableIngress,
        security: WebhookSecurity,
        *,
        captured_at: datetime,
        observed_at: datetime,
        request_id: str,
        competence: str,
    ) -> ErpIngressReceipt:
        b = self.selection.binding
        op = "read-" + self.install.kind
        resolved = runtime.resolve_facts(b.scope, b.installation_id, op)
        if (
            resolved.selection != self.selection
            or captured_at.utcoffset() is None
            or observed_at.utcoffset() is None
            or captured_at > observed_at
        ):
            raise Review("Invalid collection context")
        raw, _, facts = self.read(competence)
        record = {"kind": self.install.kind, "facts": facts}
        wire = canonical_erp_json(
            {
                "contract_version": "nfcore.erp-facts/v1",
                "scope": b.scope_claims(),
                "source": {
                    **b.source_claims(),
                    "external_id": self.identifier,
                    "source_sha256": sha(raw),
                    "source_version": sha(
                        canonical_erp_json([self.deployment.metadata_sha256, sha(raw)])
                    ),
                    "occurred_at": captured_at.isoformat(),
                    "observed_at": observed_at.isoformat(),
                },
                "correlation_id": b.scope.correlation_id,
                "causation_id": None,
                "competence": competence,
                "delivery": {"mode": "api", "request_id": request_id},
                "record": record,
                "facts_sha256": erp_facts_digest(record),
            }
        )
        validate_erp_ingress(wire, b)
        self.authorize()
        return ingress.receive(
            b.scope,
            b.installation_id,
            op,
            wire,
            security.sign(wire, now=observed_at),
            now=observed_at,
            expected_delivery_mode="api",
            expected_resolution=resolved,
        )

    def patch(self, value: str, competence: str) -> bytes:
        if (
            not isinstance(value, str)
            or not re.fullmatch(r"[A-Za-z0-9 ._-]+", value)
            or not (value.strip() == value and len(value) <= self.install.limit)
        ):
            raise Review("Unsupported return")
        field = self.install.edit_field
        body = canonical_erp_json({field: value})
        raw, row, facts = self.read(competence)
        etag = row.get("@odata.etag")
        if not isinstance(etag, str) or not re.fullmatch(r'(?:W/)?"[A-Za-z0-9._:-]{1,120}"', etag):
            raise Review("Missing exact ETag")
        if row.get(field) == value:
            return raw
        self.authorize(True)
        self.install.check(self.selection, self.deployment, self.identifier, (sha(raw), sha(body)))
        url = self.authorize(True)
        try:
            status = self.simulator.patch(url, etag, body)
            if status != 204:
                raise Review("Return not acknowledged")
        except OSError:
            pass
        after, current, new_facts = self.read(competence)
        if (
            current.get(field) != value
            or new_facts != facts
            or not isinstance(current.get("@odata.etag"), str)
            or not re.fullmatch(r'(?:W/)?"[A-Za-z0-9._:-]{1,120}"', current["@odata.etag"])
            or current["@odata.etag"] == etag
            or {k: v for k, v in current.items() if k not in {field, "@odata.etag"}}
            != {k: v for k, v in row.items() if k not in {field, "@odata.etag"}}
        ):
            raise Review("Uncertain return, reconcile without replay")
        return after
