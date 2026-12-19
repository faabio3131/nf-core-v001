"""Mandatory T28 evidence on the pinned official ZIP; synthetic identities only."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import NoEncryption, pkcs12

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.signing.esocial_xmldsig import (
    sign_esocial_sandbox_xml,
    verify_esocial_sandbox_xml,
)
from kordena_fiscal.vault import EphemeralCertificateMaterial
from kordena_fiscal.xml.esocial_schema import EVENTS, EsocialSandboxSchemas
from kordena_fiscal.xml.schema import XmlSchemaValidationError


def run(archive: Path) -> None:
    schemas = EsocialSandboxSchemas.from_official_archive(archive.read_bytes())
    source = Path(__file__).with_name("fixtures") / "t28_esocial_xsd_examples.json"
    samples = json.loads(source.read_text(encoding="utf-8"))
    assert set(samples) == set(EVENTS)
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
    scope = ExecutionScope("synthetic", "unit", FiscalEnvironment.HOMOLOGATION, "t28", "nfcore")
    employer = ("1", "11222333")
    for i, (code, name) in enumerate(EVENTS.items(), 1):
        ide = "<indRetif>1</indRetif>" if (
            code[:4] in ("S-22", "S-23") or code in ("S-1200", "S-1210", "S-2190")
        ) else ""
        if code in ("S-1200", "S-1298", "S-1299"):
            ide += "<indApuracao>1</indApuracao>"
        if code in ("S-1200", "S-1210", "S-1298", "S-1299"):
            ide += "<perApur>2026-01</perApur>"
        ide += "<tpAmb>2</tpAmb><procEmi>1</procEmi><verProc>NFCore</verProc>"
        xml = (
            f'<eSocial xmlns="http://www.esocial.gov.br/schema/evt/{name}/v_S_01_03_00">'
            f'<{name} Id="ID11122233300018120261215000000{i:05d}">'
            f"<ideEvento>{ide}</ideEvento><ideEmpregador><tpInsc>1</tpInsc>"
            f"<nrInsc>{employer[1]}</nrInsc></ideEmpregador>{samples[code]}</{name}></eSocial>"
        ).encode()
        signed = sign_esocial_sandbox_xml(
            code, xml, scope=scope, employer=employer, material=material, schemas=schemas,
        )
        result = verify_esocial_sandbox_xml(
            code, signed, scope=scope, employer=employer, certificate=cert, schemas=schemas,
        )
        assert result.xml_sha256 == sha256(signed).hexdigest()
        changed = signed.replace(b"<verProc>NFCore", b"<verProc>Changed")
        try:
            verify_esocial_sandbox_xml(
                code, changed, scope=scope, employer=employer,
                certificate=cert, schemas=schemas,
            )
        except FiscalValidationError:
            pass
        else:
            raise AssertionError("Tampered event accepted")
        # Structurally invalid XML must fail the official XSD, not just signature checks.
        invalid = signed.replace(b"<procEmi>1</procEmi>", b"<procEmi>999</procEmi>")
        try:
            schemas.validate(code, invalid, employer=employer)
        except XmlSchemaValidationError:
            pass
        else:
            raise AssertionError("Invalid official XML accepted")
        print(f"{code}: official XSD + XMLDSig + negative cases PASS")
    print(
        f"{len(EVENTS)}/{len(EVENTS)} official XSD event examples validated; "
        "not business-rule or external approval"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: check_t28_esocial_official.py <official.zip>")
    run(Path(sys.argv[1]))
