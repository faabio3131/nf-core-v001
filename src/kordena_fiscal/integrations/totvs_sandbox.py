"""ERP-12B. Scoped internal TOTVS contract. No live transport or fiscal writes."""

from __future__ import annotations

import hashlib
import json
import re
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from importlib.resources import files
from typing import Any, Protocol

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_credentials import (
    ErpCredentialGrant,
    ErpCredentialMethod,
    ErpPreparedCredential,
)
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress, ErpIngressReceipt
from kordena_fiscal.integrations.erp_installation_authority import ErpSandboxInstallationAuthority
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWork
from kordena_fiscal.security.s2s import WebhookSecurity

OPERATION = "read-partner"


class ReviewRequired(ErpContractError):
    """Reject an unverified installation, wire identity or business fact."""


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for k, v in pairs:
        if k in result:
            raise ReviewRequired("Duplicate key")
        result[k] = v
    return result


def invalid(value: str) -> None:
    raise ReviewRequired("Nonfinite JSON")


def object_only(raw: bytes) -> dict[str, Any]:
    if type(raw) is not bytes or not 0 < len(raw) <= 262144:
        raise ReviewRequired("Response size invalid")
    try:
        value = json.loads(raw.decode(), object_pairs_hook=unique, parse_constant=invalid)
        if isinstance(value, dict):
            return value
    except (ValueError, RecursionError):
        pass
    raise ReviewRequired("Response encoding invalid")


@dataclass(frozen=True, slots=True)
class Profile:
    key: ErpConnectorKey
    hostname: str
    account: str
    branch: str
    build: str
    module: str
    contract_sha256: str
    issuer: str
    audience: str
    scope: str

    def fingerprint(self) -> str:
        if (
            not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,180}\.[a-z]{2,24}", self.hostname)
            or ".." in self.hostname
            or not re.fullmatch("[0-9a-f]{64}", self.contract_sha256)
            or self.contract_sha256 == "0" * 64
            or not all(
                re.fullmatch("[a-zA-Z0-9_.:-]{1,100}", x)
                for x in (
                    self.account,
                    self.branch,
                    self.build,
                    self.module,
                    self.audience,
                    self.scope,
                )
            )
            or not re.fullmatch(r"https://[a-z0-9.-]+", self.issuer)
        ):
            raise ReviewRequired("Deployment metadata invalid")
        return digest(canonical_erp_json(asdict(self)))


@dataclass(frozen=True, slots=True)
class Proof:
    selection: ErpInstallationSelection
    profile: Profile
    document: str
    customer: str
    response_sha256: str


class Simulator(Protocol):
    def get(self, url: str, params: dict[str, str]) -> tuple[int, bytes]: ...
    def submit(self, method: str, url: str, body: bytes) -> int: ...


class Evidence(Protocol):
    def verify(self, selection: ErpInstallationSelection, customer: str, raw: bytes) -> Proof: ...


class Installation(ErpSandboxInstallationAuthority, ABC):
    manifest: str
    source: str
    resource: str
    verb: str
    alias: str
    return_fields: frozenset[str]
    limit: int

    @classmethod
    def registry(cls) -> ErpConnectorRegistry:
        root = files("kordena_fiscal.integrations").joinpath("erp_contracts")
        ref = cls.resource + "-reviewed-subset"
        if digest(root.joinpath(ref + ".json").read_bytes()) != cls.source:
            raise ReviewRequired("Source contract differs")
        return ErpConnectorRegistry(
            [(root.joinpath(cls.resource + "-sandbox.json").read_bytes(), cls.manifest)],
            approved_source_contracts={ref: cls.source},
        )

    def _registry(self) -> ErpConnectorRegistry:
        return self.registry()

    _error = ReviewRequired

    @classmethod
    @abstractmethod
    def route(cls, profile: Profile, customer: str) -> tuple[str, dict[str, str]]: ...

    @classmethod
    @abstractmethod
    def customer(cls, row: dict[str, Any], proof: Proof) -> str: ...

    def configure(
        self,
        binding: ErpInstallationBinding,
        *,
        profile: Profile,
        customer: str,
        active: bool,
        expected_revision: int,
        session_token: str,
        csrf_token: str,
        workload_id: str,
        caller_id: str,
        valid_from: datetime,
        expires_at: datetime,
        secret_revision: int,
        canonical_version: str,
        approval: tuple[str, str] | None = None,
    ) -> ErpInstallationSelection:
        if (
            profile.key != self._provider_key
            or binding.external_account_id != profile.account
            or binding.external_branch_id != profile.branch
        ):
            raise ReviewRequired("Product, account or branch mismatch")
        self.route(profile, customer)
        return self._change(
            binding,
            frozenset({OPERATION}),
            active=active,
            expected_revision=expected_revision,
            session_token=session_token,
            csrf_token=csrf_token,
            metadata={
                "profile": asdict(profile),
                "customer": customer,
                "workload": workload_id,
                "caller": caller_id,
                "from": valid_from.isoformat(),
                "until": expires_at.isoformat(),
                "secret": secret_revision,
                "version": canonical_version,
                "approval": list(approval) if approval is not None else None,
            },
        )

    def _grant(
        self, row: Mapping[str, object], selection: ErpInstallationSelection, operation: str
    ) -> ErpCredentialGrant:
        g = row.get("grant")
        if (
            not isinstance(g, dict)
            or operation != OPERATION
            or selection.enabled_operations != frozenset({OPERATION})
        ):
            raise ReviewRequired("Missing operation grant")
        data = dict(g["profile"])
        profile = Profile(key=ErpConnectorKey(**data.pop("key")), **data)
        b = selection.binding
        if (
            profile.key != self._provider_key
            or b.external_account_id != profile.account
            or b.external_branch_id != profile.branch
        ):
            raise ReviewRequired("Installation differs")
        approval = g.get("approval")
        if approval is not None and (
            not isinstance(approval, list)
            or len(approval) != 2
            or any(not isinstance(x, str) or not re.fullmatch("[a-f0-9]{64}", x) for x in approval)
        ):
            raise ReviewRequired("Invalid approval")
        profile.fingerprint()
        url, _ = self.route(profile, g["customer"])
        scopes = frozenset({profile.scope})
        return ErpCredentialGrant(
            selection=selection,
            operation_id=operation,
            method=ErpCredentialMethod.OAUTH2,
            workload_id=g["workload"],
            caller_id=g["caller"],
            consent_reference=selection.configuration_reference,
            consent_revision=selection.configuration_revision,
            required_scopes=scopes,
            consented_scopes=scopes,
            consent_active=selection.active,
            valid_from=datetime.fromisoformat(g["from"]),
            expires_at=datetime.fromisoformat(g["until"]),
            secret_revision=g["secret"],
            canonical_version=g["version"],
            destination_url=url,
            issuer=profile.issuer,
            audience=profile.audience,
        )

    def _validate_metadata(
        self, row: Mapping[str, object], selection: ErpInstallationSelection
    ) -> None:
        if not selection.enabled_operations:
            raise ReviewRequired("Missing TOTVS operation")
        for operation in selection.enabled_operations:
            self._grant(row, selection, operation)

    def resolve_active_in_transaction(
        self, scope: ExecutionScope, uow: FiscalUnitOfWork
    ) -> ErpInstallationSelection | None:
        selected = super().resolve_active_in_transaction(scope, uow)
        row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
        if selected is None or row is None:
            return None
        for op in selected.enabled_operations:
            self._grant(row, selected, op).assert_consent(self._now(scope))
        return selected

    def current(
        self, selection: ErpInstallationSelection, operation_id: str
    ) -> ErpCredentialGrant | None:
        scope = selection.binding.scope
        with self._factory() as uow:
            if self.resolve_active_in_transaction(scope, uow) != selection:
                return None
            row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
            return self._grant(row, selection, operation_id) if row else None

    def consume(self, selection: ErpInstallationSelection, snapshot: str, body: str) -> None:
        scope = selection.binding.scope
        with self._factory() as uow:
            if self.resolve_active_in_transaction(scope, uow) != selection:
                raise ReviewRequired("Installation changed")
            row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
            g = row.get("grant") if row else None
            if not isinstance(g, dict) or g.get("approval") != [snapshot, body]:
                raise ReviewRequired("Exact approval required")
            proof = {
                "revision": selection.configuration_revision,
                "snapshot": snapshot,
                "body": body,
            }
            digest = hashlib.sha256(canonical_erp_json(proof)).hexdigest()
            key = self._namespace + "-return-" + digest
            if uow.commercial.reserve_configuration_command(scope, key, digest) is not None:
                raise ReviewRequired("Already consumed")
            uow.commercial.complete_configuration_command(scope, key, proof)
            uow.commit()

    def check(
        self,
        selection: ErpInstallationSelection,
        profile: Profile,
        customer: str,
        credential: ErpPreparedCredential,
    ) -> tuple[str, dict[str, str]]:
        scope = selection.binding.scope
        if (
            scope.environment is not FiscalEnvironment.HOMOLOGATION
            or selection.manifest_sha256 != self.manifest
            or profile.key != self._provider_key
        ):
            raise ReviewRequired("Wrong sandbox")
        with self._factory() as uow:
            if self.resolve_active_in_transaction(scope, uow) != selection:
                raise ReviewRequired("Installation revoked")
            row = uow.commercial.configuration_receipt(scope, self._receipt_key(scope))
            g = row.get("grant") if row else None
            if (
                not isinstance(g, dict)
                or g["profile"] != asdict(profile)
                or g["customer"] != customer
            ):
                raise ReviewRequired("Customer or deployment changed")
        url, params = self.route(profile, customer)
        credential.assert_oauth_operation(selection, OPERATION, url, frozenset({profile.scope}))
        return url, params


@dataclass(frozen=True, slots=True)
class Capture:
    authority: Installation
    selection: ErpInstallationSelection
    profile: Profile
    customer_id: str

    def read(
        self, key: ErpPreparedCredential, service: Simulator, evidence: Evidence
    ) -> tuple[bytes, Proof, str]:
        url, params = self.authority.check(self.selection, self.profile, self.customer_id, key)
        try:
            status, raw = service.get(url, params)
        except OSError:
            raise ReviewRequired("Read unavailable, no cursor change") from None
        if status != 200:
            raise ReviewRequired("Provider denied read")
        row = object_only(raw)
        proof = evidence.verify(self.selection, self.customer_id, raw)
        if (
            not isinstance(proof, Proof)
            or proof.selection != self.selection
            or proof.profile != self.profile
            or proof.customer != self.customer_id
            or proof.response_sha256 != digest(raw)
            or not re.fullmatch(r"[0-9]{11}|[0-9]{14}", proof.document)
        ):
            raise ReviewRequired("Independent account or identity proof differs")
        name = self.authority.customer(row, proof)
        if not isinstance(name, str) or not name.strip() or not name.isprintable():
            raise ReviewRequired("Missing customer name")
        self.authority.check(self.selection, self.profile, self.customer_id, key)
        return raw, proof, name.strip()

    def collect(
        self,
        key: ErpPreparedCredential,
        service: Simulator,
        evidence: Evidence,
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
        resolved = runtime.resolve_facts(b.scope, b.installation_id, OPERATION)
        if (
            self.selection != resolved.selection
            or captured_at.utcoffset() is None
            or observed_at.utcoffset() is None
            or captured_at > observed_at
        ):
            raise ReviewRequired("Invalid scope or capture time")
        raw, proof, name = self.read(key, service, evidence)
        record = {
            "kind": "partner",
            "facts": {
                "role": "customer",
                "name": name,
                "document": {
                    "value": proof.document,
                    "kind": "cpf" if len(proof.document) == 11 else "cnpj",
                },
            },
        }
        wire = canonical_erp_json(
            {
                "contract_version": "nfcore.erp-facts/v1",
                "scope": b.scope_claims(),
                "source": {
                    **b.source_claims(),
                    "external_id": self.customer_id,
                    "source_sha256": digest(raw),
                    "source_version": digest(
                        canonical_erp_json(
                            [self.profile.fingerprint(), digest(raw), erp_facts_digest(record)]
                        )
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
        self.authority.check(self.selection, self.profile, self.customer_id, key)
        return ingress.receive(
            b.scope,
            b.installation_id,
            OPERATION,
            wire,
            security.sign(wire, now=observed_at),
            now=observed_at,
            expected_delivery_mode="api",
            expected_resolution=resolved,
        )

    def return_alias(
        self, key: ErpPreparedCredential, service: Simulator, evidence: Evidence, alias: str
    ) -> bytes:
        """Internal simulation only. Never transmit a GET credential to a writer."""
        raw, proof, _ = self.read(key, service, evidence)
        before = object_only(raw)
        if frozenset(before) != self.authority.return_fields:
            raise ReviewRequired("Return shape differs from pinned sandbox contract")
        field = self.authority.alias
        if not (
            isinstance(alias, str)
            and alias.strip() == alias
            and alias.isprintable()
            and 0 < len(alias) <= self.authority.limit
            and isinstance(before.get(field), str)
        ):
            raise ReviewRequired("Unsupported alias")
        if before[field] == alias:
            return raw
        wanted = {**before, field: alias}
        body = canonical_erp_json(wanted)
        url, _ = self.authority.check(self.selection, self.profile, self.customer_id, key)
        self.authority.consume(self.selection, digest(raw), digest(body))
        self.authority.check(self.selection, self.profile, self.customer_id, key)
        try:
            status = service.submit(self.authority.verb, url, body)
            if status not in {200, 204}:
                raise ReviewRequired("Return unconfirmed, reconcile only")
        except OSError:
            pass
        after, current, _ = self.read(key, service, evidence)
        if current.document != proof.document or canonical_erp_json(object_only(after)) != body:
            raise ReviewRequired("Ambiguous return, no automatic resubmit")
        return after
