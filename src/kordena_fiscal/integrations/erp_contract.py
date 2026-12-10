"""ERP-02: facts-only, versioned integration boundary.

No transport, persistence, readiness declaration, permission, tax calculation
or fiscal side effect. A caller MUST resolve scope and installation through
the canonical authority before supplying the binding. Outbound validation
is only for a trusted canonical result projector, never an ingress operation.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import lru_cache
from importlib.resources import files
from typing import Any, NoReturn, cast

from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    Cnpj,
    Cpf,
    ExecutionScope,
    FiscalValidationError,
)

ERP_FACTS_VERSION = "nfcore.erp-facts/v1"
MAX_ENVELOPE_BYTES = 1_048_576
MAX_SAFE_JSON_INTEGER = 9_007_199_254_740_991
MAX_HISTORY_MONTHS = 60


class ErpContractError(FiscalValidationError):
    """Malformed, conflicting or out-of-bound ERP facts; no effect authorized."""


@dataclass(frozen=True, slots=True)
class ErpInstallationBinding:
    """Server-resolved context, NOT a second identity registry.

    Future composition must construct this from an authenticated, active
    installation and the existing canonical binding. Never from JSON claims.
    """

    scope: ExecutionScope
    provider: str
    product: str
    product_version: str
    installation_id: str
    external_account_id: str
    external_company_id: str
    external_branch_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.scope, ExecutionScope) or self.scope.host_namespace is None:
            raise ErpContractError("ERP contract requires a host-bound canonical scope")
        for value in (
            self.provider, self.product, self.product_version, self.installation_id,
            self.external_account_id, self.external_company_id, self.external_branch_id,
        ):
            if not isinstance(value, str) or not value or value.strip() != value:
                raise ErpContractError("ERP installation context is incomplete")

    def source_claims(self) -> dict[str, str]:
        return {
            "provider": self.provider,
            "product": self.product,
            "product_version": self.product_version,
            "installation_id": self.installation_id,
            "external_account_id": self.external_account_id,
            "external_company_id": self.external_company_id,
            "external_branch_id": self.external_branch_id,
        }

    def scope_claims(self) -> dict[str, str]:
        namespace = self.scope.host_namespace
        if namespace is None:
            raise ErpContractError("ERP scope namespace is missing")
        return {
            "host_namespace": namespace,
            "tenant_id": self.scope.tenant_id,
            "unit_id": self.scope.unit_id,
            "environment": self.scope.environment.value,
        }

    @property
    def identity_material(self) -> tuple[str, ...]:
        # Protocol version is NOT business identity; an adapter upgrade must
        # not make an otherwise identical business record a new operation.
        return (
            *self.scope.identity_material, self.provider, self.product,
            self.installation_id, self.external_account_id,
            self.external_company_id, self.external_branch_id,
        )


@dataclass(frozen=True, slots=True)
class ValidatedErpEnvelope:
    """Immutable validated bytes and correlation keys, not persisted effects."""

    canonical_bytes: bytes
    record_kind: str
    semantic_key: str
    delivery_key: str
    facts_sha256: str
    source_sha256: str

    def receipt(self) -> dict[str, str]:
        """Validation receipt only; not a durable ingress acknowledgement."""
        return {
            "contract_version": ERP_FACTS_VERSION,
            "status": "validated_not_persisted",
            "semantic_key": self.semantic_key,
            "delivery_key": self.delivery_key,
            "facts_sha256": self.facts_sha256,
        }

    def payload(self) -> dict[str, Any]:
        # Return a fresh copy; consumers cannot mutate the certified bytes.
        return cast(dict[str, Any], json.loads(self.canonical_bytes))


def _reject_number(_value: str) -> NoReturn:
    raise ErpContractError("ERP JSON requires integers or explicit decimal strings")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in pairs:
        if name in result:
            raise ErpContractError("ERP JSON has duplicate object keys")
        result[name] = value
    return result


def _check_tree(value: Any, depth: int = 0) -> None:
    if depth > 32:
        raise ErpContractError("ERP JSON nesting exceeds limit")
    if isinstance(value, str):
        if value.strip() != value or any(
            ord(ch) < 32 or 127 <= ord(ch) <= 159 or 0xD800 <= ord(ch) <= 0xDFFF
            for ch in value
        ):
            raise ErpContractError("ERP text is not canonical")
    elif type(value) is int:
        if abs(value) > MAX_SAFE_JSON_INTEGER:
            raise ErpContractError("ERP integer exceeds portable precision")
    elif isinstance(value, bool) or value is None:
        return
    elif isinstance(value, list):
        for item in value:
            _check_tree(item, depth + 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ErpContractError("ERP object key is not text")
            _check_tree(key, depth + 1)
            _check_tree(item, depth + 1)
    else:
        raise ErpContractError("ERP value is not canonical JSON")


def canonical_erp_json(value: object) -> bytes:
    """Stable wire encoding for closed schema fields and portable integers."""
    _check_tree(value)
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")


def erp_facts_digest(record: object) -> str:
    """Digest of the canonical record (kind + facts), not of an external XML."""
    return hashlib.sha256(canonical_erp_json(record)).hexdigest()


@lru_cache(maxsize=1)
def _validator() -> Any:
    # Keep the fiscal core dependency boundary intact; ERP validation is an
    # explicit integration extra. An unavailable validator must fail closed.
    try:
        from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]
    except ImportError as exc:
        raise ErpContractError("ERP schema validator unavailable; install the erp extra") from exc

    # Same blob as the public language-neutral contract. CI checks byte equality.
    schema = json.loads(
        files("kordena_fiscal.integrations")
        .joinpath("erp_contracts", "erp-facts.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _parse(raw: bytes) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ENVELOPE_BYTES:
        raise ErpContractError("ERP envelope size or encoding is invalid")
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_float=_reject_number, parse_constant=_reject_number,
        )
        _check_tree(value)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ErpContractError("ERP JSON is invalid") from exc
    if not isinstance(value, dict) or not _validator().is_valid(value):
        # Never log raw external facts, identifiers, or validator input values.
        raise ErpContractError("ERP envelope does not conform to v1 schema")
    return value


def _month_number(value: str) -> int:
    try:
        parsed = date.fromisoformat(value + "-01")
    except ValueError as exc:
        raise ErpContractError("ERP competence is not a valid calendar month") from exc
    return parsed.year * 12 + parsed.month - 1


def _timestamp(value: str) -> None:
    try:
        if not value.endswith("Z") and (
            value.endswith("-00:00") or int(value[-5:-3]) > 23 or int(value[-2:]) > 59
        ):
            raise ValueError("invalid or unknown offset")
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if instant.utcoffset() is None:
            raise ValueError("timezone required")
    except ValueError as exc:
        raise ErpContractError("ERP timestamp must be a valid offset-aware instant") from exc


def _unique(items: list[dict[str, Any]], field: str) -> None:
    values = [item[field] for item in items]
    if len(set(values)) != len(values):
        raise ErpContractError("ERP record has duplicate entity identifiers")


def _positive_quantity(value: str) -> Decimal:
    number = Decimal(value)
    if number <= 0:
        raise ErpContractError("ERP quantity must be positive")
    return number


def _address(value: dict[str, Any]) -> None:
    if value["country"] == "BR":
        jurisdiction = BrazilianJurisdiction(value["state"], value.get("municipality_ibge"))
        if value["state"] != jurisdiction.state_code:
            raise ErpContractError("ERP Brazilian state code is not canonical")


def _validate_order(facts: dict[str, Any]) -> None:
    lines = facts["lines"]
    _unique(lines, "line_id")
    for line in lines:
        # Commercial reconciliation only, not a fiscal calculation or mapping.
        with localcontext() as ctx:
            ctx.prec = 60
            gross = _positive_quantity(line["quantity"]) * Decimal(line["unit_price"]) * 100
            if int(gross.quantize(Decimal("1"), rounding=ROUND_HALF_UP)) != line["gross_minor"]:
                raise ErpContractError("ERP gross line value differs from declared facts")
    totals = facts["totals"]
    if sum(line["gross_minor"] for line in lines) != totals["items_minor"]:
        raise ErpContractError("ERP item totals differ")
    total = (
        totals["items_minor"] + totals["freight_minor"]
        + totals["other_minor"] - totals["discount_minor"]
    )
    if total != totals["total_minor"]:
        raise ErpContractError("ERP commercial total differs")
    marketplace = facts.get("marketplace")
    if marketplace is not None:
        Cnpj(marketplace["intermediary_cnpj"])
        splits = marketplace["splits"]
        _unique(splits, "split_id")
        if sum(item["amount_minor"] for item in splits) != marketplace["split_total_minor"]:
            raise ErpContractError("ERP marketplace split total differs")


def _validate_adjustment(facts: dict[str, Any]) -> None:
    lines = facts.get("return_lines")
    if facts["adjustment_kind"] == "return":
        if lines is None or facts["direction"] != "decrease":
            raise ErpContractError("ERP return must reference original lines and reduce the order")
        _unique(lines, "original_line_id")
        for line in lines:
            _positive_quantity(line["quantity"])
        if sum(line["amount_minor"] for line in lines) != facts["amount_minor"]:
            raise ErpContractError("ERP return total differs")
    elif lines is not None:
        raise ErpContractError("ERP non-return adjustment cannot contain return lines")


def _validate_batch(facts: dict[str, Any], envelope: dict[str, Any]) -> None:
    first = _month_number(facts["first_month"])
    last = _month_number(facts["last_month"])
    if not 0 <= last - first < MAX_HISTORY_MONTHS:
        raise ErpContractError("ERP batch range must contain one to sixty months")
    if (
        envelope["delivery"]["mode"] != "batch"
        or envelope["delivery"]["batch_id"] != facts["batch_id"]
        or envelope["source"]["external_id"] != facts["batch_id"]
        or envelope["competence"] != facts["first_month"]
    ):
        raise ErpContractError("ERP batch manifest identity differs")
    expected = {
        (month, kind)
        for month in range(first, last + 1)
        for kind in facts["expected_artifact_kinds"]
    }
    actual: set[tuple[int, str]] = set()
    for row in facts["coverage"]:
        key = (_month_number(row["month"]), row["artifact_kind"])
        if key in actual or key not in expected:
            raise ErpContractError("ERP batch coverage is duplicate or outside the request")
        actual.add(key)
        status = row["status"]
        count = row["artifact_count"]
        if status in {"partial", "missing"} and "reason" not in row:
            raise ErpContractError("ERP coverage gap requires an explicit reason")
        if (status == "available" and count == 0) or (status == "missing" and count != 0):
            raise ErpContractError("ERP coverage status conflicts with the artifact count")
    if actual != expected:
        raise ErpContractError("ERP batch coverage must explicitly include all requested cells")


def _validate_record(envelope: dict[str, Any], binding: ErpInstallationBinding) -> None:
    record = envelope["record"]
    kind, facts = record["kind"], record["facts"]
    if kind in {"company", "branch"}:
        Cnpj(facts["cnpj"])
    if kind == "installation" and facts["external_account_id"] != binding.external_account_id:
        raise ErpContractError("ERP account differs from the installation")
    if kind == "branch":
        if facts["company_external_id"] != binding.external_company_id:
            raise ErpContractError("ERP branch company differs from the installation")
        if facts["address"]["country"] != "BR":
            raise ErpContractError("ERP fiscal branch requires Brazilian jurisdiction")
        _address(facts["address"])
    elif kind == "company":
        if envelope["source"]["external_id"] != binding.external_company_id:
            raise ErpContractError("ERP company differs from the installation")
    elif kind == "partner":
        document = facts["document"]
        if document["kind"] == "cpf":
            Cpf(document["value"])
        elif document["kind"] == "cnpj":
            Cnpj(document["value"])
        elif document["country"] == "BR":
            raise ErpContractError("ERP Brazilian partner requires canonical CPF or CNPJ")
        if "address" in facts:
            _address(facts["address"])
    elif kind in {"sale", "purchase"}:
        _validate_order(facts)
    elif kind == "adjustment":
        _validate_adjustment(facts)
    elif kind == "payment":
        _timestamp(facts["occurred_at"])
    elif kind in {"fiscal_document", "assessment", "historical_artifact"}:
        Cnpj(facts["issuer_cnpj"])
        if kind == "fiscal_document" and facts["xml"]["media_type"] not in {
            "application/xml", "text/xml",
        }:
            raise ErpContractError("ERP fiscal document requires an XML evidence reference")
        if kind == "historical_artifact":
            artifact_kind = facts["artifact_kind"]
            media = facts["evidence"]["media_type"]
            if artifact_kind.endswith("_xml") and media not in {"application/xml", "text/xml"}:
                raise ErpContractError("ERP XML artifact media type differs")
            if artifact_kind.startswith("efd_") and media != "text/plain":
                raise ErpContractError("ERP EFD artifact must reference text evidence")
    elif kind == "batch_manifest":
        _validate_batch(facts, envelope)
    elif kind == "fiscal_result":
        _unique(facts["tax_lines"], "line_id")


def _key(prefix: str, values: tuple[str, ...]) -> str:
    return hashlib.sha256(canonical_erp_json([prefix, *values])).hexdigest()


def _validate(
    raw: bytes, binding: ErpInstallationBinding, *, outbound: bool,
    expected_document_id: str | None = None, expected_result_reference: str | None = None,
    expected_archive_sha256: str | None = None,
) -> ValidatedErpEnvelope:
    if not isinstance(binding, ErpInstallationBinding):
        raise ErpContractError("ERP requires a server-resolved installation")
    envelope = _parse(raw)
    source, record = envelope["source"], envelope["record"]
    kind = record["kind"]
    if (kind == "fiscal_result") != outbound:
        raise ErpContractError("ERP record direction is not permitted")
    if (
        envelope["scope"] != binding.scope_claims()
        or envelope["correlation_id"] != binding.scope.correlation_id
        or any(source[name] != value for name, value in binding.source_claims().items())
    ):
        raise ErpContractError("ERP identity claims differ from the canonical binding")
    if kind == "branch" and source["external_id"] != binding.external_branch_id:
        raise ErpContractError("ERP branch differs from the installation")
    if outbound and (
        not expected_document_id or not expected_result_reference or not expected_archive_sha256
        or record["facts"]["document_id"] != expected_document_id
        or record["facts"]["result_reference"] != expected_result_reference
        or record["facts"]["archive_reference"]["sha256"] != expected_archive_sha256
    ):
        raise ErpContractError("ERP result differs from the canonical result reference")
    _month_number(envelope["competence"])
    _timestamp(source["occurred_at"])
    _timestamp(source["observed_at"])
    facts_digest = erp_facts_digest(record)
    if envelope["facts_sha256"] != facts_digest:
        raise ErpContractError("ERP record digest differs")
    try:
        _validate_record(envelope, binding)
    except FiscalValidationError as exc:
        if isinstance(exc, ErpContractError):
            raise
        raise ErpContractError("ERP record contains invalid fiscal identifiers") from exc
    partition = binding.identity_material
    semantic = _key(
        "nfcore.erp.semantic/v1",
        (*partition, kind, source["external_id"], source["source_version"]),
    )
    delivery = envelope["delivery"]
    mode = delivery["mode"]
    delivery_parts: tuple[str, ...]
    if mode == "event":
        delivery_parts = (delivery["event_id"],)
    elif mode == "api":
        delivery_parts = (delivery["request_id"],)
    else:
        delivery_parts = (delivery["batch_id"], str(delivery["sequence"]))
    return ValidatedErpEnvelope(
        canonical_bytes=canonical_erp_json(envelope),
        record_kind=kind,
        semantic_key=semantic,
        delivery_key=_key("nfcore.erp.delivery/v1", (*partition, mode, *delivery_parts)),
        facts_sha256=facts_digest,
        source_sha256=source["source_sha256"],
    )


def validate_erp_ingress(raw: bytes, binding: ErpInstallationBinding) -> ValidatedErpEnvelope:
    """Validate claims against trusted context; no ingestion or fiscal mutation."""
    return _validate(raw, binding, outbound=False)


def validate_erp_fiscal_result(
    raw: bytes,
    binding: ErpInstallationBinding,
    *,
    expected_document_id: str,
    expected_result_reference: str,
    expected_archive_sha256: str,
) -> ValidatedErpEnvelope:
    """Validate a trusted Core projection, not an external declaration of result.

    The projector must load the actual scoped canonical archive/result. This
    function does not fetch evidence or authorize sending it to a provider.
    """
    return _validate(
        raw, binding, outbound=True, expected_document_id=expected_document_id,
        expected_result_reference=expected_result_reference,
        expected_archive_sha256=expected_archive_sha256,
    )
