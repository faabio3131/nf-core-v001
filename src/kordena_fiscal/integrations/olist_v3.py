"""ERP-09 Olist v3 internal snapshot projection through ERP-02/03/06.

Provider reads, account identity, consent and collection timing must originate
from trusted composition, never from an incoming envelope. No live router,
scheduler, credential store, fiscal executor or provider write is registered.
"""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from functools import lru_cache
from importlib.resources import files
from typing import Any

from kordena_fiscal.connectors.erp_pme import (
    ConnectorValidationError,
    _code,
    _decimal,
    _document,
    _mapping,
    _money,
    _text,
)
from kordena_fiscal.connectors.olist_v3_api import (
    OlistApiError,
    decode_olist_object,
    positive_id,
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
)
from kordena_fiscal.security.s2s import WebhookSecurity

OLIST_KEY = ErpConnectorKey("olist", "Olist ERP", "v3")
OLIST_SOURCE_SHA256 = "32fa036371930948310358ea52a17fca6c15fb430d096142db929e7f361cf8d3"
OLIST_SANDBOX_SHA256 = "d34180aec2846883c296042e4339ad2f168b3638baebeedc2f8d66a8796df1bf"
_OPERATIONS = {"company": "read-company", "partner": "read-partner",
               "product": "read-product", "sale": "read-sale"}


class OlistReviewRequired(ErpContractError):
    """No silent defaults or fiscal effects for unsupported source facts."""


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def olist_sandbox_registry() -> ErpConnectorRegistry:
    root = files("kordena_fiscal.integrations").joinpath("erp_contracts")
    source = root.joinpath("olist-v3-reviewed-subset.json").read_bytes()
    if _sha(source) != OLIST_SOURCE_SHA256:
        raise OlistReviewRequired("Olist reviewed documentation digest differs")
    return ErpConnectorRegistry(
        [(root.joinpath("olist-v3-sandbox.json").read_bytes(), OLIST_SANDBOX_SHA256)],
        approved_source_contracts={"olist-v3-reviewed-subset": OLIST_SOURCE_SHA256},
    )


def _minor(value: Any, label: str) -> int:
    number = _decimal(value, label, allow_zero=True)
    if number > Decimal("9999999999.99"):
        raise OlistReviewRequired("Olist monetary value exceeds contract")
    return int(_money(number, label) * 100)


def _quantity(value: Any, *, allow_zero: bool) -> Decimal:
    number = _decimal(value, "quantity", allow_zero=allow_zero)
    exp = number.as_tuple().exponent
    if (
        number >= Decimal("1000000000000") or not isinstance(exp, int) or exp < -10
    ):
        raise OlistReviewRequired("Olist quantity/price precision exceeds contract")
    return number


def _product(raw: bytes) -> tuple[int, dict[str, Any]]:
    value = decode_olist_object(raw)
    identifier = positive_id(value.get("id"))
    facts: dict[str, Any] = {
        "sku": _text(value.get("sku"), "sku"),
        "description": _text(value.get("descricao"), "description"),
        "unit": _text(value.get("unidade"), "unit"),
    }
    if value.get("ncm") not in (None, ""):
        facts["classification_hints"] = {
            "ncm": {
                "value": _code(value["ncm"], "NCM", 8),
                "evidence": {
                    "reference": "olist-product:" + str(identifier) + ":" + _sha(raw),
                    "sha256": _sha(raw), "media_type": "application/json",
                    "size_bytes": len(raw),
                },
            },
        }
    return identifier, facts


def _partner(value: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    document = _document(value.get("cpfCnpj"))
    person_type = value.get("tipoPessoa")
    if not isinstance(person_type, str):
        raise OlistReviewRequired("Olist partner document type requires review")
    kind = {"F": "cpf", "J": "cnpj"}.get(person_type)
    if kind is None or len(document) != (11 if kind == "cpf" else 14):
        raise OlistReviewRequired("Olist partner document type requires review")
    facts: dict[str, Any] = {
        "role": "customer",
        "name": _text(value.get("nome"), "customer name"),
        "document": {"kind": kind, "value": document},
    }
    if value.get("endereco") is not None:
        address = _mapping(value["endereco"], "address")
        if address.get("pais") not in ("BR", "Brasil"):
            raise OlistReviewRequired("Olist partner jurisdiction requires review")
        mapped = {
            "country": "BR", "state": _text(address.get("uf"), "UF"),
            "municipality": _text(address.get("municipio"), "municipality"),
        }
        for field, target in (
            ("endereco", "street"), ("numero", "number"),
            ("bairro", "district"), ("cep", "postal_code"),
        ):
            if address.get(field) not in (None, ""):
                mapped[target] = _text(address[field], target)
        facts["address"] = mapped
    return str(positive_id(value.get("id"))), facts


def _sale(
    value: dict[str, Any], product_snapshots: Mapping[int, bytes],
) -> tuple[str, dict[str, Any], list[str]]:
    status = value.get("situacao")
    origin = value.get("origemPedido")
    # Only explicitly approved, ordinary sales enter this restricted projection.
    # This is commercial status, NEVER fiscal readiness or authorization.
    if type(status) is not int or status != 3 or type(origin) is not int or origin != 0:
        raise OlistReviewRequired("Olist order status or origin requires review")
    # Payment schedules, actual payments, marketplace splits and existing
    # fiscal references are not silently converted into empty facts.
    if any(value.get(name) not in (None, {}, [], 0, "") for name in (
        "pagamento", "pagamentosIntegrados", "intermediador", "notaFiscal", "idNotaFiscal",
        "ecommerce",
    )):
        raise OlistReviewRequired("Olist payment/marketplace/fiscal reference requires review")
    customer = _mapping(value.get("cliente"), "customer")
    partner_id, _ = _partner(dict(customer))
    items = value.get("itens")
    if not isinstance(items, list) or not 1 <= len(items) <= 500:
        raise OlistReviewRequired("Olist order items require review")
    lines: list[dict[str, Any]] = []
    evidence: list[str] = []
    with localcontext() as ctx:
        ctx.prec = 60
        for index, item in enumerate(items, 1):
            line = _mapping(item, "item")
            product = _mapping(line.get("produto"), "product")
            identifier = positive_id(product.get("id"))
            raw = product_snapshots.get(identifier)
            if raw is None:
                raise OlistReviewRequired("Olist product snapshot is required")
            actual, facts = _product(raw)
            if (
                actual != identifier or facts["sku"] != product.get("sku")
                or facts["description"] != product.get("descricao")
            ):
                raise OlistReviewRequired("Olist product identity or description differs")
            quantity = _quantity(line.get("quantidade"), allow_zero=False)
            unit_price = _quantity(line.get("valorUnitario"), allow_zero=True)
            gross = int((quantity * unit_price * 100).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP,
            ))
            if gross > 999_999_999_999:
                raise OlistReviewRequired("Olist line value exceeds contract")
            row: dict[str, Any] = {
                # Internal snapshot position, not a provider-issued line ID.
                "line_id": str(index), "product_external_id": str(identifier),
                "quantity": format(quantity, "f"), "unit": facts["unit"],
                "unit_price": format(unit_price, "f"), "gross_minor": gross,
            }
            if "classification_hints" in facts:
                row["classification_hints"] = facts["classification_hints"]
            lines.append(row)
            evidence.append(_sha(raw))
    totals = {
        "items_minor": _minor(value.get("valorTotalProdutos"), "goods"),
        "freight_minor": _minor(value.get("valorFrete"), "freight"),
        "discount_minor": _minor(value.get("valorDesconto"), "discount"),
        "other_minor": _minor(value.get("valorOutrasDespesas"), "expenses"),
        "total_minor": _minor(value.get("valorTotalPedido"), "total"),
    }
    return str(positive_id(value.get("id"))), {
        "partner_external_id": partner_id, "currency": "BRL",
        "lines": lines, "totals": totals, "payment_external_ids": [],
    }, evidence


def project_olist_snapshot(
    binding: ErpInstallationBinding,
    kind: str,
    raw: bytes,
    *,
    captured_at: datetime,
    observed_at: datetime,
    competence: str,
    request_id: str,
    product_snapshots: Mapping[int, bytes] | None = None,
    customer_confirmed: bool = False,
) -> ValidatedErpEnvelope:
    """Project reviewed, BRL-only facts; times come from durable collection metadata.

    captured_at identifies the first capture of this immutable snapshot, not
    the provider's transaction timestamp. Replays preserve it. No guessed
    timestamp, tax classification, currency conversion or payment settlement.
    """
    if (
        ErpConnectorKey.from_binding(binding) != OLIST_KEY
        or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or kind not in _OPERATIONS
        or captured_at.tzinfo is None or captured_at.utcoffset() is None
        or observed_at.tzinfo is None or observed_at.utcoffset() is None
        or captured_at > observed_at
    ):
        raise OlistReviewRequired("Olist snapshot scope or metadata invalid")
    try:
        value = decode_olist_object(raw)
        evidence: list[str] = []
        facts: dict[str, Any]
        if kind == "company":
            external = _document(value.get("cpfCnpj"))
            if external != binding.external_company_id or len(external) != 14:
                raise OlistReviewRequired("Olist company binding differs")
            facts = {"cnpj": external, "legal_name": _text(value.get("razaoSocial"), "name")}
            if value.get("fantasia") not in (None, ""):
                facts["trade_name"] = _text(value["fantasia"], "trade name")
        elif kind == "partner":
            if customer_confirmed is not True:
                raise OlistReviewRequired("Olist customer relationship requires proof")
            external, facts = _partner(value)
        elif kind == "product":
            identifier, facts = _product(raw)
            external = str(identifier)
        else:
            order_date = date.fromisoformat(_text(value.get("data"), "order date"))
            if order_date.isoformat()[:7] != competence:
                raise OlistReviewRequired("Olist order competence differs")
            external, facts, evidence = _sale(value, product_snapshots or {})
        record = {"kind": kind, "facts": facts}
        source_digest = _sha(raw)
        version = _sha(canonical_erp_json([source_digest, *evidence]))
        wire = {
            "contract_version": "nfcore.erp-facts/v1", "scope": binding.scope_claims(),
            "source": {
                **binding.source_claims(), "external_id": external,
                "source_version": version, "source_sha256": source_digest,
                "occurred_at": captured_at.isoformat(), "observed_at": observed_at.isoformat(),
            },
            "correlation_id": binding.scope.correlation_id, "causation_id": None,
            "competence": competence, "delivery": {"mode": "api", "request_id": request_id},
            "record": record, "facts_sha256": erp_facts_digest(record),
        }
        return validate_erp_ingress(canonical_erp_json(wire), binding)
    except OlistReviewRequired:
        raise
    except (ConnectorValidationError, OlistApiError, ErpContractError,
            InvalidOperation, ValueError, TypeError, OverflowError):
        raise OlistReviewRequired("Olist source facts require review") from None


class OlistSandboxIngress:
    """Internal-only composition; HMAC is NFCore's, never claimed as Olist HMAC."""

    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress, security: WebhookSecurity,
    ) -> None:
        self._runtime = runtime
        self._ingress = ingress
        self._security = security

    def receive(
        self, scope: ExecutionScope, installation_id: str, kind: str, raw: bytes, *,
        captured_at: datetime, observed_at: datetime, competence: str, request_id: str,
        product_snapshots: Mapping[int, bytes] | None = None,
        customer_confirmed: bool = False,
    ) -> ErpIngressReceipt:
        operation = _OPERATIONS.get(kind)
        if operation is None:
            raise OlistReviewRequired("Olist operation is not supported")
        selected = self._runtime.resolve_facts(scope, installation_id, operation)
        if (
            selected.descriptor.key != OLIST_KEY
            or selected.descriptor.manifest_sha256 != OLIST_SANDBOX_SHA256
        ):
            raise OlistReviewRequired("Olist sandbox manifest differs")
        wire = project_olist_snapshot(
            selected.selection.binding, kind, raw, captured_at=captured_at,
            observed_at=observed_at, competence=competence, request_id=request_id,
            product_snapshots=product_snapshots, customer_confirmed=customer_confirmed,
        ).canonical_bytes
        if self._runtime.resolve_facts(scope, installation_id, operation) != selected:
            raise OlistReviewRequired("Olist installation changed during projection")
        return self._ingress.receive(
            scope, installation_id, operation, wire, self._security.sign(wire, now=observed_at),
            now=observed_at, expected_delivery_mode="api", expected_resolution=selected,
        )
