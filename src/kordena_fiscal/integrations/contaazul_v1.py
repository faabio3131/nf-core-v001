"""ERP-11. Internal Conta Azul inventory v1. No live transport or fiscal writes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import lru_cache
from importlib.resources import files
from typing import Any
from uuid import UUID

from kordena_fiscal.connectors.erp_pme import (
    ConnectorValidationError,
    _code,
    _document,
    _mapping,
    _text,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ErpContractError,
    ErpInstallationBinding,
    ValidatedErpEnvelope,
    canonical_erp_json,
    erp_facts_digest,
    validate_erp_ingress,
)
from kordena_fiscal.integrations.erp_ingress import ErpDurableIngress, ErpIngressReceipt
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorKey,
    ErpConnectorRegistry,
    ErpConnectorRuntime,
    ErpInstallationSelection,
)
from kordena_fiscal.security.s2s import WebhookSecurity

KEY = ErpConnectorKey("contaazul", "Conta Azul", "v1")
SOURCE = "31a00e1ccf59f1de0b74850c3a7f789c2f6903e83708a0cd436a82c6cddce804"
MANIFEST = "9bea1021cf0262d5224ea61eb8599704668098387cb815af00bbcf77c46d3de0"
OPERATION = "read-product"


class ReviewRequired(ErpContractError):
    """No inferred fiscal fields or implicit acceptance of provider changes."""


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def sandbox_registry() -> ErpConnectorRegistry:
    root = files("kordena_fiscal.integrations").joinpath("erp_contracts")
    source = root.joinpath("contaazul-v1-reviewed-subset.json").read_bytes()
    if _sha(source) != SOURCE:
        raise ReviewRequired("Conta Azul reviewed documentation digest differs")
    return ErpConnectorRegistry(
        [(root.joinpath("contaazul-v1-sandbox.json").read_bytes(), MANIFEST)],
        approved_source_contracts={"contaazul-v1-reviewed-subset": SOURCE},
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


def identifier(value: object) -> str:
    try:
        if isinstance(value, str) and str(UUID(value)) == value and UUID(value).int:
            return value
    except ValueError:
        pass
    raise ReviewRequired("Invalid product identity")


def decode(raw: bytes) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= 524288:
        raise ReviewRequired("Invalid response size")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_invalid,
            parse_float=Decimal,
        )
        if isinstance(value, dict):
            return value
    except (ValueError, RecursionError):
        pass
    raise ReviewRequired("Invalid provider response")


@dataclass(frozen=True, slots=True)
class SourceProof:
    """Internal evidence only, supplied by trusted capture, never by provider JSON."""

    binding: ErpInstallationBinding
    kind: str
    resource_id: str
    currency: str | None = None
    items: bytes | None = None
    products: tuple[bytes, ...] = ()
    order: bytes | None = None
    settled_at: datetime | None = None

    def version(self, raw: bytes) -> str:
        return _sha(
            canonical_erp_json(
                [
                    _sha(raw),
                    self.kind,
                    self.resource_id,
                    self.currency,
                    _sha(self.items or b""),
                    sorted(_sha(item) for item in self.products),
                    _sha(self.order or b""),
                    self.settled_at.isoformat() if self.settled_at else None,
                ]
            )
        )


def _amount(value: object) -> Decimal:
    if type(value) not in {int, Decimal}:
        raise ReviewRequired("Exact numeric amount required")
    n = Decimal(str(value))
    exponent = n.as_tuple().exponent
    if (
        not isinstance(exponent, int)
        or not -8 <= exponent <= 12
        or not n.is_finite()
        or n < 0
        or n > 10**12
    ):
        raise ReviewRequired("Amount outside approved range")
    return n


def _minor(value: object) -> int:
    n = _amount(value) * 100
    if int(n) != n:
        raise ReviewRequired("Fractional cent")
    return int(n)


def _business(
    binding: ErpInstallationBinding,
    proof: SourceProof,
    value: dict[str, Any],
    competence: str,
    external: str,
    captured: datetime,
) -> dict[str, Any]:
    if proof.binding != binding or proof.resource_id != external:
        raise ReviewRequired("Evidence from another installation")
    if proof.kind == "partner":
        if value["id"] != external or value["ativo"] is not True:
            raise ReviewRequired("Inactive or mismatched person")
        roles = frozenset(item["tipo_perfil"] for item in value["perfis"])
        role = {
            frozenset({"Cliente"}): "customer",
            frozenset({"Fornecedor"}): "supplier",
            frozenset({"Cliente", "Fornecedor"}): "both",
        }[roles]
        document = _document(value["documento"])
        kind = {11: "cpf", 14: "cnpj"}[len(document)]
        if value["tipo_pessoa"] != ("FISICA" if kind == "cpf" else "JURIDICA"):
            raise ReviewRequired("Person type mismatch")
        return {
            "role": role,
            "name": _text(value["nome"], "name"),
            "document": {"kind": kind, "value": document},
        }
    if proof.currency != "BRL":
        raise ReviewRequired("Independent BRL evidence required")
    if proof.kind == "sale":
        return _sale(value, proof, external, competence)
    if proof.kind != "payment" or not proof.order or proof.settled_at is None:
        raise ReviewRequired("Unverified financial record")
    instant = proof.settled_at
    event = value["evento"]
    order = decode(proof.order)
    sale = order["venda"]
    order_id = identifier(sale["id"])
    if (
        value["id"] != external
        or value["status"] != "QUITADO"
        or value["conciliado"] is not True
        or event["tipo"] != "RECEITA"
        or event["referencia"]["origem"] != "VENDA"
        or identifier(event["referencia"]["id"]) != order_id
        or identifier(event["id"]) != order["evento_financeiro"]["id"]
        or sale["tipo_negociacao"] != "VENDA"
        or sale["situacao"]["nome"] != "FATURADO"
        or instant.utcoffset() is None
        or instant > captured
        or instant.strftime("%Y-%m") != competence
        or len(value["baixas"]) != 1
        or _minor(value["nao_pago"]) != 0
        or _minor(value["valor_pago"]) <= 0
        or _minor(value["valor_pago"]) > _minor(sale["composicao_valor"]["valor_liquido"])
    ):
        raise ReviewRequired("Settlement not reconciled")
    entry = value["baixas"][0]
    if (
        entry["id_parcela"] != external
        or entry["tipo_evento_financeiro"] != "RECEITA"
        or date.fromisoformat(entry["data_pagamento"]) != instant.date()
    ):
        raise ReviewRequired("Settlement identity mismatch")
    return {
        "order_external_id": order_id,
        "amount_minor": _minor(value["valor_pago"]),
        "currency": "BRL",
        "method": _text(entry["metodo_pagamento"], "method"),
        "observed_status": "settled",
        "payment_reference": identifier(entry["id"]),
        "occurred_at": instant.isoformat(),
    }


def _sale(
    value: dict[str, Any],
    proof: SourceProof,
    external: str,
    competence: str,
) -> dict[str, Any]:
    sale = value["venda"]
    totals = sale["composicao_valor"]
    customer = identifier(sale["id_cliente"])
    page = decode(proof.items or b"")
    rows = page["itens"]
    if (
        sale["id"] != external
        or sale["tipo_negociacao"] != "VENDA"
        or sale["status"] != "EM_ANDAMENTO"
        or sale["situacao"]["nome"] not in {"APROVADO", "FATURADO"}
        or sale["tipo_pendencia"]["nome"] != "NENHUMA"
        or customer != value["cliente"]["uuid"]
        or date.fromisoformat(sale["data_compromisso"]).strftime("%Y-%m") != competence
        or type(page["itens_totais"]) is not int
        or page["itens_totais"] != len(rows)
        or not 1 <= len(rows) <= 100
        or len(proof.products) > 100
        or _minor(totals["impostos"])
        or _minor(totals["impostos_deduzidos"])
    ):
        raise ReviewRequired("Incomplete sale or unsupported adjustments")
    units: dict[str, str] = {}
    for raw in proof.products:
        product = decode(raw)
        pid = identifier(product["id"])
        if pid in units or product["status"] != "ATIVO":
            raise ReviewRequired("Product proof ambiguous")
        units[pid] = _text(product["fiscal"]["unidade_medida"]["descricao"], "unit")
    lines = []
    with localcontext() as ctx:
        ctx.prec = 60
        for row in rows:
            pid = identifier(row["id_item"])
            if row["tipo"] != "PRODUTO":
                raise ReviewRequired("Unsupported sale line")
            qty, price = _amount(row["quantidade"]), _amount(row["valor"])
            gross = (qty * price * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            lines.append(
                {
                    "line_id": identifier(row["id"]),
                    "product_external_id": pid,
                    "quantity": format(qty, "f"),
                    "unit": units[pid],
                    "unit_price": format(price, "f"),
                    "gross_minor": int(gross),
                }
            )
    return {
        "partner_external_id": customer,
        "currency": "BRL",
        "lines": lines,
        "payment_external_ids": [],
        "totals": {
            "items_minor": _minor(totals["valor_bruto"]),
            "freight_minor": _minor(totals["frete"]),
            "discount_minor": _minor(totals["desconto"]),
            "other_minor": _minor(totals["seguro"]) + _minor(totals["despesas_incidentais"]),
            "total_minor": _minor(totals["valor_liquido"]),
        },
    }


def project(
    binding: ErpInstallationBinding,
    raw: bytes,
    *,
    resource_id: str,
    captured_at: datetime,
    observed_at: datetime,
    competence: str,
    request_id: str,
    proof: SourceProof | None = None,
) -> ValidatedErpEnvelope:
    if (
        ErpConnectorKey.from_binding(binding) != KEY
        or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or captured_at.utcoffset() is None
        or observed_at.utcoffset() is None
        or captured_at > observed_at
    ):
        raise ReviewRequired("Untrusted installation or clock")
    value = decode(raw)
    external = identifier(resource_id)
    try:
        if proof is not None:
            facts = _business(binding, proof, value, competence, external, captured_at)
        else:
            if value.get("id") != external or value.get("status") != "ATIVO":
                raise ReviewRequired("Product missing, inactive or mismatched")
            fiscal = _mapping(value.get("fiscal"), "fiscal")
            unit = _mapping(fiscal.get("unidade_medida"), "unit")
            facts = {
                "sku": _text(value.get("codigo_sku"), "sku"),
                "description": _text(value.get("nome"), "name"),
                "unit": _text(unit.get("descricao"), "unit"),
            }
            if fiscal.get("ncm") is not None:
                ncm = _mapping(fiscal["ncm"], "ncm").get("codigo")
                if not isinstance(ncm, str):
                    raise ReviewRequired("NCM must be a code")
                facts["classification_hints"] = {
                    "ncm": {
                        "value": _code(ncm, "NCM", 8),
                        "evidence": {
                            "reference": "ca:" + external + ":" + _sha(raw),
                            "sha256": _sha(raw),
                            "media_type": "application/json",
                            "size_bytes": len(raw),
                        },
                    }
                }
        record = {"kind": proof.kind if proof else "product", "facts": facts}
        source_digest = _sha(raw)
        version = proof.version(raw) if proof else source_digest
        wire = {
            "contract_version": "nfcore.erp-facts/v1",
            "scope": binding.scope_claims(),
            "source": {
                **binding.source_claims(),
                "external_id": external,
                "source_version": version,
                "source_sha256": source_digest,
                "occurred_at": captured_at.isoformat(),
                "observed_at": observed_at.isoformat(),
            },
            "correlation_id": binding.scope.correlation_id,
            "causation_id": None,
            "competence": competence,
            "delivery": {"mode": "api", "request_id": request_id},
            "record": record,
            "facts_sha256": erp_facts_digest(record),
        }
        return validate_erp_ingress(canonical_erp_json(wire), binding)
    except (
        ConnectorValidationError,
        ValueError,
        TypeError,
        KeyError,
        ArithmeticError,
        OverflowError,
    ):
        raise ReviewRequired("Invalid inventory snapshot") from None


class SandboxIngress:
    """Only for snapshots collected by a trusted internal composition."""

    def __init__(
        self,
        runtime: ErpConnectorRuntime,
        ingress: ErpDurableIngress,
        security: WebhookSecurity,
    ) -> None:
        self._runtime = runtime
        self._ingress = ingress
        self._security = security

    def receive(
        self,
        scope: ExecutionScope,
        installation_id: str,
        raw: bytes,
        *,
        resource_id: str,
        captured_at: datetime,
        observed_at: datetime,
        competence: str,
        request_id: str,
        expected: ErpInstallationSelection | None = None,
        proof: SourceProof | None = None,
    ) -> ErpIngressReceipt:
        operation = "read-" + proof.kind if proof else OPERATION
        selected = self._runtime.resolve_facts(scope, installation_id, operation)
        if (
            (expected is not None and selected.selection != expected)
            or selected.descriptor.key != KEY
            or selected.descriptor.manifest_sha256 != MANIFEST
        ):
            raise ReviewRequired("Conta Azul sandbox manifest differs")
        wire = project(
            selected.selection.binding,
            raw,
            resource_id=resource_id,
            proof=proof,
            captured_at=captured_at,
            observed_at=observed_at,
            competence=competence,
            request_id=request_id,
        ).canonical_bytes
        if self._runtime.resolve_facts(scope, installation_id, operation) != selected:
            raise ReviewRequired("Conta Azul installation changed during projection")
        return self._ingress.receive(
            scope,
            installation_id,
            operation,
            wire,
            self._security.sign(wire, now=observed_at),
            now=observed_at,
            expected_delivery_mode="api",
            expected_resolution=selected,
        )


def reconcile_catalogue(
    binding: ErpInstallationBinding,
    first: tuple[bytes, ...],
    second: tuple[bytes, ...],
    *,
    page_size: int = 10,
) -> tuple[str, ...]:
    """Review two internal ordered captures. No provider watermark or inferred deletion."""
    if (
        binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or ErpConnectorKey.from_binding(binding) != KEY
        or type(page_size) is not int
        or not 1 <= page_size <= 100
    ):
        raise ReviewRequired("Invalid catalogue context")

    def scan(pages: tuple[bytes, ...]) -> dict[str, str]:
        if not 1 <= len(pages) <= 1000:
            raise ReviewRequired("Missing or excessive pages")
        seen: dict[str, str] = {}
        total = decode(pages[0]).get("totalItems")
        if (
            type(total) is not int
            or not 0 <= total <= 10000
            or len(pages) != max(1, (total + page_size - 1) // page_size)
        ):
            raise ReviewRequired("Incomplete catalogue")
        for raw in pages:
            page = decode(raw)
            items = page.get("items")
            if (
                type(page.get("totalItems")) is not int
                or page["totalItems"] != total
                or not isinstance(items, list)
                or len(items) != min(page_size, total - len(seen))
            ):
                raise ReviewRequired("Unstable pagination")
            for item in items:
                if not isinstance(item, dict):
                    raise ReviewRequired("Invalid product summary")
                key = identifier(item.get("id"))
                if key in seen:
                    raise ReviewRequired("Duplicate catalogue product")
                seen[key] = _sha(raw)
        return seen

    left, right = scan(first), scan(second)
    if tuple(left.items()) != tuple(right.items()):
        raise ReviewRequired("Catalogue changed, restart scan")
    return tuple(left)
