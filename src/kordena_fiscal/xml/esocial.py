"""T28. Only restricted production (sandbox), no transport."""

from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

from lxml import etree

EVENTS = dict(
    zip(
        (
            "S-1000",
            "S-1010",
            "S-1020",
            "S-2200",
            "S-2206",
            "S-2230",
            "S-2299",
            "S-1200",
            "S-1210",
            "S-1299",
        ),
        (
            "evtInfoEmpregador evtTabRubrica evtTabLotacao evtAdmissao "
            "evtAltContratual evtAfastTemp evtDeslig evtRemun evtPgtos evtFechaEvPer"
        ).split(),
        strict=True,
    )
)
ROOT = Path(__file__).parent / "official" / "ESOCIAL_20261214"


@lru_cache(maxsize=10)
def schema(code: str) -> etree.XMLSchema:
    return etree.XMLSchema(file=str(ROOT / (EVENTS[code] + ".xsd")))


def namespace(code: str) -> str:
    return f"http://www.esocial.gov.br/schema/evt/{EVENTS[code]}/v_S_01_03_00"


def _children(parent: etree._Element, ns: str, data: Mapping[str, object]) -> None:
    for key, value in data.items():
        if not key.isascii() or not key.isalnum() or not key[0].isalpha():
            raise ValueError("ESOCIAL_FIELD")
        for item in value if isinstance(value, list) else [value]:
            node = etree.SubElement(parent, f"{{{ns}}}{key}")
            if isinstance(item, dict):
                _children(node, ns, item)
            elif isinstance(item, str):
                node.text = item
            else:
                raise ValueError("ESOCIAL_VALUE")


def build(
    code: str, identifier: str, employer: str, fields: Mapping[str, object]
) -> etree._Element:
    ns = namespace(code)
    root = etree.Element(f"{{{ns}}}eSocial", nsmap={None: ns})
    event = etree.SubElement(root, f"{{{ns}}}{EVENTS[code]}", Id=identifier)
    _children(event, ns, fields)
    if (
        event.findtext("{*}ideEvento/{*}tpAmb") != "2"
        or not employer
        or event.findtext("{*}ideEmpregador/{*}nrInsc") != employer
    ):
        raise ValueError("ESOCIAL_SCOPE")
    return root
