"""Synthetic schema tests for the first T28 increment, not official certification."""

from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from kordena_fiscal.xml.esocial_schema import EVENTS, EsocialSandboxSchemas
from kordena_fiscal.xml.schema import SchemaIntegrityError, XmlSchemaValidationError


def namespace(name: str) -> str:
    return f"http://www.esocial.gov.br/schema/evt/{name}/v_S_01_03_00"


def archive(*, omit: str = "", extra: tuple[str, str] | None = None) -> bytes:
    buf = BytesIO()
    with ZipFile(buf, "w") as package:
        for code, name in EVENTS.items():
            if code == omit:
                continue
            ns = namespace(name)
            xsd = f"""<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
              targetNamespace="{ns}" elementFormDefault="qualified">
              <xs:element name="eSocial"><xs:complexType><xs:sequence>
              <xs:element name="{name}"><xs:complexType><xs:sequence>
              <xs:element name="ideEvento"><xs:complexType><xs:sequence>
              <xs:element name="tpAmb" type="xs:string"/>
              </xs:sequence></xs:complexType></xs:element>
              <xs:element name="ideEmpregador"><xs:complexType><xs:sequence>
              <xs:element name="tpInsc" type="xs:string"/>
              <xs:element name="nrInsc" type="xs:string"/>
              </xs:sequence></xs:complexType></xs:element>
              <xs:element name="synthetic" type="xs:integer"/>
              </xs:sequence><xs:attribute name="Id" type="xs:string" use="required"/>
              </xs:complexType></xs:element></xs:sequence></xs:complexType>
              </xs:element></xs:schema>"""
            package.writestr(f"{name}.xsd", xsd)
        if extra:
            package.writestr(*extra)
    return buf.getvalue()


@pytest.fixture(scope="module")
def schemas() -> EsocialSandboxSchemas:
    raw = archive()
    return EsocialSandboxSchemas(raw, expected_sha256=sha256(raw).hexdigest())


def xml(code: str, *, env: str = "2", employer: str = "12345678", value: str = "1") -> bytes:
    name = EVENTS[code]
    return (
        f'<eSocial xmlns="{namespace(name)}"><{name} Id="ID{"1" * 34}">'
        f"<ideEvento><tpAmb>{env}</tpAmb></ideEvento>"
        f"<ideEmpregador><tpInsc>1</tpInsc><nrInsc>{employer}</nrInsc></ideEmpregador>"
        f"<synthetic>{value}</synthetic></{name}></eSocial>"
    ).encode()


@pytest.mark.parametrize("code", tuple(EVENTS))
def test_event_catalogue(schemas: EsocialSandboxSchemas, code: str) -> None:
    payload = xml(code)
    result = schemas.validate(code, payload, employer=("1", "12345678"))
    assert result.xml_sha256 == sha256(payload).hexdigest()


@pytest.mark.parametrize("env", ["1", "7", "8", "9"])
def test_other_environments_rejected(schemas: EsocialSandboxSchemas, env: str) -> None:
    with pytest.raises(XmlSchemaValidationError, match="tpAmb"):
        schemas.validate("S-1000", xml("S-1000", env=env), employer=("1", "12345678"))


def test_scope_and_xsd(schemas: EsocialSandboxSchemas) -> None:
    with pytest.raises(XmlSchemaValidationError, match="employer"):
        schemas.validate("S-1000", xml("S-1000"), employer=("1", "87654321"))
    with pytest.raises(XmlSchemaValidationError, match="root"):
        schemas.validate("S-1010", xml("S-1000"), employer=("1", "12345678"))
    with pytest.raises(XmlSchemaValidationError, match="pinned XSD"):
        schemas.validate("S-1000", xml("S-1000", value="invalid"), employer=("1", "12345678"))
    with pytest.raises(XmlSchemaValidationError, match="DOCTYPE"):
        schemas.validate("S-1000", b"<!DOCTYPE eSocial>" + xml("S-1000"), employer=("1", "12345678"))


def test_package_fail_closed() -> None:
    raw = archive()
    with pytest.raises(SchemaIntegrityError, match="digest"):
        EsocialSandboxSchemas(raw, expected_sha256="0" * 64)
    for candidate in (archive(omit="S-1299"), archive(extra=("../invalid.xsd", "<x/>"))):
        with pytest.raises(SchemaIntegrityError):
            EsocialSandboxSchemas(candidate, expected_sha256=sha256(candidate).hexdigest())
    remote = (
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:include schemaLocation="https://example.invalid/schema.xsd"/></xs:schema>'
    )
    candidate = archive(extra=("remote.xsd", remote))
    with pytest.raises(SchemaIntegrityError, match="dependency"):
        EsocialSandboxSchemas(candidate, expected_sha256=sha256(candidate).hexdigest())
