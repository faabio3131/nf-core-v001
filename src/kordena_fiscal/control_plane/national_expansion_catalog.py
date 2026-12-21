"""Offline documentary coverage; never an issuer, routing or readiness authority."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from importlib.resources import files

from kordena_fiscal.domain import FiscalDomainError
from kordena_fiscal.runtime.ibge_municipality_catalog import municipality_catalog

from .national_priority_inventory import NAT_PRIORITY_PILOTS

CATALOG_SHA256 = "5bf13471da146ffa1d44eda02517b8a238ef2393a072e84dbb77b181fb5d6d43"
CATALOG_RESOURCE = "official/national_expansion_20261221.json"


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
        }
        or data["schema"] != "nfcore.national-expansion-documentary/v1"
        or data["as_of"] != "2026-12-21"
        or data["is_runtime_authority"] is not False
        or not isinstance(data["groups"], list)
    ):
        raise ValueError("documentary catalog schema")
    _sources(data["national_documents"])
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
        if uf in {"PI", "RO", "AC", "RR", "AP"} and (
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
        groups.append(DocumentaryGroup(uf, wave, status, tuple(codes), _sources(
            row["source_documents"],
        )))
    if len(groups) != 38 or len(seen) != 298 or len({g.uf for g in groups}) != 27:
        raise ValueError("snapshot completeness")
    if any(pilot.municipality_ibge not in seen for pilot in NAT_PRIORITY_PILOTS):
        raise ValueError("existing priority pilot missing")
    return tuple(groups)


@lru_cache(maxsize=1)
def national_expansion_catalog() -> tuple[DocumentaryGroup, ...]:
    """Return the immutable, hash-pinned documentary snapshot, offline."""
    try:
        raw = files("kordena_fiscal.runtime").joinpath(CATALOG_RESOURCE).read_bytes()
        if hashlib.sha256(raw).hexdigest() != CATALOG_SHA256:
            raise ValueError("catalog digest")
        return _parse_catalog(raw)
    except (OSError, ValueError, TypeError) as exc:
        raise NationalExpansionUnavailableError("Documentary catalog unavailable") from exc
