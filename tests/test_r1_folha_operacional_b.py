"""R1-FOLHA bloco B: regimes, EC 141/2026, S-3000, transmissão e dividendos.

Synthetic data only. Rates come from the official texts cited in each module
(``tax.payroll_regimes``, ``tax.working_time``, ``tax.dividend_withholding``).
"""

import json
import os
import ssl
from datetime import UTC, date, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from lxml import etree
from pydantic import ValidationError

from kordena_fiscal.application.esocial_exclusion import Exclusion, exclusion_xml
from kordena_fiscal.application.esocial_transmission import (
    BatchLayout,
    EsocialHomologationGateway,
    TransmissionDisabled,
    build_batch,
    configured,
)
from kordena_fiscal.application.monthly_payroll import Close, _facts
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.domain.identifiers import Cnpj
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.tax.dividend_withholding import Distribution, monthly_withholding
from kordena_fiscal.tax.payroll_regimes import (
    RegimeProfile,
    RegimeUnavailable,
    resolve,
    rural_revenue_due,
)
from kordena_fiscal.tax.working_time import (
    check_schedule,
    exempt_from_control,
    journey_codes,
    monthly_divisor,
    rest_days,
    weekly_limit_minutes,
)
from kordena_fiscal.vault import EphemeralCertificateMaterial

JAN = date(2026, 1, 1)
RAT = dict(rat_bps=200, fap_10000=10000, review="fap-2026")
HEADCOUNT = dict(
    term="termo",
    averages=[
        dict(year=2024, average_x100=1000, evidence="a24"),
        dict(year=2025, average_x100=900, evidence="a25"),
    ],
)


def profile(**fields):
    return RegimeProfile.model_validate_json(json.dumps(dict(review="contador", **fields)))


def terms(**fields):
    t = resolve(profile(**fields), JAN).terms
    return t.cpp_bps, t.rat_bps, t.fap_10000, t.third_party_bps, t.individual_cpp_bps


@pytest.mark.parametrize(
    "fields,expected",
    [
        # Simples Anexos I-III e V: CPP and RAT inside the DAS, terceiros waived.
        (dict(regime="simples", annex="I"), (0, 0, 10000, 0, None)),
        (dict(regime="simples", annex="V"), (0, 0, 10000, 0, None)),
        # Anexo IV: 20% + RAT x FAP, terceiros waived (LC 123 art. 13 §3º).
        (dict(regime="simples", annex="IV", rat=RAT), (2000, 200, 10000, 0, None)),
        # MEI: 3% (LC 123 art. 18-C §1º III).
        (dict(regime="mei"), (300, 0, 10000, 0, None)),
        # Lucro Presumido / Real: 20% + RAT + terceiros of the FPAS (Tabela 04).
        (dict(regime="presumido", fpas="515", rat=RAT), (2000, 200, 10000, 580, None)),
        (dict(regime="real", fpas="736", rat=RAT, financial_institution=True),
         (2250, 200, 10000, 270, None)),
        # CPRB 2026: 10% (Lei 12.546 art. 9º-A, II, "b").
        (dict(regime="real", fpas="507", rat=RAT, cprb=dict(
            sector_bps=450, sector_review="cnae", headcount=HEADCOUNT)),
         (1000, 200, 10000, 580, None)),
        # Rural producer on revenue: no CPP/RAT on employees, FPAS 604 2,7%, CI 20%.
        (dict(regime="rural_pj", rural_option="revenue"), (0, 0, 10000, 270, 2000)),
        # CEBAS: LC 187/2021 art. 4º, FPAS 639 0%.
        (dict(regime="cebas", certification=dict(
            act="portaria-cebas", valid_from="2025-01-01", valid_until="2027-12-31")),
         (0, 0, 10000, 0, None)),
    ],
)
def test_resolver_by_regime(fields, expected):
    assert terms(**fields) == expected


def test_factor_r_decides_annex_iii_or_v():
    high = profile(regime="simples", annex="factor_r", factor_r=dict(
        payroll_12m=2800, revenue_12m=10000, evidence="pgdas"))
    low = profile(regime="simples", annex="factor_r", factor_r=dict(
        payroll_12m=2799, revenue_12m=10000, evidence="pgdas"))
    assert resolve(high, JAN).annex == "III" and resolve(low, JAN).annex == "V"
    assert resolve(high, JAN).terms.cpp_bps == resolve(low, JAN).terms.cpp_bps == 0


def test_cprb_schedule_13th_exemption_and_end():
    base = dict(regime="presumido", fpas="515", rat=RAT, cprb=dict(
        sector_bps=450, sector_review="cnae", headcount=dict(
            term="t", averages=[
                dict(year=y, average_x100=1000, evidence=str(y)) for y in range(2024, 2028)
            ])))
    p = profile(**base)
    assert [resolve(p, date(y, 3, 1)).terms.cpp_bps for y in (2025, 2026, 2027, 2028)] == [
        500, 1000, 1500, 2000,
    ]
    assert resolve(p, date(2027, 3, 1)).christmas_cpp_exempt
    assert not resolve(p, date(2028, 3, 1)).christmas_cpp_exempt


@pytest.mark.parametrize(
    "fields,code",
    [
        (dict(regime="presumido", rat=RAT), "FPAS_NOT_PINNED"),
        (dict(regime="presumido", fpas="582", rat=RAT), "FPAS_NOT_PINNED"),
        (dict(regime="presumido", fpas="515"), "RAT_FAP_REQUIRED"),
        (dict(regime="rural_pf", rural_option="payroll"), "RURAL_PAYROLL_OPTION_REVIEW"),
        (dict(regime="cebas", certification=dict(
            act="x", valid_from="2026-02-01", valid_until="2027-12-31")), "CEBAS_NOT_VALID"),
        (dict(regime="real", fpas="507", rat=RAT, cprb=dict(
            sector_bps=450, sector_review="cnae", headcount=dict(term="t", averages=[
                dict(year=2024, average_x100=1000, evidence="a"),
                dict(year=2025, average_x100=749, evidence="b")]))), "CPRB_LOST_HEADCOUNT"),
    ],
)
def test_resolver_fails_closed(fields, code):
    with pytest.raises(RegimeUnavailable) as error:
        resolve(profile(**fields), JAN)
    assert error.value.code == code


@pytest.mark.parametrize(
    "fields",
    [
        dict(regime="simples"),
        dict(regime="mei", annex="I"),
        dict(regime="simples", annex="factor_r"),
        dict(regime="cebas"),
        dict(regime="mei", cprb=dict(sector_bps=450, sector_review="c", headcount=HEADCOUNT)),
        dict(regime="simples", annex="I", financial_institution=True),
        dict(regime="rural_pj"),
    ],
)
def test_profile_shape(fields):
    with pytest.raises(ValidationError):
        profile(**fields)


def test_rural_revenue_contribution():
    # FPAS 744: PJ 1,7% + 0,1% + 0,25%; PF 1,2% + 0,1% + 0,2% (truncated per part).
    assert rural_revenue_due(1_000_000, "rural_pj") == dict(
        previdencia=17000, gilrat=1000, senar=2500, total=20500
    )
    assert rural_revenue_due(333, "rural_pf") == dict(previdencia=3, gilrat=0, senar=0, total=3)


CLOSE = dict(
    competence="2026-01-01",
    revision=0,
    pay=[],
    people=[],
    no_activity_review="sem-movimento",
)


def test_close_resolves_terms_from_regime_and_keeps_old_digests():
    regime = dict(review="contador", regime="presumido", fpas="515", rat=RAT)
    close = Close.model_validate_json(json.dumps(dict(CLOSE, regime=regime)))
    assert (close.terms.cpp_bps, close.terms.third_party_bps) == (2000, 580)
    assert _facts(close)["regime"]["regime"] == "presumido"
    with pytest.raises(ValidationError, match="TERMS_DIVERGE_FROM_REGIME"):
        Close.model_validate_json(json.dumps(dict(CLOSE, regime=regime, terms=dict(
            review="contador", cpp_bps=1000, rat_bps=200, fap_10000=10000,
            third_party_bps=580))))
    manual = Close.model_validate_json(json.dumps(dict(CLOSE, terms=dict(
        review="r", cpp_bps=2000, rat_bps=100, fap_10000=10000, third_party_bps=580))))
    facts = _facts(manual)
    assert "regime" not in facts and "individual_cpp_bps" not in facts["terms"]


# --- EC 141/2026 -------------------------------------------------------------

def test_ec141_limits_and_rest_days():
    assert [weekly_limit_minutes(date(*d)) // 60 for d in (
        (2026, 12, 15), (2026, 12, 16), (2027, 12, 15), (2027, 12, 16))] == [44, 42, 42, 40]
    assert (rest_days(date(2026, 12, 15)), rest_days(date(2026, 12, 16))) == (1, 2)
    assert [monthly_divisor(date(*d)) for d in ((2026, 1, 1), (2027, 1, 1), (2028, 1, 1))] == [
        220, 210, 200,
    ]


def test_tpjornada_codes_by_admission():
    assert "13" not in journey_codes(date(2026, 11, 30))
    assert {"4", "13"} <= journey_codes(date(2026, 12, 5))  # optional window
    assert "4" not in journey_codes(date(2026, 12, 16)) and "19" in journey_codes(
        date(2026, 12, 16)
    )


def test_schedule_check():
    day = date(2026, 12, 20)
    assert check_schedule(day, 42 * 60, 2, "14", day) == []
    assert check_schedule(day, 44 * 60, 1, "4", day) == [
        "TPJORNADA_INVALID_FOR_ADMISSION", "WEEKLY_LIMIT_EC141", "TWO_WEEKLY_REST_DAYS_EC141",
    ]
    assert check_schedule(day, 42 * 60, 2, "19", day) == ["COMPENSATORY_REGIME_REQUIRES_AGREEMENT"]
    # EC 141 art. 8º: graduate with >= 2,5x the RGPS ceiling is outside the control.
    ceiling = 847555
    assert exempt_from_control(True, 2118888, ceiling)
    assert not exempt_from_control(True, 2118887, ceiling)
    assert check_schedule(day, 50 * 60, 1, "9", day, exempt=True) == []


# --- Dividends (Lei 15.270/2025) ---------------------------------------------

def dist(amount, day="2026-03-10", **changes):
    fields = dict(
        payer_cnpj="12345678000195", beneficiary_cpf="52998224725", paid_on=day,
        amount=amount, kind="dividend", results_year=2026, approved_on="2026-03-01",
        approval_act="ata-1", paid_as_approved=True,
    )
    return Distribution.model_validate_json(json.dumps(fields | changes))


def test_dividends_withholding_on_the_total_above_50k():
    assert monthly_withholding([dist(5_000_000)])["due"] == 0  # exactly R$ 50.000,00
    r = monthly_withholding([dist(3_000_000), dist(2_000_001, day="2026-03-20")])
    # §2º: recalculated on the month's total; 10% of R$ 50.000,01 = R$ 5.000,00 (floor).
    assert [p["withhold_now"] for p in r["payments"]] == [0, 500000]
    assert r["due"] == 500000
    old = dist(9_000_000, results_year=2025, approved_on="2025-12-20")
    assert monthly_withholding([old])["due"] == 0  # §3º
    with pytest.raises(ValueError):
        monthly_withholding([dist(6_000_000, day="2025-12-31", approved_on="2025-12-01")])


# --- S-3000 ------------------------------------------------------------------

NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)
ISSUER = Cnpj("12345678000195")
RECEIPT = "1.1.0000000000000000001"


def test_s3000_groups_and_ledger():
    req = Exclusion(event="S-3000", excluded_event="S-1200", receipt=RECEIPT,
                    cpf="52998224725", assessment="1", period="2026-11",
                    reason="Remuneração em duplicidade", review="dp")
    xml, _ = exclusion_xml(req, issuer=ISSUER, now=NOW)
    root = etree.fromstring(xml)
    values = {e.tag.split("}")[1]: e.text for e in root.iter() if e.text}
    assert values["tpEvento"] == "S-1200" and values["nrRecEvt"] == RECEIPT
    assert values["perApur"] == "2026-11" and values["cpfTrab"] == "52998224725"
    with pytest.raises(Conflict, match="ESOCIAL_RECEIPT_UNKNOWN"):
        exclusion_xml(req, issuer=ISSUER, now=NOW, ledger={RECEIPT: ("S-1210", "12345678")})
    assert exclusion_xml(req, issuer=ISSUER, now=NOW, ledger={RECEIPT: ("S-1200", "12345678")})
    for bad in (
        dict(excluded_event="S-2299", cpf=None),
        dict(excluded_event="S-2299", assessment=None),
        dict(assessment=None),
        dict(period="2026", assessment="1"),
        dict(receipt="1.1.123"),
    ):
        with pytest.raises(ValidationError):
            Exclusion.model_validate_json(json.dumps(req.model_dump(mode="json") | bad))


@pytest.fixture(scope="module")
def a1():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Synthetic R1")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    raw = pkcs12.serialize_key_and_certificates(
        b"t", key, cert, None, serialization.NoEncryption()
    )
    return EphemeralCertificateMaterial("a1", raw, None)


SCOPE = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "corr", "nfcore")


@pytest.mark.skipif(
    not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"), reason="official XSD archive not configured"
)
def test_s3000_signed_and_valid_against_the_official_xsd(a1):
    from kordena_fiscal.signing.esocial_xmldsig import sign_esocial_sandbox_xml
    from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

    schemas = configured_esocial_schemas()
    for fields in (
        dict(excluded_event="S-2299", cpf="52998224725"),
        dict(excluded_event="S-1210", cpf="52998224725", period="2026-11"),
        dict(excluded_event="S-1200", cpf="52998224725", assessment="2", period="2026"),
    ):
        req = Exclusion(event="S-3000", receipt=RECEIPT, reason="erro", review="dp", **fields)
        xml, _ = exclusion_xml(req, issuer=ISSUER, now=NOW)
        signed = sign_esocial_sandbox_xml(
            "S-3000", xml, scope=SCOPE, employer=("1", "12345678"), material=a1, schemas=schemas
        )
        assert b"nrRecEvt" in signed


# --- Transmission gates (nothing is sent) -----------------------------------

LAYOUT_XSD = b"""<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
 targetNamespace="urn:synthetic:lote" elementFormDefault="qualified">
 <xs:element name="eSocial"><xs:complexType><xs:sequence>
  <xs:element name="envioLoteEventos"><xs:complexType><xs:sequence>
   <xs:element name="ideEmpregador"><xs:complexType><xs:sequence>
    <xs:element name="tpInsc" type="xs:string"/><xs:element name="nrInsc" type="xs:string"/>
   </xs:sequence></xs:complexType></xs:element>
   <xs:element name="ideTransmissor"><xs:complexType><xs:sequence>
    <xs:element name="tpInsc" type="xs:string"/><xs:element name="nrInsc" type="xs:string"/>
   </xs:sequence></xs:complexType></xs:element>
   <xs:element name="eventos"><xs:complexType><xs:sequence>
    <xs:element name="evento" maxOccurs="50"><xs:complexType><xs:sequence>
     <xs:any processContents="skip"/></xs:sequence>
     <xs:attribute name="Id" type="xs:string" use="required"/></xs:complexType></xs:element>
   </xs:sequence></xs:complexType></xs:element>
  </xs:sequence><xs:attribute name="grupo" type="xs:string" use="required"/></xs:complexType>
  </xs:element></xs:sequence></xs:complexType></xs:element></xs:schema>"""


def layout():
    import hashlib

    return BatchLayout("urn:synthetic:lote", LAYOUT_XSD, hashlib.sha256(LAYOUT_XSD).hexdigest())


ENV = {
    "NFCORE_ESOCIAL_TRANSMISSION": "homologation",
    "NFCORE_ESOCIAL_HOMOLOGATION_ENDPOINT": "https://webservices.producaorestrita.esocial.gov.br/x",
}


@pytest.mark.parametrize(
    "env,scope,lay,code",
    [
        ({}, SCOPE, True, "ESOCIAL_TRANSMISSION_DISABLED"),
        (ENV | {"NFCORE_ESOCIAL_TRANSMISSION": "production"}, SCOPE, True,
         "ESOCIAL_TRANSMISSION_DISABLED"),
        (ENV, ExecutionScope("t", "u", FiscalEnvironment.PRODUCTION, "c", "nfcore"), True,
         "ESOCIAL_TRANSMISSION_HOMOLOGATION_ONLY"),
        (ENV | {"NFCORE_ESOCIAL_HOMOLOGATION_ENDPOINT": "https://evil.example/esocial.gov.br"},
         SCOPE, True, "ESOCIAL_ENDPOINT_NOT_CONFIGURED"),
        (ENV | {"NFCORE_ESOCIAL_HOMOLOGATION_ENDPOINT": "http://x.esocial.gov.br/"}, SCOPE, True,
         "ESOCIAL_ENDPOINT_NOT_CONFIGURED"),
        (ENV, SCOPE, False, "ESOCIAL_BATCH_SCHEMA_NOT_PINNED"),
    ],
)
def test_transmission_gates(env, scope, lay, code):
    with pytest.raises(TransmissionDisabled, match=code):
        configured(scope, layout() if lay else None, env)


def test_gateway_sends_only_signed_validated_batches_through_injected_transport(a1):
    sent = []

    def fake(payload, context, url, timeout):
        assert isinstance(context, ssl.SSLContext)
        sent.append((payload, url))
        return b"<retorno/>"

    signed = (
        b'<eSocial xmlns="urn:e"><evt Id="ID1"/>'
        b'<Signature xmlns="http://www.w3.org/2000/09/xmldsig#"/></eSocial>'
    )
    config = configured(SCOPE, layout(), ENV)
    gateway = EsocialHomologationGateway(config, lambda: a1, transport=fake)
    receipt = gateway.send(("1", "12345678"), [signed], group="2", verify=lambda _: None)
    assert receipt.status == "submitted_unverified" and receipt.events == ("ID1",)
    assert sent[0][1] == ENV["NFCORE_ESOCIAL_HOMOLOGATION_ENDPOINT"]
    with pytest.raises(TransmissionDisabled, match="ESOCIAL_EVENT_NOT_SIGNED"):
        build_batch(layout(), ("1", "12345678"), [b'<eSocial><evt Id="ID2"/></eSocial>'], "2")
    bad = BatchLayout("urn:synthetic:lote", LAYOUT_XSD, "0" * 64)
    with pytest.raises(TransmissionDisabled, match="ESOCIAL_BATCH_SCHEMA_DIGEST"):
        build_batch(bad, ("1", "12345678"), [signed], "2")

    def refuse(_):
        raise ValueError("signature")

    with pytest.raises(ValueError):
        gateway.send(("1", "12345678"), [signed], group="2", verify=refuse)
    assert len(sent) == 1
