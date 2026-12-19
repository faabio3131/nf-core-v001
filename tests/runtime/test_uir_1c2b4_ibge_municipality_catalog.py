"""Pinned official reference integrity and fail-closed municipality matching."""

import hashlib
import json
from importlib.resources import files

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.runtime.ibge_municipality_catalog import (
    CATALOG_ROWS,
    CATALOG_SHA256,
    municipality_catalog,
    validate_ibge_municipality,
)


def test_complete_official_reference_integrity():
    root = files("kordena_fiscal.runtime").joinpath("official")
    raw = root.joinpath("ibge_municipalities_20261207.tsv").read_bytes()
    manifest = json.loads(root.joinpath("ibge_municipalities_20261207.json").read_text("utf-8"))
    catalog = municipality_catalog()
    assert hashlib.sha256(raw).hexdigest() == CATALOG_SHA256 == manifest["sha256"]
    assert len(raw) == manifest["bytes"]
    assert len(catalog) == CATALOG_ROWS == 5571
    assert len({uf for uf, _ in catalog.values()}) == 27
    assert catalog["5101837"] == ("MT", "Boa Esperança do Norte")


@pytest.mark.parametrize(("uf", "code", "name"), [
    ("SP", "3550308", "São Paulo"),
    ("SP", "3550308", "sao paulo"),
    ("MT", "5101837", "Boa Esperança do Norte"),
    ("PE", "2605459", "Fernando de Noronha"),
    ("DF", "5300108", "Brasília"),
])
def test_official_municipality(uf, code, name):
    validate_ibge_municipality(uf, code, name)


@pytest.mark.parametrize(("uf", "code", "name"), [
    ("SP", "3550308", "Campinas"),
    ("RJ", "3550308", "São Paulo"),
    ("SP", "3599999", "Unknown"),
    ("SP", "3550308", " São Paulo"),
])
def test_mismatch_rejected(uf, code, name):
    with pytest.raises(FiscalValidationError):
        validate_ibge_municipality(uf, code, name)
