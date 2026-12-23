"""Offline documentary coverage; never an issuer, routing or readiness authority."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import lru_cache
from importlib.resources import files

from kordena_fiscal.domain import FiscalDomainError
from kordena_fiscal.runtime.ibge_municipality_catalog import municipality_catalog

from .national_priority_inventory import NAT_PRIORITY_PILOTS

CATALOG_SHA256 = "4496313ad0832ec5528c9a57d91767151b8924e5fd8608d57c9b3403fb0e46a8"
CATALOG_RESOURCE = "official/national_expansion_20261221.json"
EVIDENCE_RESOURCE = "official/national_municipal_evidence_20261221.json"
EVIDENCE_SHA256 = "0fe118da9a8645fe5cf33d5207857ace9bc25866422839bda20244eddc9b6996"


class DocumentaryStatus(StrEnum):
    DOCS_AUDITED = "docs_audited"
    DOCS_READY_AUDIT_PENDING = "docs_ready_audit_pending"
    REQUIRES_BR_NETWORK_CHECK = "requires_br_network_check"


class NationalExpansionUnavailableError(FiscalDomainError):
    """The documentary snapshot cannot be established."""


@dataclass(frozen=True, slots=True)
class DocumentaryGroup:
    uf: str
    wave: int
    document_status: DocumentaryStatus
    municipality_codes: tuple[str, ...]
    source_documents: tuple[str, ...]
    audited_municipality_codes: tuple[str, ...] = ()

    def status_for(self, municipality_code: str) -> DocumentaryStatus:
        """Effective documentary status; group status remains the historical baseline."""
        if municipality_code not in self.municipality_codes:
            raise ValueError("municipality not in documentary group")
        if municipality_code in self.audited_municipality_codes:
            return DocumentaryStatus.DOCS_AUDITED
        return self.document_status


def _sources(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError("source documents")
    if any(
        not isinstance(item, str)
        or not item
        or not (item.endswith(".md") or item.endswith(".json"))
        or not all(ch.isascii() and (ch.isalnum() or ch in "_.-") for ch in item)
        for item in value
    ):
        raise ValueError("source document name")
    return tuple(value)


def _parse_catalog(raw: bytes) -> tuple[DocumentaryGroup, ...]:
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or set(data) != {
            "schema", "as_of", "is_runtime_authority", "groups", "national_documents",
            "municipal_evidence_resource", "municipal_evidence_sha256",
            "municipal_documentary_promotions",
        }
        or data["schema"] != "nfcore.national-expansion-documentary/v1"
        or data["as_of"] != "2026-12-21"
        or data["is_runtime_authority"] is not False
        or data["municipal_evidence_resource"] != EVIDENCE_RESOURCE
        or data["municipal_evidence_sha256"] != EVIDENCE_SHA256
        or not isinstance(data["groups"], list)
    ):
        raise ValueError("documentary catalog schema")
    _sources(data["national_documents"])
    promotions = data["municipal_documentary_promotions"]
    if (
        not isinstance(promotions, dict)
        or set(promotions) != {
            "as_of", "national_contract", "is_runtime_authority", "municipalities",
        }
        or promotions["as_of"] != "2026-12-23"
        or promotions["national_contract"] != "contracts/official/drive_20261221/national_1_02"
        or promotions["is_runtime_authority"] is not False
        or not isinstance(promotions["municipalities"], list)
    ):
        raise ValueError("documentary promotions schema")
    promoted: set[str] = set()
    for promotion in promotions["municipalities"]:
        if (
            not isinstance(promotion, dict)
            or set(promotion) != {
                "ibge", "effective_from", "scope", "sources", "is_runtime_authority",
            }
            or not isinstance(promotion["ibge"], str)
            or promotion["ibge"] in promoted
            or promotion["is_runtime_authority"] is not False
            or not isinstance(promotion["effective_from"], str)
            or date.fromisoformat(promotion["effective_from"])
            > date.fromisoformat(promotions["as_of"])
            or not isinstance(promotion["scope"], str)
            or not promotion["scope"].strip()
            or not isinstance(promotion["sources"], list)
            or not promotion["sources"]
            or any(not isinstance(s, str) or not s.strip() for s in promotion["sources"])
        ):
            raise ValueError("documentary promotion evidence")
        promoted.add(promotion["ibge"])
    geography = municipality_catalog()
    groups: list[DocumentaryGroup] = []
    seen: set[str] = set()
    keys: set[tuple[str, int]] = set()
    for row in data["groups"]:
        if not isinstance(row, dict) or set(row) != {
            "uf", "wave", "document_status", "municipality_codes", "source_documents",
        }:
            raise ValueError("group schema")
        uf, wave = row["uf"], row["wave"]
        if not isinstance(uf, str) or len(uf) != 2 or type(wave) is not int or wave not in (1, 2):
            raise ValueError("group identity")
        if (uf, wave) in keys:
            raise ValueError("duplicate group")
        keys.add((uf, wave))
        status = DocumentaryStatus(row["document_status"])
        if uf in {"PI", "RO", "AC", "RR", "AP", "DF", "SP"} and (
            status is not DocumentaryStatus.REQUIRES_BR_NETWORK_CHECK
        ):
            raise ValueError("Brazil network check required")
        if (uf, wave) == ("GO", 2) and status is not DocumentaryStatus.DOCS_READY_AUDIT_PENDING:
            raise ValueError("GO wave 2 audit pending")
        codes = row["municipality_codes"]
        if not isinstance(codes, list) or not codes:
            raise ValueError("municipality codes")
        for code in codes:
            if (
                not isinstance(code, str)
                or code in seen
                or code not in geography
                or geography[code][0] != uf
            ):
                raise ValueError("unknown, duplicate or mismatched IBGE code")
            seen.add(code)
        audited = tuple(code for code in codes if code in promoted)
        if audited and status is not DocumentaryStatus.DOCS_READY_AUDIT_PENDING:
            raise ValueError("promotion requires previous pending status")
        groups.append(DocumentaryGroup(uf, wave, status, tuple(codes), _sources(
            row["source_documents"],
        ), audited))
    if not promoted <= seen:
        raise ValueError("unknown promoted municipality")
    if len(groups) != 38 or len(seen) != 298 or len({g.uf for g in groups}) != 27:
        raise ValueError("snapshot completeness")
    if any(pilot.municipality_ibge not in seen for pilot in NAT_PRIORITY_PILOTS):
        raise ValueError("existing priority pilot missing")
    return tuple(groups)



def _validate_municipal_evidence(
    raw: bytes, groups: tuple[DocumentaryGroup, ...],
) -> None:
    """Validate the immutable baseline annex against baseline group status."""
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or set(data) != {
            "schema", "as_of", "is_runtime_authority", "field_semantics", "municipalities",
        }
        or data["schema"] != "nfcore.national-municipal-operational-evidence/v1"
        or data["as_of"] != "2026-12-21"
        or data["is_runtime_authority"] is not False
        or not isinstance(data["municipalities"], list)
    ):
        raise ValueError("municipal evidence schema")
    expected = {
        code: (group.uf, group.document_status.value)
        for group in groups for code in group.municipality_codes
    }
    geography = municipality_catalog()
    seen: set[str] = set()
    for row in data["municipalities"]:
        if not isinstance(row, dict) or set(row) != {
            "ibge", "uf", "municipality", "document_status", "source_documents",
            "channel_hints", "provider_nfse", "rps_series", "rps_type", "rounding_rule",
            "cancellation_window", "dual_routing", "is_runtime_authority",
            "reported_dual_routing", "hint_source", "primary_evidence", "verified_field_scope",
        }:
            raise ValueError("municipal evidence row")
        code = row["ibge"]
        if (
            not isinstance(code, str)
            or code in seen
            or expected.get(code) != (row["uf"], row["document_status"])
            or code not in geography
            or geography[code][1] != row["municipality"]
            or row["is_runtime_authority"] is not False
        ):
            raise ValueError("municipal evidence identity or authority")
        seen.add(code)
        for key in ("source_documents", "channel_hints", "primary_evidence"):
            values = row[key]
            if not isinstance(values, list) or any(
                not isinstance(value, str) or not value.strip() for value in values
            ):
                raise ValueError("municipal evidence provenance")
        if not row["source_documents"]:
            raise ValueError("municipal source missing")
        if row["channel_hints"] and not row["hint_source"]:
            raise ValueError("research hint without source")
        for key in ("provider_nfse", "rps_series", "rps_type", "rounding_rule"):
            value = row[key]
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError("municipal evidence value")
        for key in ("dual_routing", "reported_dual_routing"):
            if row[key] is not None and type(row[key]) is not bool:
                raise ValueError("municipal routing evidence flag")
        if row["reported_dual_routing"] is not None and not row["hint_source"]:
            raise ValueError("reported routing without source")
        window = row["cancellation_window"]
        if window is not None and (
            not isinstance(window, dict)
            or set(window) != {"value", "basis", "scope"}
            or any(not isinstance(v, str) or not v.strip() for v in window.values())
        ):
            raise ValueError("municipal cancellation evidence")
        observational_keys = (
            "provider_nfse", "rps_series", "rps_type", "rounding_rule",
            "cancellation_window", "dual_routing",
        )
        if any(row[key] is not None for key in observational_keys) and (
            not row["primary_evidence"]
            or not isinstance(row["verified_field_scope"], str)
            or not row["verified_field_scope"].strip()
        ):
            raise ValueError("municipal evidence value without scoped primary source")
    if seen != set(expected):
        raise ValueError("municipal evidence coverage")


@lru_cache(maxsize=1)
def national_expansion_catalog() -> tuple[DocumentaryGroup, ...]:
    """Return the immutable, hash-pinned documentary snapshot, offline."""
    try:
        raw = files("kordena_fiscal.runtime").joinpath(CATALOG_RESOURCE).read_bytes()
        if hashlib.sha256(raw).hexdigest() != CATALOG_SHA256:
            raise ValueError("catalog digest")
        groups = _parse_catalog(raw)
        evidence = files("kordena_fiscal.runtime").joinpath(EVIDENCE_RESOURCE).read_bytes()
        if hashlib.sha256(evidence).hexdigest() != EVIDENCE_SHA256:
            raise ValueError("municipal evidence digest")
        _validate_municipal_evidence(evidence, groups)
        return groups
    except (OSError, ValueError, TypeError) as exc:
        raise NationalExpansionUnavailableError("Documentary catalog unavailable") from exc
