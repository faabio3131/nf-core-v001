"""The national coverage snapshot is consultative and preserves negative gates."""

import hashlib
import json
from dataclasses import FrozenInstanceError
from importlib.resources import files

import pytest

from kordena_fiscal.control_plane.national_expansion_catalog import (
    CATALOG_RESOURCE,
    CATALOG_SHA256,
    DocumentaryStatus,
    _parse_catalog,
    national_expansion_catalog,
)
from kordena_fiscal.control_plane.national_priority_inventory import NAT_PRIORITY_PILOTS
from kordena_fiscal.runtime.ibge_municipality_catalog import municipality_catalog


def _raw() -> bytes:
    return files("kordena_fiscal.runtime").joinpath(CATALOG_RESOURCE).read_bytes()


def test_catalog_integrity_and_scope() -> None:
    assert hashlib.sha256(_raw()).hexdigest() == CATALOG_SHA256
    groups = national_expansion_catalog()
    codes = [code for group in groups for code in group.municipality_codes]
    assert len(groups) == 38
    assert len({group.uf for group in groups}) == 27
    assert len(codes) == len(set(codes)) == 298
    assert all(pilot.municipality_ibge in codes for pilot in NAT_PRIORITY_PILOTS)
    assert all(
        municipality_catalog()[code][0] == group.uf
        for group in groups for code in group.municipality_codes
    )
    assert all(not hasattr(group, "provider_binding_id") for group in groups)
    assert json.loads(_raw())["is_runtime_authority"] is False


def test_documentary_blocks_and_waves() -> None:
    groups = {(g.uf, g.wave): g for g in national_expansion_catalog()}
    assert groups["GO", 2].document_status is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    for uf in ("PI", "RO", "AC", "RR", "AP"):
        assert groups[uf, 1].document_status is DocumentaryStatus.REQUIRES_BR_NETWORK_CHECK
    for uf in ("BA", "CE", "ES", "GO", "MS", "MT", "PE", "PR", "RJ", "RS", "SC"):
        assert len(groups[uf, 1].municipality_codes) == 6
        assert len(groups[uf, 2].municipality_codes) == 10
    for uf in ("CE", "ES", "MS", "MT", "PE"):
        assert groups[uf, 2].document_status is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    assert len(groups["SP", 1].municipality_codes) == 23
    assert len(groups["MG", 1].municipality_codes) == 20
    assert groups["DF", 1].municipality_codes == ("5300108",)


def test_catalog_immutable() -> None:
    group = national_expansion_catalog()[0]
    with pytest.raises(FrozenInstanceError):
        group.uf = "SP"  # type: ignore[misc]


@pytest.mark.parametrize("case", ["authority", "duplicate", "wrong_uf", "status", "extra", "go"])
def test_reject_invalid_snapshot(case: str) -> None:
    data = json.loads(_raw())
    groups = data["groups"]
    if case == "authority":
        data["is_runtime_authority"] = True
    elif case == "duplicate":
        groups[0]["municipality_codes"].append(groups[0]["municipality_codes"][0])
    elif case == "wrong_uf":
        groups[0]["municipality_codes"][0] = "3550308"
    elif case == "status":
        groups[0]["document_status"] = "production_ready"
    elif case == "extra":
        groups[0]["provider_binding_id"] = "invalid"
    else:
        next(g for g in groups if g["uf"] == "GO" and g["wave"] == 2)[
            "document_status"
        ] = "docs_audited"
    with pytest.raises(ValueError):
        _parse_catalog(json.dumps(data).encode())
