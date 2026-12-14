"""ERP-10 product projection and explicit in-process ERP-06 ingress only."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from functools import lru_cache
from importlib.resources import files
from typing import Any

from kordena_fiscal.connectors.erp_pme import (
    ConnectorValidationError,
    _code,
    _decimal,
    _document,
    _text,
)
from kordena_fiscal.connectors.omie_v1_api import OmieReadError, decode_omie_object, product_id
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
)
from kordena_fiscal.security.s2s import WebhookSecurity

OMIE_KEY = ErpConnectorKey("omie", "Omie ERP", "v1")
OMIE_SOURCE_SHA256 = "5e8b3780ff10735baadfa0d1a330c2940998a04037669b25e5331c4413ed9214"
OMIE_SANDBOX_SHA256 = "a12f1fa07898062635be3e0a4c5ae4bdd2644d95eba8c6d213ef02e3fd233cda"
_ENTITIES = {"amp": "&", "lt": "<", "gt": ">", "apos": "'", "quot": '"', "#124": "|"}
_ENTITY = re.compile(r"&(?:amp|lt|gt|apos|quot|#124);")


class OmieReviewRequired(ErpContractError):
    """Unsupported facts remain under review; never infer tax or settlement."""


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def omie_sandbox_registry() -> ErpConnectorRegistry:
    root = files("kordena_fiscal.integrations").joinpath("erp_contracts")
    source = root.joinpath("omie-v1-reviewed-subset.json").read_bytes()
    if _sha(source) != OMIE_SOURCE_SHA256:
        raise OmieReviewRequired("Omie reviewed contract digest differs")
    return ErpConnectorRegistry(
        [(root.joinpath("omie-v1-sandbox.json").read_bytes(), OMIE_SANDBOX_SHA256)],
        approved_source_contracts={"omie-v1-reviewed-subset": OMIE_SOURCE_SHA256},
    )


def _field(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise OmieReviewRequired("Omie product text requires review")
    return _text(_ENTITY.sub(lambda match: _ENTITIES[match[0][1:-1]], value), label)


def project_omie_product(
    binding: ErpInstallationBinding, raw: bytes, *, expected_product_id: int,
    captured_at: datetime, observed_at: datetime, competence: str, request_id: str,
) -> ValidatedErpEnvelope:
    """Capture times must come from trusted stable metadata, not provider dates."""
    if (
        ErpConnectorKey.from_binding(binding) != OMIE_KEY
        or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or captured_at.tzinfo is None or captured_at.utcoffset() is None
        or observed_at.tzinfo is None or observed_at.utcoffset() is None
        or captured_at > observed_at
    ):
        raise OmieReviewRequired("Omie snapshot scope or metadata invalid")
    try:
        value = decode_omie_object(raw)
        identifier = product_id(value.get("codigo_produto"))
        if identifier != product_id(expected_product_id):
            raise OmieReviewRequired("Omie product identity differs")
        if value.get("inativo", "N") != "N" or value.get("tipoItem") == "09":
            raise OmieReviewRequired("Omie inactive product or service requires review")
        facts: dict[str, Any] = {
            "sku": _field(value.get("codigo"), "sku"),
            "description": _field(value.get("descricao"), "description"),
            "unit": _field(value.get("unidade"), "unit"),
        }
        digest = _sha(raw)
        ncm = value.get("ncm")
        if ncm not in (None, ""):
            if not isinstance(ncm, str) or not re.fullmatch(
                r"(?:[0-9]{8}|[0-9]{4}\.[0-9]{2}\.[0-9]{2})", ncm,
            ):
                raise OmieReviewRequired("Omie NCM requires review")
            facts["classification_hints"] = {"ncm": {
                "value": _code(ncm, "NCM", 8),
                "evidence": {
                    "reference": "omie-product:" + str(identifier) + ":" + digest,
                    "sha256": digest, "media_type": "application/json", "size_bytes": len(raw),
                },
            }}
        return _envelope(
            binding, "product", str(identifier), raw, facts, captured_at=captured_at,
            observed_at=observed_at, competence=competence, request_id=request_id,
        )
    except OmieReviewRequired:
        raise
    except (OmieReadError, ConnectorValidationError, ErpContractError, ValueError, TypeError):
        raise OmieReviewRequired("Omie source facts require review") from None


def _envelope(
    binding: ErpInstallationBinding, kind: str, external_id: str, raw: bytes,
    facts: dict[str, Any], *, captured_at: datetime, observed_at: datetime,
    competence: str, request_id: str,
) -> ValidatedErpEnvelope:
    if (
        ErpConnectorKey.from_binding(binding) != OMIE_KEY
        or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or captured_at.tzinfo is None or captured_at.utcoffset() is None
        or observed_at.tzinfo is None or observed_at.utcoffset() is None
        or captured_at > observed_at
    ):
        raise OmieReviewRequired("Omie snapshot scope or metadata invalid")
    digest = _sha(raw)
    record = {"kind": kind, "facts": facts}
    wire = {
        "contract_version": "nfcore.erp-facts/v1", "scope": binding.scope_claims(),
        "source": {
            **binding.source_claims(), "external_id": external_id,
            "source_version": digest, "source_sha256": digest,
            "occurred_at": captured_at.isoformat(), "observed_at": observed_at.isoformat(),
        },
        "correlation_id": binding.scope.correlation_id, "causation_id": None,
        "competence": competence, "delivery": {"mode": "api", "request_id": request_id},
        "record": record, "facts_sha256": erp_facts_digest(record),
    }
    return validate_erp_ingress(canonical_erp_json(wire), binding)


@dataclass(frozen=True, slots=True)
class OmieFactProof:
    """Independent synthetic/internal evidence, not assertions from provider JSON.

    The trusted composition must bind this to the original captured bytes and
    exact installation. It is not a public API request model.
    """

    identity: tuple[str, ...]
    source_sha256: str
    role: str | None = None
    brl_confirmed: bool = False
    receivable_id: int | None = None
    order_id: int | None = None
    payment_method: str | None = None
    received_at: datetime | None = None


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise OmieReviewRequired("Omie required record is missing")
    return value


def _minor(value: object) -> int:
    amount = _decimal(value, "money", allow_zero=True)
    if amount > Decimal("9999999999.99"):
        raise OmieReviewRequired("Omie monetary value exceeds contract")
    with localcontext() as ctx:
        ctx.prec = 60
        scaled = amount * 100
        if scaled != scaled.to_integral_value():
            raise OmieReviewRequired("Omie monetary precision requires review")
        return int(scaled)


def _quantity(value: object, *, allow_zero: bool) -> Decimal:
    amount = _decimal(value, "quantity", allow_zero=allow_zero)
    exponent = amount.as_tuple().exponent
    if amount >= Decimal("1000000000000") or not isinstance(exponent, int) or exponent < -10:
        raise OmieReviewRequired("Omie quantity precision requires review")
    return amount


def _proof(
    binding: ErpInstallationBinding, raw: bytes, proof: OmieFactProof | None,
) -> OmieFactProof:
    if (
        not isinstance(proof, OmieFactProof)
        or proof.identity != binding.identity_material
        or proof.source_sha256 != _sha(raw)
    ):
        raise OmieReviewRequired("Omie independent fact evidence unavailable")
    return proof


def _company(
    binding: ErpInstallationBinding, value: dict[str, Any], identifier: int,
) -> tuple[str, dict[str, Any]]:
    if product_id(value.get("codigo_empresa")) != identifier:
        raise OmieReviewRequired("Omie company record differs")
    cnpj = _document(value.get("cnpj"))
    if cnpj != binding.external_company_id or len(cnpj) != 14:
        raise OmieReviewRequired("Omie company CNPJ differs")
    facts: dict[str, Any] = {
        "cnpj": cnpj, "legal_name": _field(value.get("razao_social"), "company name"),
    }
    if value.get("nome_fantasia") not in (None, ""):
        facts["trade_name"] = _field(value["nome_fantasia"], "trade name")
    return cnpj, facts


def _partner(
    value: dict[str, Any], identifier: int, proof: OmieFactProof,
) -> tuple[str, dict[str, Any]]:
    if product_id(value.get("codigo_cliente_omie")) != identifier or value.get("inativo") != "N":
        raise OmieReviewRequired("Omie partner identity or status requires review")
    if proof.role not in {"customer", "supplier", "both", "intermediary"}:
        raise OmieReviewRequired("Omie partner relationship requires evidence")
    document = _document(value.get("cnpj_cpf"))
    kind = {11: "cpf", 14: "cnpj"}.get(len(document))
    person = value.get("pessoa_fisica")
    if kind is None or person != ("S" if kind == "cpf" else "N"):
        raise OmieReviewRequired("Omie partner document type differs")
    facts: dict[str, Any] = {
        "role": proof.role, "name": _field(value.get("razao_social"), "partner name"),
        "document": {"kind": kind, "value": document},
    }
    state, city = value.get("estado"), value.get("cidade")
    if state not in (None, "") or city not in (None, ""):
        state = _field(state, "state")
        if state not in {
            "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
            "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
            "SP", "SE", "TO",
        }:
            raise OmieReviewRequired("Omie foreign or unknown address requires review")
        city = _field(city, "city")
        if city.isdecimal():
            raise OmieReviewRequired("Omie municipality name requires review")
        if city.endswith(f" ({state})"):
            city = city[:-5].strip()
        address = {"country": "BR", "state": state, "municipality": city}
        for field, target in (
            ("endereco", "street"), ("endereco_numero", "number"),
            ("bairro", "district"), ("cep", "postal_code"),
        ):
            if value.get(field) not in (None, ""):
                address[target] = _field(value[field], target)
        facts["address"] = address
    return str(identifier), facts


def _sale(
    value: dict[str, Any], identifier: int, proof: OmieFactProof, competence: str,
) -> tuple[str, dict[str, Any]]:
    order = _object(value.get("pedido_venda_produto"))
    header = _object(order.get("cabecalho"))
    info = _object(order.get("infoCadastro"))
    if (
        product_id(header.get("codigo_pedido")) != identifier
        or proof.brl_confirmed is not True
        or info.get("faturado") != "S" or info.get("autorizado") != "S"
        or any(info.get(key) != "N" for key in (
            "cancelado", "denegado", "devolvido", "devolvido_parcial",
        ))
        or header.get("origem_pedido") == "MLV"
        or order.get("market_place") not in (None, {})
        or order.get("exportacao") not in (None, {})
    ):
        raise OmieReviewRequired("Omie order status or currency requires review")
    billed = datetime.strptime(_field(info.get("dFat"), "billing date"), "%d/%m/%Y")
    if billed.strftime("%Y-%m") != competence:
        raise OmieReviewRequired("Omie billed order competence differs")
    details = order.get("det")
    if (
        not isinstance(details, list) or not 1 <= len(details) <= 500
        or type(header.get("quantidade_itens")) is not int
        or header["quantidade_itens"] != len(details)
    ):
        raise OmieReviewRequired("Omie sale items are incomplete")
    lines: list[dict[str, Any]] = []
    with localcontext() as ctx:
        ctx.prec = 60
        for item in details:
            detail = _object(item)
            product = _object(detail.get("produto"))
            ide = _object(detail.get("ide"))
            if (
                product.get("kit") == "S" or product.get("componente_kit") == "S"
                or _object(detail.get("inf_adic") or {}).get("nao_somar_total") == "S"
            ):
                raise OmieReviewRequired("Omie kit or excluded item requires review")
            quantity = _quantity(product.get("quantidade"), allow_zero=False)
            price = _quantity(product.get("valor_unitario"), allow_zero=True)
            gross = int((quantity * price * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            if gross != _minor(product.get("valor_mercadoria")):
                raise OmieReviewRequired("Omie line value differs")
            lines.append({
                "line_id": str(product_id(ide.get("codigo_item"))),
                "product_external_id": str(product_id(product.get("codigo_produto"))),
                "quantity": format(quantity, "f"), "unit": _field(product.get("unidade"), "unit"),
                "unit_price": format(price, "f"), "gross_minor": gross,
            })
    totals = _object(order.get("total_pedido"))
    freight = _object(order.get("frete"))
    return str(identifier), {
        "partner_external_id": str(product_id(header.get("codigo_cliente"))),
        "currency": "BRL", "lines": lines, "payment_external_ids": [],
        "totals": {
            "items_minor": _minor(totals.get("valor_mercadorias")),
            "freight_minor": _minor(freight.get("valor_frete")),
            "discount_minor": _minor(totals.get("valor_descontos")),
            "other_minor": (
                _minor(freight.get("valor_seguro")) + _minor(freight.get("outras_despesas"))
            ),
            "total_minor": _minor(totals.get("valor_total_pedido")),
        },
    }


def _receipt(
    value: dict[str, Any], identifier: int, proof: OmieFactProof, competence: str,
) -> tuple[str, dict[str, Any]]:
    received = proof.received_at
    if (
        product_id(value.get("codigo_baixa")) != identifier
        or product_id(value.get("codigo_lancamento")) != product_id(proof.receivable_id)
        or value.get("conciliada") != "S" or proof.brl_confirmed is not True
        or received is None or received.tzinfo is None or received.utcoffset() is None
        or received.strftime("%d/%m/%Y") != value.get("data_baixa")
        or received.strftime("%Y-%m") != competence
        or not isinstance(proof.payment_method, str)
    ):
        raise OmieReviewRequired("Omie receipt linkage or settlement requires evidence")
    return str(identifier), {
        "order_external_id": str(product_id(proof.order_id)),
        "amount_minor": _minor(value.get("valor")), "currency": "BRL",
        "method": _field(proof.payment_method, "payment method"),
        "observed_status": "settled", "payment_reference": str(identifier),
        "occurred_at": received.isoformat(),
    }


def project_omie_fact(
    binding: ErpInstallationBinding, kind: str, raw: bytes, *, expected_id: int,
    captured_at: datetime, observed_at: datetime, competence: str, request_id: str,
    proof: OmieFactProof | None = None,
) -> ValidatedErpEnvelope:
    """Reviewed complementary projections only; no remote or fiscal effects."""
    if kind == "product":
        return project_omie_product(
            binding, raw, expected_product_id=expected_id, captured_at=captured_at,
            observed_at=observed_at, competence=competence, request_id=request_id,
        )
    try:
        identifier = product_id(expected_id)
        value = decode_omie_object(raw)
        if kind == "company":
            external, facts = _company(binding, value, identifier)
        elif kind == "partner":
            external, facts = _partner(value, identifier, _proof(binding, raw, proof))
        elif kind == "sale":
            external, facts = _sale(value, identifier, _proof(binding, raw, proof), competence)
        elif kind == "payment":
            evidence = _proof(binding, raw, proof)
            if evidence.received_at is None or evidence.received_at > observed_at:
                raise OmieReviewRequired("Omie receipt observation differs")
            external, facts = _receipt(value, identifier, evidence, competence)
        else:
            raise OmieReviewRequired("Omie record kind is not supported")
        return _envelope(
            binding, kind, external, raw, facts, captured_at=captured_at,
            observed_at=observed_at, competence=competence, request_id=request_id,
        )
    except OmieReviewRequired:
        raise
    except (
        OmieReadError, ConnectorValidationError, ErpContractError, InvalidOperation,
        ValueError, TypeError, OverflowError,
    ):
        raise OmieReviewRequired("Omie source facts require review") from None


class OmieSandboxIngress:
    """Explicit sandbox composition, not a live authentication or egress route."""

    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress, security: WebhookSecurity,
    ) -> None:
        self._runtime = runtime
        self._ingress = ingress
        self._security = security

    def receive_product(
        self, scope: ExecutionScope, installation_id: str, raw: bytes, *,
        expected_product_id: int, captured_at: datetime, observed_at: datetime,
        competence: str, request_id: str,
    ) -> ErpIngressReceipt:
        return self.receive_fact(
            scope, installation_id, "product", raw, expected_id=expected_product_id,
            captured_at=captured_at, observed_at=observed_at, competence=competence,
            request_id=request_id,
        )

    def receive_fact(
        self, scope: ExecutionScope, installation_id: str, kind: str, raw: bytes, *,
        expected_id: int, captured_at: datetime, observed_at: datetime,
        competence: str, request_id: str, proof: OmieFactProof | None = None,
    ) -> ErpIngressReceipt:
        if kind not in {"product", "company", "partner", "sale", "payment"}:
            raise OmieReviewRequired("Omie fact operation is not declared")
        operation = f"read-{kind}"
        selected = self._runtime.resolve_facts(scope, installation_id, operation)
        if (
            selected.descriptor.key != OMIE_KEY
            or selected.descriptor.manifest_sha256 != OMIE_SANDBOX_SHA256
        ):
            raise OmieReviewRequired("Omie sandbox manifest differs")
        wire = project_omie_fact(
            selected.selection.binding, kind, raw, expected_id=expected_id,
            captured_at=captured_at, observed_at=observed_at, competence=competence,
            request_id=request_id, proof=proof,
        ).canonical_bytes
        if self._runtime.resolve_facts(scope, installation_id, operation) != selected:
            raise OmieReviewRequired("Omie installation changed during projection")
        return self._ingress.receive(
            scope, installation_id, operation, wire,
            self._security.sign(wire, now=observed_at), now=observed_at,
            expected_delivery_mode="api", expected_resolution=selected,
        )
