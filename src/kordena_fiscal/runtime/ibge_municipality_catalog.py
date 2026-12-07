"""Offline, integrity-pinned official IBGE municipality reference catalog."""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Mapping
from functools import lru_cache
from importlib.resources import files
from types import MappingProxyType

from kordena_fiscal.domain import FiscalDomainError, FiscalValidationError

from .sales_governance import _validate_jurisdiction

CATALOG_VERSION = "2026-12-07"
CATALOG_SHA256 = "2e89cb8236b26f588fc5fc73df65bd7144d31265213b0703434215fa4c1068dd"
CATALOG_ROWS = 5571


class MunicipalityCatalogUnavailableError(FiscalDomainError):
    """Verified geographical reference data cannot be established."""


@lru_cache(maxsize=1)
def municipality_catalog() -> Mapping[str, tuple[str, str]]:
    """Load only the exact committed reference; no network or permissive fallback."""
    try:
        raw = files("kordena_fiscal.runtime").joinpath(
            "official/ibge_municipalities_20261207.tsv",
        ).read_bytes()
        if hashlib.sha256(raw).hexdigest() != CATALOG_SHA256:
            raise ValueError("catalog digest")
        records: dict[str, tuple[str, str]] = {}
        ufs: set[str] = set()
        for row in raw.decode("utf-8").splitlines():
            code, uf, name = row.split("\t")
            _validate_jurisdiction(uf, code)
            if code in records or not name or name != name.strip():
                raise ValueError("catalog record")
            if any(ord(char) < 32 or ord(char) == 127 for char in name):
                raise ValueError("catalog control character")
            records[code] = (uf, name)
            ufs.add(uf)
        if len(records) != CATALOG_ROWS or len(ufs) != 27:
            raise ValueError("catalog completeness")
        if list(records) != sorted(records):
            raise ValueError("catalog ordering")
        return MappingProxyType(records)
    except (OSError, UnicodeError, ValueError, FiscalValidationError) as exc:
        raise MunicipalityCatalogUnavailableError(
            "Verified municipality catalog unavailable",
        ) from exc


def _name_key(value: str) -> str:
    # Accent/case presentation variants are equivalent, not arbitrary aliases.
    return "".join(
        char for char in unicodedata.normalize("NFD", value.casefold())
        if unicodedata.category(char) != "Mn"
    )


def validate_ibge_municipality(uf: str, code: str, name: str) -> None:
    """Check the authoritative code, UF and municipality name together."""
    _validate_jurisdiction(uf, code)
    if not isinstance(name, str) or not name or name != name.strip():
        raise FiscalValidationError("Invalid municipality name")
    official = municipality_catalog().get(code)
    if official is None or official[0] != uf or _name_key(official[1]) != _name_key(name):
        raise FiscalValidationError("Municipality code, state and name do not match official IBGE")
