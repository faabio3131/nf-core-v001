"""ERP-11. Internal Conta Azul inventory v1. No live transport or fiscal writes."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from functools import lru_cache
from importlib.resources import files
from typing import Any
from uuid import UUID

from kordena_fiscal.connectors.erp_pme import ConnectorValidationError, _code, _mapping, _text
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
SOURCE = "09adf4b19cd8cab468031c3e77c28430b243e577fc016505a8b5da7206f2a3f0"
MANIFEST = "ae49fe00e0745e1015be53a1c3dfd388127025c90034edc3abf27bb32b53f95a"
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
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
        if isinstance(value, dict):
            return value
    except (ValueError, RecursionError):
        pass
    raise ReviewRequired("Invalid provider response")


def project(
    binding: ErpInstallationBinding, raw: bytes, *, product_id: str, captured_at: datetime,
    observed_at: datetime, competence: str, request_id: str,
) -> ValidatedErpEnvelope:
    if (
        ErpConnectorKey.from_binding(binding) != KEY
        or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
        or captured_at.utcoffset() is None or observed_at.utcoffset() is None
        or captured_at > observed_at
    ):
        raise ReviewRequired("Untrusted installation or clock")
    value = decode(raw)
    external = identifier(product_id)
    if value.get("id") != external or value.get("status") != "ATIVO":
        raise ReviewRequired("Product missing, inactive or mismatched")
    try:
        fiscal = _mapping(value.get("fiscal"), "fiscal")
        unit = _mapping(fiscal.get("unidade_medida"), "unit")
        facts: dict[str, Any] = {
            "sku": _text(value.get("codigo_sku"), "sku"),
            "description": _text(value.get("nome"), "name"),
            "unit": _text(unit.get("descricao"), "unit"),
        }
        if fiscal.get("ncm") is not None:
            ncm = _mapping(fiscal["ncm"], "ncm").get("codigo")
            if not isinstance(ncm, str):
                raise ReviewRequired("NCM must be a code")
            facts["classification_hints"] = {"ncm": {
                "value": _code(ncm, "NCM", 8),
                "evidence": {
                    "reference": "ca:" + external + ":" + _sha(raw),
                    "sha256": _sha(raw), "media_type": "application/json", "size_bytes": len(raw),
                },
            }}
        record = {"kind": "product", "facts": facts}
        source_digest = _sha(raw)
        version = source_digest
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
    except (ConnectorValidationError, ValueError, TypeError, UnicodeError):
        raise ReviewRequired("Invalid inventory snapshot") from None


class SandboxIngress:
    """Only for snapshots collected by a trusted internal composition."""

    def __init__(
        self, runtime: ErpConnectorRuntime, ingress: ErpDurableIngress, security: WebhookSecurity,
    ) -> None:
        self._runtime = runtime
        self._ingress = ingress
        self._security = security

    def receive(
        self, scope: ExecutionScope, installation_id: str, raw: bytes, *, product_id: str,
        captured_at: datetime, observed_at: datetime, competence: str, request_id: str,
        expected: ErpInstallationSelection | None = None,
    ) -> ErpIngressReceipt:
        operation = OPERATION
        selected = self._runtime.resolve_facts(scope, installation_id, operation)
        if (
            (expected is not None and selected.selection != expected)
            or selected.descriptor.key != KEY
            or selected.descriptor.manifest_sha256 != MANIFEST
        ):
            raise ReviewRequired("Conta Azul sandbox manifest differs")
        wire = project(
            selected.selection.binding, raw, product_id=product_id, captured_at=captured_at,
            observed_at=observed_at, competence=competence, request_id=request_id,
        ).canonical_bytes
        if self._runtime.resolve_facts(scope, installation_id, operation) != selected:
            raise ReviewRequired("Conta Azul installation changed during projection")
        return self._ingress.receive(
            scope, installation_id, operation, wire, self._security.sign(wire, now=observed_at),
            now=observed_at, expected_delivery_mode="api", expected_resolution=selected,
        )
