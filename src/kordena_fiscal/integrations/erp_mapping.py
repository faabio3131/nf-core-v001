"""ERP-05: pinned, reversible structural mapping of facts, never fiscal execution."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, NoReturn

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.erp_contract import (
    ERP_FACTS_VERSION,
    MAX_ENVELOPE_BYTES,
    MAX_SAFE_JSON_INTEGER,
    ErpContractError,
    ValidatedErpEnvelope,
    canonical_erp_json,
    erp_facts_digest,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ResolvedErpConnector,
)

MAPPING_VERSION = "nfcore.erp-mapping/v1"
MAX_MAPPING_BYTES = 131_072
MAX_RULES = 512
MAX_PATH_DEPTH = 12
MAX_RULE_DEPTH = 8
MAX_ARRAY_ITEMS = 10_000

_PATH_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_DECIMAL_COMMA = re.compile(r"(0|[1-9][0-9]{0,11}),[0-9]{1,10}")
_DECIMAL_DOT = re.compile(r"(0|[1-9][0-9]{0,11})\.[0-9]{1,10}")
_MONEY = re.compile(r"(0|[1-9][0-9]{0,12})\.[0-9]{2}")
_MONTH = re.compile(r"(0[1-9]|1[0-2])/[0-9]{4}")
_CANONICAL_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")
_INSTANT = re.compile(
    r"[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"[+-][0-9]{2}:[0-9]{2}"
)
_CANONICAL_INSTANT = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"[+-][0-9]{2}:[0-9]{2}"
)
_TRANSFORMS = frozenset({
    "copy", "scalar_array", "object", "array", "integer_text",
    "decimal_comma", "minor_from_decimal", "month_mmyyyy", "instant_dmy",
    "currency_lower",
})
_ROOT_FIELDS = frozenset({
    "external_id", "source_version", "occurred_at", "competence", "facts",
})
_INBOUND_KINDS = frozenset({
    "installation", "company", "branch", "partner", "product", "sale",
    "purchase", "adjustment", "payment", "fiscal_document", "assessment",
    "historical_artifact", "batch_manifest",
})
# Classification and historical tax observations are evidence, not decisions.
# Only direct copies and structural containers are permitted in these paths.
_EVIDENCE_FIELDS = frozenset({
    "classification_hints", "cfop", "ncm", "evidence", "xml", "tax_code",
    "reported_base_minor", "reported_amount_minor", "cnpj", "cpf",
    "issuer_cnpj", "intermediary_cnpj", "document", "access_key",
})
_FORBIDDEN_FIELDS = frozenset({
    "cst", "csosn", "aliquota", "tax_rate", "tax_formula", "rounding",
    "fiscal_result", "tax_lines", "cbenef", "vicmsdeson_minor", "ibs_minor",
    "cbs_minor", "ibs_cbs_base_minor", "cst_ibs_cbs", "cclasstrib",
})


class ErpMappingError(ErpContractError):
    """Invalid mapping configuration or authority; no result is admitted."""


class _Review(Exception):
    def __init__(self, code: str, path: tuple[str, ...] = ()) -> None:
        super().__init__(code)
        self.code = code
        self.path = path


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _reject_number(_value: str) -> NoReturn:
    raise ErpMappingError("ERP mapping requires portable integers or decimal strings")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ErpMappingError("ERP mapping JSON contains duplicate keys")
        result[key] = value
    return result


def _decode(raw: bytes, limit: int) -> dict[str, Any]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= limit:
        raise ErpMappingError("ERP mapping JSON size or encoding is invalid")
    try:
        value = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_float=_reject_number, parse_constant=_reject_number,
        )
        canonical_erp_json(value)
    except (ValueError, RecursionError, ErpContractError) as exc:
        raise ErpMappingError("ERP mapping JSON is invalid") from exc
    if not isinstance(value, dict):
        raise ErpMappingError("ERP mapping requires a JSON object")
    return value


def _text(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 128 and value.strip() == value


def _positive_revision(value: object) -> bool:
    return type(value) is int and 1 <= value <= 2_147_483_647


def _path(value: object) -> tuple[str, ...]:
    if (
        not isinstance(value, list)
        or not 0 < len(value) <= MAX_PATH_DEPTH
        or not all(isinstance(part, str) and _PATH_TOKEN.fullmatch(part) for part in value)
    ):
        raise ErpMappingError("ERP mapping field path is invalid")
    return tuple(value)


@dataclass(frozen=True, slots=True)
class _Rule:
    source: tuple[str, ...]
    target: tuple[str, ...]
    transform: str
    required: bool
    children: tuple[_Rule, ...]


def _overlap(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    return a[:len(b)] == b or b[:len(a)] == a


def _compile(
    rows: object, *, depth: int = 0, prefix: tuple[str, ...] = (),
    budget: list[int],
) -> tuple[_Rule, ...]:
    if not isinstance(rows, list) or not rows or depth > MAX_RULE_DEPTH:
        raise ErpMappingError("ERP mapping rule collection is invalid")
    rules: list[_Rule] = []
    for row in rows:
        budget[0] += 1
        if budget[0] > MAX_RULES:
            raise ErpMappingError("ERP mapping exceeds rule limit")
        if not isinstance(row, dict):
            raise ErpMappingError("ERP mapping rule is invalid")
        transform = row.get("transform")
        if not isinstance(transform, str) or transform not in _TRANSFORMS:
            raise ErpMappingError("ERP mapping transform is not allowed")
        compound = transform in {"object", "array"}
        keys = {"source", "target", "transform", "required"}
        if compound:
            keys.add("rules")
        if set(row) != keys or type(row.get("required")) is not bool:
            raise ErpMappingError("ERP mapping rule has an unsupported field")
        source, target = _path(row["source"]), _path(row["target"])
        full = prefix + target
        if full[0] not in _ROOT_FIELDS or (
            full[0] != "facts" and len(full) != 1
        ):
            raise ErpMappingError("ERP mapping target is outside the facts boundary")
        if full == ("facts",) and transform != "object":
            raise ErpMappingError("ERP facts require explicit structural mapping")
        if any(part.casefold() in _FORBIDDEN_FIELDS for part in full):
            raise ErpMappingError("ERP mapping cannot author fiscal decisions")
        if set(full) & _EVIDENCE_FIELDS and transform not in {"copy", "object", "array"}:
            raise ErpMappingError("ERP fiscal evidence must be copied without inference")
        if transform == "currency_lower" and full[-1] != "currency":
            raise ErpMappingError("ERP currency transform requires a currency field")
        if transform == "minor_from_decimal" and (
            not full[-1].endswith("_minor") or set(full) & _EVIDENCE_FIELDS
        ):
            raise ErpMappingError("ERP minor-unit conversion requires a commercial field")
        if transform == "integer_text" and not (
            full[-1] in {"external_id", "source_version"} or full[-1].endswith("_id")
        ):
            raise ErpMappingError("ERP integer identifier transform requires an ID field")
        if any(_overlap(source, rule.source) or _overlap(target, rule.target) for rule in rules):
            raise ErpMappingError("ERP mapping paths collide or overlap")
        children = (
            _compile(row["rules"], depth=depth + 1, prefix=full, budget=budget)
            if compound else ()
        )
        rules.append(_Rule(source, target, transform, row["required"], children))
    return tuple(rules)


@dataclass(frozen=True, slots=True)
class _Plan:
    mapping_id: str
    revision: int
    provider: str
    product: str
    product_version: str
    manifest_sha256: str
    source_contract_sha256: str
    configuration_reference: str
    configuration_revision: int
    operation_id: str
    record_kind: str
    rules: tuple[_Rule, ...]


def _load(raw: bytes, approved_sha256: str) -> _Plan:
    if (
        not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_MAPPING_BYTES
        or not isinstance(approved_sha256, str) or not _DIGEST.fullmatch(approved_sha256)
        or _sha(raw) != approved_sha256
    ):
        raise ErpMappingError("ERP mapping differs from its approved digest")
    value = _decode(raw, MAX_MAPPING_BYTES)
    names = {
        "mapping_id", "provider", "product", "product_version", "configuration_reference",
        "operation_id", "record_kind",
    }
    digests = {"manifest_sha256", "source_contract_sha256"}
    revisions = {"revision", "configuration_revision"}
    if (
        set(value) != names | digests | revisions | {"mapping_version", "rules"}
        or value["mapping_version"] != MAPPING_VERSION
        or not all(_text(value[key]) for key in names)
        or not all(
            isinstance(value[key], str) and _DIGEST.fullmatch(value[key]) for key in digests
        )
        or not all(_positive_revision(value[key]) for key in revisions)
        or value["record_kind"] not in _INBOUND_KINDS
    ):
        raise ErpMappingError("ERP mapping profile is outside the closed v1 contract")
    rules = _compile(value["rules"], budget=[0])
    if {rule.target[0] for rule in rules} != _ROOT_FIELDS:
        raise ErpMappingError("ERP mapping profile omits an envelope fact")
    return _Plan(
        mapping_id=value["mapping_id"], revision=value["revision"],
        provider=value["provider"], product=value["product"],
        product_version=value["product_version"], manifest_sha256=value["manifest_sha256"],
        source_contract_sha256=value["source_contract_sha256"],
        configuration_reference=value["configuration_reference"],
        configuration_revision=value["configuration_revision"],
        operation_id=value["operation_id"], record_kind=value["record_kind"], rules=rules,
    )


_MISSING = object()


def _get(root: dict[str, Any], path: tuple[str, ...]) -> Any:
    value: Any = root
    for part in path:
        if not isinstance(value, dict):
            raise _Review("incompatible_structure")
        if part not in value:
            return _MISSING
        value = value[part]
    return value


def _put(root: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    parent = root
    for part in path[:-1]:
        parent = parent.setdefault(part, {})
    if path[-1] in parent:
        raise ErpMappingError("ERP mapping output collision")
    parent[path[-1]] = value


def _scalar(value: object) -> bool:
    return value is None or type(value) in {str, int, bool}


def _instant(value: str, reverse: bool) -> str:
    pattern = _CANONICAL_INSTANT if reverse else _INSTANT
    if not pattern.fullmatch(value):
        raise _Review("incompatible_value")
    if reverse:
        output = value[8:10] + "/" + value[5:7] + "/" + value[:4] + " " + value[11:]
        canonical = value
    else:
        output = value[6:10] + "-" + value[3:5] + "-" + value[:2] + "T" + value[11:]
        canonical = output
    try:
        # fromisoformat normalizes invalid minute offsets, so check explicitly.
        if (
            canonical.endswith("-00:00") or int(canonical[-5:-3]) > 23
            or int(canonical[-2:]) > 59
        ):
            raise ValueError
        datetime.fromisoformat(canonical)
    except ValueError as exc:
        raise _Review("incompatible_value") from exc
    return output


def _convert(value: Any, rule: _Rule, reverse: bool) -> Any:
    mode = rule.transform
    if mode == "copy" and _scalar(value):
        return value
    if mode == "scalar_array" and isinstance(value, list) and (
        len(value) <= MAX_ARRAY_ITEMS and all(_scalar(item) for item in value)
    ):
        return list(value)
    if mode == "object" and isinstance(value, dict):
        return _apply(value, rule.children, reverse)
    if mode == "array" and isinstance(value, list) and (
        len(value) <= MAX_ARRAY_ITEMS and all(isinstance(item, dict) for item in value)
    ):
        return [_apply(item, rule.children, reverse) for item in value]
    if mode == "integer_text":
        if reverse and isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,15}", value):
            number = int(value)
            if number <= MAX_SAFE_JSON_INTEGER:
                return number
        if not reverse and type(value) is int and 0 <= value <= MAX_SAFE_JSON_INTEGER:
            return str(value)
    if mode == "decimal_comma" and isinstance(value, str):
        if reverse and _DECIMAL_DOT.fullmatch(value):
            return value.replace(".", ",")
        if not reverse and _DECIMAL_COMMA.fullmatch(value):
            return value.replace(",", ".")
    if mode == "minor_from_decimal":
        if reverse and type(value) is int and 0 <= value <= 999_999_999_999_999:
            return f"{value // 100}.{value % 100:02d}"
        if not reverse and isinstance(value, str) and _MONEY.fullmatch(value):
            whole, cents = value.split(".")
            return int(whole) * 100 + int(cents)
    if mode == "month_mmyyyy" and isinstance(value, str):
        if reverse and _CANONICAL_MONTH.fullmatch(value) and value[:4] != "0000":
            return value[5:] + "/" + value[:4]
        if not reverse and _MONTH.fullmatch(value) and value[3:] != "0000":
            return value[3:] + "-" + value[:2]
    if mode == "instant_dmy" and isinstance(value, str):
        return _instant(value, reverse)
    if mode == "currency_lower":
        # ERP-02 only accepts BRL. No exchange rate, default or guessed currency.
        if reverse and value == "BRL":
            return "brl"
        if not reverse and value == "brl":
            return "BRL"
    raise _Review("incompatible_value")


def _apply(
    source: dict[str, Any], rules: tuple[_Rule, ...], reverse: bool = False,
) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for rule in rules:
        origin, target = (rule.target, rule.source) if reverse else (rule.source, rule.target)
        try:
            value = _get(source, origin)
            if value is _MISSING:
                if rule.required:
                    raise _Review("missing_field")
                continue
            _put(output, target, _convert(value, rule, reverse))
        except _Review as exc:
            # Only approved field paths, never untrusted keys or values.
            raise _Review(exc.code, rule.target + exc.path) from None
    return output


@dataclass(frozen=True, slots=True)
class MappingProvenance:
    mapping_id: str
    mapping_revision: int
    mapping_sha256: str
    manifest_sha256: str
    source_contract_sha256: str
    configuration_revision: int
    binding_sha256: str
    source_sha256: str
    canonical_source_sha256: str
    facts_sha256: str


@dataclass(frozen=True, slots=True)
class MappingReview:
    """A redacted review signal, never a validated or persisted record."""

    reason: str
    mapping_sha256: str
    source_sha256: str | None
    field_path: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MappedErpFacts:
    envelope: ValidatedErpEnvelope = field(repr=False)
    provenance: MappingProvenance


def _binding_digest(resolved: ResolvedErpConnector) -> str:
    selection = resolved.selection
    return _sha(canonical_erp_json([
        *selection.binding.identity_material, selection.binding.product_version,
        selection.configuration_reference, selection.configuration_revision,
        resolved.operation.operation_id,
    ]))


def _project(envelope: dict[str, Any]) -> dict[str, Any]:
    return {
        "external_id": envelope["source"]["external_id"],
        "source_version": envelope["source"]["source_version"],
        "occurred_at": envelope["source"]["occurred_at"],
        "competence": envelope["competence"],
        "facts": envelope["record"]["facts"],
    }


class ErpMappingEngine:
    """Compose only with trusted, digest-pinned server configuration.

    No new authority, credential access, network, persistence, evaluator,
    template code, fiscal result projector or external dispatch. Runtime
    resolution and canonical validation remain ERP-03/02 responsibilities.
    """

    def __init__(
        self, runtime: ErpConnectorRuntime, *, mapping: bytes, approved_sha256: str,
    ) -> None:
        self._runtime = runtime
        self._plan = _load(mapping, approved_sha256)
        self._sha256 = approved_sha256

    def _resolve(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
    ) -> ResolvedErpConnector:
        if (
            not isinstance(scope, ExecutionScope)
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            raise ErpMappingError("ERP mapping is available only in internal homologation")
        resolved = self._runtime.resolve(scope, installation_id, operation_id)
        plan = self._plan
        selection = resolved.selection
        key = resolved.descriptor.key
        if (
            (key.provider, key.product, key.product_version)
            != (plan.provider, plan.product, plan.product_version)
            or resolved.descriptor.manifest_sha256 != plan.manifest_sha256
            or resolved.descriptor.source_sha256 != plan.source_contract_sha256
            or selection.configuration_reference != plan.configuration_reference
            or selection.configuration_revision != plan.configuration_revision
            or operation_id != plan.operation_id
            or plan.record_kind not in resolved.operation.record_kinds
            or resolved.descriptor.engine != "canonical_facts_sandbox"
        ):
            raise ErpMappingError("ERP mapping is not pinned to the current installation selection")
        return resolved

    def map(
        self, scope: ExecutionScope, installation_id: str, operation_id: str, raw: bytes,
        *, observed_at: str, delivery: dict[str, object], causation_id: str | None = None,
    ) -> MappedErpFacts | MappingReview:
        """Transform untrusted bytes; explicit metadata comes from trusted composition."""
        resolved = self._resolve(scope, installation_id, operation_id)
        if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ENVELOPE_BYTES:
            return MappingReview("invalid_source", self._sha256, None)
        source_sha = _sha(raw)
        try:
            source = _decode(raw, MAX_ENVELOPE_BYTES)
        except ErpMappingError:
            return MappingReview("invalid_source", self._sha256, source_sha)
        try:
            projected = _apply(source, self._plan.rules)
            if set(projected) != _ROOT_FIELDS:
                raise _Review("missing_field")
            restored = _apply(projected, self._plan.rules, reverse=True)
            source_canonical = canonical_erp_json(source)
            if canonical_erp_json(restored) != source_canonical:
                raise _Review("source_drift")
        except _Review as exc:
            return MappingReview(exc.code, self._sha256, source_sha, exc.path)
        binding = resolved.selection.binding
        record = {"kind": self._plan.record_kind, "facts": projected["facts"]}
        envelope = {
            "contract_version": ERP_FACTS_VERSION,
            "scope": binding.scope_claims(),
            "source": {
                **binding.source_claims(),
                "external_id": projected["external_id"],
                "source_version": projected["source_version"],
                "source_sha256": source_sha,
                "occurred_at": projected["occurred_at"],
                "observed_at": observed_at,
            },
            "correlation_id": scope.correlation_id,
            "causation_id": causation_id,
            "competence": projected["competence"],
            "delivery": delivery,
            "record": record,
            "facts_sha256": erp_facts_digest(record),
        }
        # First recheck selection to distinguish authority drift from invalid facts.
        if self._resolve(scope, installation_id, operation_id) != resolved:
            raise ErpMappingError("ERP installation changed during mapping")
        try:
            validated = self._runtime.validate_facts(
                scope, installation_id, operation_id, canonical_erp_json(envelope),
            )
        except ErpContractError:
            # Recheck authorization after failed validation. No source values escape.
            if self._resolve(scope, installation_id, operation_id) != resolved:
                raise ErpMappingError("ERP installation changed during mapping") from None
            return MappingReview("contract_rejected", self._sha256, source_sha)
        if self._resolve(scope, installation_id, operation_id) != resolved:
            raise ErpMappingError("ERP installation changed during mapping")
        return MappedErpFacts(
            validated,
            MappingProvenance(
                self._plan.mapping_id, self._plan.revision, self._sha256,
                self._plan.manifest_sha256, self._plan.source_contract_sha256,
                self._plan.configuration_revision, _binding_digest(resolved), source_sha,
                _sha(source_canonical), validated.facts_sha256,
            ),
        )

    def reconstruct_source(
        self, scope: ExecutionScope, installation_id: str, operation_id: str,
        result: MappedErpFacts,
    ) -> bytes:
        """Audit-only inverse; canonical source bytes, not transport or original whitespace."""
        resolved = self._resolve(scope, installation_id, operation_id)
        if not isinstance(result, MappedErpFacts):
            raise ErpMappingError("ERP inverse requires a successful scoped mapping")
        provenance = result.provenance
        if (
            provenance.mapping_sha256 != self._sha256
            or provenance.mapping_id != self._plan.mapping_id
            or provenance.mapping_revision != self._plan.revision
            or provenance.manifest_sha256 != self._plan.manifest_sha256
            or provenance.source_contract_sha256 != self._plan.source_contract_sha256
            or provenance.configuration_revision != self._plan.configuration_revision
            or provenance.binding_sha256 != _binding_digest(resolved)
            or provenance.source_sha256 != result.envelope.source_sha256
            or provenance.facts_sha256 != result.envelope.facts_sha256
            or result.envelope.record_kind != self._plan.record_kind
        ):
            raise ErpMappingError("ERP inverse provenance differs")
        validated = self._runtime.validate_facts(
            scope, installation_id, operation_id, result.envelope.canonical_bytes,
        )
        if validated != result.envelope:
            raise ErpMappingError("ERP inverse envelope differs")
        try:
            restored = canonical_erp_json(
                _apply(_project(validated.payload()), self._plan.rules, True),
            )
        except _Review as exc:
            raise ErpMappingError("ERP inverse is incompatible with the mapping") from exc
        if (
            _sha(restored) != provenance.canonical_source_sha256
            or self._resolve(scope, installation_id, operation_id) != resolved
        ):
            raise ErpMappingError("ERP inverse provenance or installation changed")
        return restored
