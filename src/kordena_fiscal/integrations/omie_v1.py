"""ERP-10 product projection and explicit in-process ERP-06 ingress only."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from functools import lru_cache
from importlib.resources import files
from typing import Any

from kordena_fiscal.connectors.erp_pme import ConnectorValidationError, _code, _text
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
OMIE_SOURCE_SHA256 = "31e037c615ad002c7f802d5f713278b89d50334bf39b72159bdf8e0efdc472d4"
OMIE_SANDBOX_SHA256 = "ec50567ea01716e1d2a3749565f3b79a3aba3497db6e35ea00048f847dd1b1c1"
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
        record = {"kind": "product", "facts": facts}
        wire = {
            "contract_version": "nfcore.erp-facts/v1", "scope": binding.scope_claims(),
            "source": {
                **binding.source_claims(), "external_id": str(identifier),
                "source_version": digest, "source_sha256": digest,
                "occurred_at": captured_at.isoformat(), "observed_at": observed_at.isoformat(),
            },
            "correlation_id": binding.scope.correlation_id, "causation_id": None,
            "competence": competence, "delivery": {"mode": "api", "request_id": request_id},
            "record": record, "facts_sha256": erp_facts_digest(record),
        }
        return validate_erp_ingress(canonical_erp_json(wire), binding)
    except OmieReviewRequired:
        raise
    except (OmieReadError, ConnectorValidationError, ErpContractError, ValueError, TypeError):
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
        selected = self._runtime.resolve_facts(scope, installation_id, "read-product")
        if (
            selected.descriptor.key != OMIE_KEY
            or selected.descriptor.manifest_sha256 != OMIE_SANDBOX_SHA256
        ):
            raise OmieReviewRequired("Omie sandbox manifest differs")
        wire = project_omie_product(
            selected.selection.binding, raw, expected_product_id=expected_product_id,
            captured_at=captured_at, observed_at=observed_at, competence=competence,
            request_id=request_id,
        ).canonical_bytes
        if self._runtime.resolve_facts(scope, installation_id, "read-product") != selected:
            raise OmieReviewRequired("Omie installation changed during projection")
        return self._ingress.receive(
            scope, installation_id, "read-product", wire,
            self._security.sign(wire, now=observed_at), now=observed_at,
            expected_delivery_mode="api", expected_resolution=selected,
        )
