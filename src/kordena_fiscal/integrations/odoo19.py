"""ERP-12A. Odoo 19.0 Custom JSON-2. No live transport or fiscal writes."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import lru_cache
from importlib.resources import files
from typing import Any, Protocol

from kordena_fiscal.connectors.erp_pme import (
    ConnectorValidationError,
    _document,
)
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

KEY = ErpConnectorKey("odoo", "Odoo Custom", "19.0")
SOURCE = "5e617955aeb9dcc350cb612ac44d49f5e05efe212bc81c86a2a816bb4890752c"
MANIFEST = "e7d0c49bf14c53d134899f9e4d43eb3d1d6247b91b44ae04bf08810726a68444"
OPERATION = "read-product"


class ReviewRequired(ErpContractError):
    """No inferred fiscal fields or implicit acceptance of provider changes."""


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def sandbox_registry() -> ErpConnectorRegistry:
    root = files("kordena_fiscal.integrations").joinpath("erp_contracts")
    source = root.joinpath("odoo19-reviewed-subset.json").read_bytes()
    if _sha(source) != SOURCE:
        raise ReviewRequired("Odoo Custom reviewed documentation digest differs")
    return ErpConnectorRegistry(
        [(root.joinpath("odoo19-sandbox.json").read_bytes(), MANIFEST)],
        approved_source_contracts={"odoo19-reviewed-subset": SOURCE},
    )


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ReviewRequired("Duplicate field")
        result[key] = value
    return result


def _invalid(value: str) -> None:
    raise ReviewRequired("Nonfinite number")


MODELS = {
    "company": "res.company",
    "partner": "res.partner",
    "product": "product.product",
    "sale": "sale.order",
}
FIELDS = {
    "company": ["name", "vat", "country_id"],
    "partner": ["company_id", "name", "vat", "customer_rank", "supplier_rank"],
    "product": ["company_id", "name", "default_code", "uom_id", "active"],
    "sale": [
        "company_id",
        "partner_id",
        "currency_id",
        "date_order",
        "state",
        "order_line",
        "amount_untaxed",
        "amount_tax",
        "amount_total",
    ],
}


def positive(n: object) -> int:
    if type(n) is not int or not 0 < n <= 2147483647:
        raise ReviewRequired("Invalid Odoo record ID")
    return n


def link(v: object) -> tuple[int, str]:
    if not isinstance(v, list) or len(v) != 2 or not isinstance(v[1], str) or not v[1].strip():
        raise ReviewRequired("Missing many2one relation")
    return positive(v[0]), v[1].strip()


@dataclass(frozen=True, slots=True)
class Profile:
    host: str
    database: str
    company: int
    doc_sha256: str
    version: str = "19.0"
    edition: str = "Custom"
    modules: tuple[str, ...] = ("account", "l10n_br", "product", "sale")

    def validate(self) -> None:
        positive(self.company)
        if (
            self.version != "19.0"
            or self.edition != "Custom"
            or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,60}[a-z0-9])?\.odoo\.com", self.host)
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", self.database)
            or not re.fullmatch("[0-9a-f]{64}", self.doc_sha256)
            or not {"account", "l10n_br", "product", "sale"}.issubset(self.modules)
            or tuple(sorted(set(self.modules))) != self.modules
        ):
            raise ReviewRequired("Odoo deployment contract differs")

    def url(self, kind: str, method: str = "read") -> str:
        self.validate()
        if kind not in MODELS or (method != "read" and (kind, method) != ("product", "write")):
            raise ReviewRequired("Unapproved JSON-2 route")
        return f"https://{self.host}/json/2/{MODELS[kind]}/{method}"

    def fingerprint(self) -> str:
        self.validate()
        return _sha(
            canonical_erp_json(
                [
                    self.host,
                    self.database,
                    self.company,
                    self.doc_sha256,
                    self.version,
                    self.edition,
                    list(self.modules),
                ]
            )
        )


def payload(profile: Profile, kind: str, record: int, sku: str | None = None) -> bytes:
    profile.url(kind, "read" if sku is None else "write")
    if kind == "company" and record != profile.company:
        raise ReviewRequired("Company differs")
    args: dict[str, Any] = {
        "ids": [positive(record)],
        "context": {"allowed_company_ids": [profile.company]},
    }
    if sku is None:
        args["fields"] = list(FIELDS[kind])
    else:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", sku):
            raise ReviewRequired("Invalid SKU")
        args["vals"] = {"default_code": sku}
    return canonical_erp_json(args)


def decode(raw: bytes, record: int) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= 524288:
        raise ReviewRequired("Invalid Odoo response size")
    try:
        rows = json.loads(
            raw.decode(), object_pairs_hook=_unique, parse_constant=_invalid, parse_float=Decimal
        )
        if (
            isinstance(rows, list)
            and len(rows) == 1
            and isinstance(rows[0], dict)
            and positive(rows[0].get("id")) == positive(record)
        ):
            row: dict[str, Any] = rows[0]
            return row
    except (ValueError, RecursionError, ArithmeticError):
        pass
    raise ReviewRequired("Odoo read identity or encoding invalid")


def number(value: object) -> Decimal:
    if type(value) not in (int, Decimal):
        raise ReviewRequired("Expected exact numeric value")
    n = Decimal(str(value))
    exp = n.as_tuple().exponent
    if not isinstance(exp, int) or not -8 <= exp <= 12 or not 0 <= n <= 10**12:
        raise ReviewRequired("Amount outside supported range")
    return n


def minor(value: object) -> int:
    n = number(value) * 100
    if n != int(n):
        raise ReviewRequired("Unreconciled cents")
    return int(n)


def field(v: object) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ReviewRequired("Required field missing")
    return v.strip()


def facts(
    binding: ErpInstallationBinding,
    profile: Profile,
    kind: str,
    row: dict[str, Any],
    competence: str,
    lines: tuple[bytes, ...],
) -> dict[str, Any]:
    if kind == "company":
        if (
            row["id"] != profile.company
            or _document(row["vat"]) != binding.external_company_id
            or link(row["country_id"])[1] not in {"Brasil", "Brazil"}
        ):
            raise ReviewRequired("Brazilian company mismatch")
        return {"cnpj": binding.external_company_id, "legal_name": field(row["name"])}
    if link(row["company_id"])[0] != profile.company:
        raise ReviewRequired("Shared or foreign resource")
    if kind == "product" and row["active"] is True:
        return {
            "sku": field(row["default_code"]),
            "description": field(row["name"]),
            "unit": link(row["uom_id"])[1],
        }
    if kind == "partner":
        document = _document(row["vat"])
        ranks = (row["customer_rank"], row["supplier_rank"])
        if any(type(x) is not int or x < 0 for x in ranks):
            raise ReviewRequired("Invalid partner role")
        role = {(True, True): "both", (True, False): "customer", (False, True): "supplier"}[
            (ranks[0] > 0, ranks[1] > 0)
        ]
        return {
            "name": field(row["name"]),
            "role": role,
            "document": {"kind": {11: "cpf", 14: "cnpj"}[len(document)], "value": document},
        }
    if (
        kind != "sale"
        or row["state"] != "sale"
        or link(row["currency_id"])[1] != "BRL"
        or datetime.strptime(row["date_order"], "%Y-%m-%d %H:%M:%S").strftime("%Y-%m") != competence
        or not isinstance(row["order_line"], list)
        or not 1 <= len(lines) <= 100
        or len(row["order_line"]) != len(lines)
        or len(set(row["order_line"])) != len(lines)
        or minor(row["amount_tax"]) != 0
    ):
        raise ReviewRequired("Unsupported or incomplete sale")
    items = []
    for lid, raw in zip(row["order_line"], lines, strict=True):
        detail = decode(raw, positive(lid))
        if (
            link(detail["order_id"])[0] != row["id"]
            or link(detail["company_id"])[0] != profile.company
            or number(detail["discount"]) != 0
        ):
            raise ReviewRequired("Order line not supported")
        qty = number(detail["product_uom_qty"])
        price = number(detail["price_unit"])
        with localcontext() as ctx:
            ctx.prec = 60
            gross = int((qty * price * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        if gross != minor(detail["price_subtotal"]):
            raise ReviewRequired("Unreconciled order line")
        items.append(
            {
                "line_id": str(lid),
                "product_external_id": str(link(detail["product_id"])[0]),
                "quantity": format(qty, "f"),
                "unit": link(detail["product_uom_id"])[1],
                "unit_price": format(price, "f"),
                "gross_minor": gross,
            }
        )
    return {
        "partner_external_id": str(link(row["partner_id"])[0]),
        "currency": "BRL",
        "lines": items,
        "payment_external_ids": [],
        "totals": {
            "items_minor": minor(row["amount_untaxed"]),
            "freight_minor": 0,
            "discount_minor": 0,
            "other_minor": 0,
            "total_minor": minor(row["amount_total"]),
        },
    }


class Installation(ErpSandboxInstallationAuthority):
    _provider_key = KEY
    _registry = staticmethod(sandbox_registry)
    _error = ReviewRequired
    _schema = "nfcore.odoo19-installation/v1"
    _namespace = "odoo19"

    def configure(
        self,
        binding: ErpInstallationBinding,
        *,
        profile: Profile,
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
        operations: frozenset[str],
        approval: tuple[str, str] | None = None,
    ) -> ErpInstallationSelection:
        profile.validate()
        if (
            binding.external_account_id != profile.database
            or binding.external_branch_id != str(profile.company)
            or (approval is not None and "read-product" not in operations)
        ):
            raise ReviewRequired("Database or company identity differs")
        return self._change(
            binding,
            operations,
            active=active,
            expected_revision=expected_revision,
            session_token=session_token,
            csrf_token=csrf_token,
            metadata={
                "host": profile.host,
                "fingerprint": profile.fingerprint(),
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
            or operation not in selection.enabled_operations
            or not re.fullmatch("[0-9a-f]{64}", str(g.get("fingerprint")))
        ):
            raise ReviewRequired("Invalid Odoo metadata")
        approval = g.get("approval")
        if approval is not None and (
            not isinstance(approval, list)
            or len(approval) != 2
            or any(not isinstance(x, str) or not re.fullmatch("[a-f0-9]{64}", x) for x in approval)
        ):
            raise ReviewRequired("Invalid approval")
        binding = selection.binding
        profile = Profile(
            g["host"], binding.external_account_id, int(binding.external_branch_id), "0" * 64
        )
        scopes = frozenset({operation, "deployment." + g["fingerprint"]})
        return ErpCredentialGrant(
            selection=selection,
            operation_id=operation,
            method=ErpCredentialMethod.API_KEY,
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
            destination_url=profile.url(operation.removeprefix("read-")),
        )

    def _validate_metadata(
        self, row: Mapping[str, object], selection: ErpInstallationSelection
    ) -> None:
        if not selection.enabled_operations:
            raise ReviewRequired("Missing Odoo operation")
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
            digest = _sha(canonical_erp_json(proof))
            key = "odoo19-write-" + digest
            if uow.commercial.reserve_configuration_command(scope, key, digest) is not None:
                raise ReviewRequired("Already consumed")
            uow.commercial.complete_configuration_command(scope, key, proof)
            uow.commit()


class Simulator(Protocol):
    def identity(self) -> tuple[Profile, str]: ...
    def post(self, url: str, database: str, body: bytes) -> tuple[int, bytes]: ...


@dataclass(frozen=True, slots=True)
class LineEvidence:
    selection: ErpInstallationSelection
    profile: Profile
    order_id: int
    rows: tuple[bytes, ...]


@dataclass(frozen=True, slots=True)
class Capture:
    selection: ErpInstallationSelection
    profile: Profile
    kind: str
    record: int

    def check(self, key: ErpPreparedCredential, service: Simulator) -> str:
        s = self.selection
        b = s.binding
        op = "read-" + self.kind
        if (
            not s.active
            or s.manifest_sha256 != MANIFEST
            or ErpConnectorKey.from_binding(b) != KEY
            or b.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or op not in s.enabled_operations
            or self.profile.database != b.external_account_id
            or str(self.profile.company) != b.external_branch_id
            or service.identity() != (self.profile, b.external_company_id)
        ):
            raise ReviewRequired("Odoo deployment mismatch")
        url = self.profile.url(self.kind)
        key.assert_odoo_read(s, op, url, self.profile.fingerprint())
        return url

    def read(self, key: ErpPreparedCredential, service: Simulator) -> bytes:
        url = self.check(key, service)
        try:
            status, raw = service.post(
                url, self.profile.database, payload(self.profile, self.kind, self.record)
            )
        except OSError:
            raise ReviewRequired("Read failed, no checkpoint") from None
        if status != 200:
            raise ReviewRequired("Odoo read denied")
        self.check(key, service)
        value = decode(raw, self.record)
        if self.kind != "company" and link(value.get("company_id"))[0] != self.profile.company:
            raise ReviewRequired("Odoo company mismatch")
        if (
            self.kind == "company"
            and _document(value.get("vat")) != self.selection.binding.external_company_id
        ):
            raise ReviewRequired("Odoo CNPJ mismatch")
        return raw

    def collect(
        self,
        key: ErpPreparedCredential,
        service: Simulator,
        runtime: ErpConnectorRuntime,
        ingress: ErpDurableIngress,
        security: WebhookSecurity,
        *,
        captured_at: datetime,
        observed_at: datetime,
        competence: str,
        request_id: str,
        evidence: LineEvidence | None = None,
    ) -> ErpIngressReceipt:
        if (self.kind == "sale") != (evidence is not None) or (
            evidence is not None
            and (
                evidence.selection != self.selection
                or evidence.profile != self.profile
                or evidence.order_id != self.record
            )
        ):
            raise ReviewRequired("Sale evidence is not scoped to this deployment")
        lines = evidence.rows if evidence is not None else ()
        b = self.selection.binding
        op = "read-" + self.kind
        resolved = runtime.resolve_facts(b.scope, b.installation_id, op)
        if (
            resolved.selection != self.selection
            or captured_at.utcoffset() is None
            or observed_at.utcoffset() is None
            or captured_at > observed_at
            or (self.kind != "sale" and lines)
        ):
            raise ReviewRequired("Invalid capture context")
        raw = self.read(key, service)
        try:
            record = {
                "kind": self.kind,
                "facts": facts(
                    b, self.profile, self.kind, decode(raw, self.record), competence, lines
                ),
            }
            wire = canonical_erp_json(
                {
                    "contract_version": "nfcore.erp-facts/v1",
                    "scope": b.scope_claims(),
                    "source": {
                        **b.source_claims(),
                        "external_id": b.external_company_id
                        if self.kind == "company"
                        else str(self.record),
                        "source_sha256": _sha(raw),
                        "source_version": _sha(
                            canonical_erp_json(
                                [self.profile.fingerprint(), _sha(raw), *map(_sha, lines)]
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
        except (ValueError, KeyError, TypeError, ArithmeticError, ConnectorValidationError):
            raise ReviewRequired("Invalid Brazilian business record") from None
        self.check(key, service)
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

    def return_sku(
        self, key: ErpPreparedCredential, service: Simulator, authority: Installation, sku: str
    ) -> bytes:
        body = payload(self.profile, self.kind, self.record, sku)
        previous = self.read(key, service)
        row = decode(previous, self.record)
        facts(self.selection.binding, self.profile, self.kind, row, "", ())
        if row["default_code"] == sku:
            return previous
        authority.consume(self.selection, _sha(previous), _sha(body))
        self.check(key, service)
        try:
            status, reply = service.post(
                self.profile.url(self.kind, "write"), self.profile.database, body
            )
            if status != 200 or reply.strip() != b"true":
                raise ReviewRequired("Unconfirmed update, reconcile by read")
        except OSError:
            pass
        after = self.read(key, service)
        if decode(after, self.record) != {**row, "default_code": sku}:
            raise ReviewRequired("Ambiguous update, no automatic retry")
        return after
