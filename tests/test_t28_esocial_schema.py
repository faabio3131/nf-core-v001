"""Synthetic schema tests for the first T28 increment, not official certification."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import NoEncryption, pkcs12

from kordena_fiscal.application.esocial_sandbox import (
    enqueue_esocial_simulation,
    isolated_esocial_simulation_worker,
)
from kordena_fiscal.contingency import FiscalOutboxStatus, OutboxConflictError
from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.signing.esocial_xmldsig import (
    sign_esocial_sandbox_xml,
    verify_esocial_sandbox_xml,
)
from kordena_fiscal.vault import EphemeralCertificateMaterial
from kordena_fiscal.xml.esocial_schema import EVENTS, TOTALIZERS, EsocialSandboxSchemas
from kordena_fiscal.xml.schema import SchemaIntegrityError, XmlSchemaValidationError


def namespace(name: str) -> str:
    return f"http://www.esocial.gov.br/schema/evt/{name}/v_S_01_03_00"


def archive(*, omit: str = "", extra: tuple[str, str] | None = None) -> bytes:
    buf = BytesIO()
    with ZipFile(buf, "w") as package:
        # R1-FOLHA-038: the pinned archive also carries the returned totalizers.
        for code, name in (*EVENTS.items(), *TOTALIZERS.items()):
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
              </xs:complexType></xs:element>
              <xs:any namespace="http://www.w3.org/2000/09/xmldsig#" processContents="skip"
                minOccurs="0" maxOccurs="1"/>
              </xs:sequence></xs:complexType></xs:element></xs:schema>"""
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
        schemas.validate(
            "S-1000", b"<!DOCTYPE eSocial>" + xml("S-1000"), employer=("1", "12345678"),
        )


def test_utf16_doctype_rejected(schemas: EsocialSandboxSchemas) -> None:
    payload = (
        '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE eSocial>'
        + xml("S-1000").decode("utf-8")
    ).encode("utf-16")
    # Byte-level ASCII scanning cannot see the UTF-16 declaration.
    assert b"<!DOCTYPE" not in payload.upper()
    with pytest.raises(XmlSchemaValidationError, match="DOCTYPE"):
        schemas.validate("S-1000", payload, employer=("1", "12345678"))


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


@pytest.fixture(scope="module")
def a1() -> tuple[EphemeralCertificateMaterial, x509.Certificate]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Synthetic T28")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    material = EphemeralCertificateMaterial(
        "ref:t28-synthetic",
        pkcs12.serialize_key_and_certificates(b"synthetic", key, cert, None, NoEncryption()),
    )
    return material, cert


@pytest.mark.parametrize("code", tuple(EVENTS))
def test_whole_document_signature(
    schemas: EsocialSandboxSchemas,
    a1: tuple[EphemeralCertificateMaterial, x509.Certificate],
    code: str,
) -> None:
    material, cert = a1
    scope = ExecutionScope("test", "unit", FiscalEnvironment.HOMOLOGATION, "corr", "nfcore")
    signed = sign_esocial_sandbox_xml(
        code, xml(code), scope=scope, employer=("1", "12345678"),
        material=material, schemas=schemas,
    )
    assert b'Reference URI=""' in signed
    assert verify_esocial_sandbox_xml(
        code, signed, scope=scope, employer=("1", "12345678"),
        certificate=cert, schemas=schemas,
    ).xml_sha256 == sha256(signed).hexdigest()
    with pytest.raises(FiscalValidationError, match="signature"):
        verify_esocial_sandbox_xml(
            code, signed.replace(b"<synthetic>1", b"<synthetic>2"),
            scope=scope, employer=("1", "12345678"), certificate=cert, schemas=schemas,
        )


def test_signing_fails_closed(
    schemas: EsocialSandboxSchemas,
    a1: tuple[EphemeralCertificateMaterial, x509.Certificate],
) -> None:
    material, _ = a1
    production = ExecutionScope("test", "unit", FiscalEnvironment.PRODUCTION, "corr", "nfcore")
    with pytest.raises(FiscalValidationError, match="homologation"):
        sign_esocial_sandbox_xml(
            "S-1000", xml("S-1000"), scope=production, employer=("1", "12345678"),
            material=material, schemas=schemas,
        )
    scoped = ExecutionScope("test", "unit", FiscalEnvironment.HOMOLOGATION, "corr", "nfcore")
    with pytest.raises(XmlSchemaValidationError, match="employer"):
        sign_esocial_sandbox_xml(
            "S-1000", xml("S-1000"), scope=scoped, employer=("1", "87654321"),
            material=material, schemas=schemas,
        )


def test_canonical_outbox_simulation(
    schemas: EsocialSandboxSchemas,
    a1: tuple[EphemeralCertificateMaterial, x509.Certificate],
    tmp_path,
) -> None:
    material, certificate = a1
    database = SqliteFiscalDatabase(tmp_path / "t28.sqlite3")
    database.initialize()
    scope = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "corr", "nfcore")
    other = ExecutionScope("other", "unit", FiscalEnvironment.HOMOLOGATION, "corr", "nfcore")
    now = datetime.now(UTC)
    signed = sign_esocial_sandbox_xml(
        "S-1000", xml("S-1000"), scope=scope, employer=("1", "12345678"),
        material=material, schemas=schemas,
    )

    def enqueue(payload: bytes):
        return enqueue_esocial_simulation(
            database, scope=scope, code="S-1000", signed_xml=payload,
            employer=("1", "12345678"), certificate=certificate, schemas=schemas, now=now,
        )

    first = enqueue(signed)
    assert not first.replay
    assert enqueue(signed).replay
    assert b"12345678" not in first.entry.payload
    assert b"<eSocial" not in first.entry.payload
    changed = sign_esocial_sandbox_xml(
        "S-1000", xml("S-1000", value="2"), scope=scope, employer=("1", "12345678"),
        material=material, schemas=schemas,
    )
    with pytest.raises(OutboxConflictError):
        enqueue(changed)
    assert isolated_esocial_simulation_worker(database, scope=other).run_once(now=now) == ()
    restarted = SqliteFiscalDatabase(database.path)
    restarted.initialize()
    worker = isolated_esocial_simulation_worker(restarted, scope=scope)
    result, = worker.run_once(now=now)
    assert result.entry_id == first.entry.entry_id
    assert result.status is FiscalOutboxStatus.SUCCEEDED
    assert result.completion_reference == "simulated-esocial:" + first.entry.entry_id
    assert worker.run_once(now=now) == ()


def test_official_style_schema_comment_not_a_dtd() -> None:
    commented = (
        '<!-- <!DOCTYPE schema SYSTEM "historical.dtd"> -->'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>'
    )
    raw = archive(extra=("historical.xsd", commented))
    EsocialSandboxSchemas(raw, expected_sha256=sha256(raw).hexdigest())
    real_dtd = (
        '<!DOCTYPE schema SYSTEM "historical.dtd">'
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>'
    )
    raw = archive(extra=("forbidden.xsd", real_dtd))
    with pytest.raises(XmlSchemaValidationError, match="DOCTYPE"):
        EsocialSandboxSchemas(raw, expected_sha256=sha256(raw).hexdigest())


@pytest.mark.parametrize("code", tuple(TOTALIZERS))
def test_missing_totalizer_schema_fails_closed(code: str) -> None:
    raw = archive(omit=code)
    with pytest.raises(SchemaIntegrityError, match="Missing or ambiguous"):
        EsocialSandboxSchemas(raw, expected_sha256=sha256(raw).hexdigest())
