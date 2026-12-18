"""R1-RTC: NF-e built under ADCT art. 128 rules passes the pinned official XSD.

Synthetic data only. The schema is the pinned PL_010g v1.03 package; this is an
offline structural check, not a SEFAZ homologation.
"""
# ruff: noqa: F811 -- imported pytest fixtures are requested by name.
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from lxml import etree
from test_bling_canonical import mapping, sale_document, signing_material  # noqa: F401

from kordena_fiscal.domain import ElectronicInvoiceModel, FiscalValidationError
from kordena_fiscal.issuance.nfe_builder import NfeSaleOptions, build_nfe_sale
from kordena_fiscal.signing.nfe_xmldsig import (
    NfeSignatureProfile,
    sign_nfe_envi_xml,
    verify_official_nfe4_signature,
)
from kordena_fiscal.tax.nfe_calculation import NfeRateParameters
from kordena_fiscal.xml import AccessKeyInput, build_access_key
from kordena_fiscal.xml.official_nfe_schema import OfficialNfeEnvelopeValidator

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}


def _rtc_rule(mapping, year: int, *, law_rate: str, factor: str, reduced: str):
    rule = mapping["rules"][0]
    mapping["rules"] = (
        replace(
            rule,
            outcome=replace(
                rule.outcome,
                nfe_rates=NfeRateParameters(
                    Decimal(reduced), Decimal(0), Decimal(0),
                    "net_less_icms", "net_less_icms",
                    icms_rtc_transition=f"adct128-{year}-{factor}",
                    icms_rtc_law_rate=Decimal(law_rate),
                ),
            ),
        ),
    )


def _signed(document, signing_material, issued_at):
    key = build_access_key(AccessKeyInput(
        "35", issued_at, document.issuer.cnpj, ElectronicInvoiceModel.NFE, 1, 1, 1, 12345678,
    ))
    unsigned = build_nfe_sale(document, key, NfeSaleOptions("VENDA", 1, 9))
    return sign_nfe_envi_xml(
        unsigned, signing_material, profile=NfeSignatureProfile.NFE4_OFFICIAL_RSA_SHA1,
    )


@pytest.mark.parametrize(
    ("year", "factor", "reduced"),
    [(2029, "9/10", "16.2"), (2030, "8/10", "14.4"), (2031, "7/10", "12.6"),
     (2032, "6/10", "10.8")],
)
def test_adct128_reduced_icms_nfe_passes_official_schema(
    mapping, signing_material, year, factor, reduced,
):
    issued_at = datetime(year, 6, 1, 15, tzinfo=UTC)
    sale_document(mapping, normal=True)  # prepares the synthetic mapping in 2026
    mapping["issued_at"] = issued_at
    _rtc_rule(mapping, year, law_rate="18", factor=factor, reduced=reduced)
    from test_bling_canonical import order

    from kordena_fiscal.connectors.bling_canonical import map_bling_document

    document = map_bling_document(order(), **mapping)
    signed = _signed(document, signing_material, issued_at)
    OfficialNfeEnvelopeValidator()(signed)
    root = etree.fromstring(signed)
    verify_official_nfe4_signature(root, signing_material)
    assert root.xpath("string(//n:ICMS00/n:pICMS)", namespaces=NS) == f"{Decimal(reduced):.4f}"


def test_unreduced_icms_in_2030_never_reaches_the_xml(mapping):
    issued_at = datetime(2030, 6, 1, 15, tzinfo=UTC)
    sale_document(mapping, normal=True)
    mapping["issued_at"] = issued_at
    _rtc_rule(mapping, 2030, law_rate="18", factor="8/10", reduced="18")
    from test_bling_canonical import order

    from kordena_fiscal.connectors.bling_canonical import map_bling_document

    with pytest.raises(FiscalValidationError, match="ADCT art. 128|difere"):
        map_bling_document(order(), **mapping)


def test_return_decision_is_refused_by_the_normal_sale_builder(mapping):
    from kordena_fiscal.tax import TaxFactKind

    document = sale_document(mapping, normal=True)
    line = document.items[0]
    returned = replace(line, tax_decision=replace(
        line.tax_decision, fact_kind=TaxFactKind.RETURN,
    ))
    document = replace(document, items=(returned, *document.items[1:]))
    issued_at = datetime(2026, 11, 9, tzinfo=UTC)
    key = build_access_key(AccessKeyInput(
        "35", issued_at, document.issuer.cnpj, ElectronicInvoiceModel.NFE, 1, 1, 1, 12345678,
    ))
    with pytest.raises(FiscalValidationError, match="devolução, estorno ou ajuste"):
        build_nfe_sale(document, key, NfeSaleOptions("VENDA", 1, 9))


def test_adct128_reduced_icms_st_nfe_passes_official_schema(mapping, signing_material):
    """A10: ICMS-ST in 2030 uses the ST rate fixed in law times 8/10 and is XSD-valid."""
    from test_bling_canonical import order

    from kordena_fiscal.connectors.bling_canonical import map_bling_document
    from kordena_fiscal.documents import FiscalPaymentSnapshot, PaymentMethodKind
    from kordena_fiscal.domain import Money

    issued_at = datetime(2030, 6, 1, 15, tzinfo=UTC)
    sale_document(mapping, normal=True)
    mapping["issued_at"] = issued_at
    rule = mapping["rules"][0]
    rates = NfeRateParameters(
        Decimal("14.4"), Decimal(0), Decimal(0), "net_less_icms", "net_less_icms",
        st_rate=Decimal("21.6"), st_mva_rate=Decimal("40"), st_base_mode="net_mva",
        icms_rtc_transition="adct128-2030-8/10",
        icms_rtc_law_rate=Decimal("18"), st_rtc_law_rate=Decimal("27"),
    )
    mapping["rules"] = (
        replace(rule, outcome=replace(rule.outcome, icms_code="10", nfe_rates=rates)),
    )
    # own ICMS 1.00*14.4% = 0.14; ST 1.40*21.6% = 0.30 less 0.14 -> 0.16; vNF 1.16
    mapping["payments"] = (FiscalPaymentSnapshot(PaymentMethodKind.PIX, Money(Decimal("1.16"))),)
    raw = order()
    raw["total"] = "1.16"
    document = map_bling_document(raw, **mapping)
    signed = _signed(document, signing_material, issued_at)
    OfficialNfeEnvelopeValidator()(signed)
    root = etree.fromstring(signed)
    assert root.xpath("string(//n:ICMS10/n:pICMSST)", namespaces=NS) == "21.6000"
    assert root.xpath("string(//n:ICMS10/n:vICMSST)", namespaces=NS) == "0.16"
    assert root.xpath("string(//n:ICMS10/n:pICMS)", namespaces=NS) == "14.4000"


def test_unreduced_icms_st_in_2030_never_reaches_the_xml(mapping):
    from test_bling_canonical import order

    from kordena_fiscal.connectors.bling_canonical import map_bling_document

    sale_document(mapping, normal=True)
    mapping["issued_at"] = datetime(2030, 6, 1, 15, tzinfo=UTC)
    rule = mapping["rules"][0]
    rates = NfeRateParameters(
        Decimal("14.4"), Decimal(0), Decimal(0), "net_less_icms", "net_less_icms",
        st_rate=Decimal("27"), st_mva_rate=Decimal("40"), st_base_mode="net_mva",
        icms_rtc_transition="adct128-2030-8/10",
        icms_rtc_law_rate=Decimal("18"), st_rtc_law_rate=Decimal("27"),
    )
    mapping["rules"] = (
        replace(rule, outcome=replace(rule.outcome, icms_code="10", nfe_rates=rates)),
    )
    with pytest.raises(FiscalValidationError, match="ICMS-ST"):
        map_bling_document(order(), **mapping)


def test_official_schema_only_accepts_the_three_senate_interstate_rates():
    """A10 (c): pICMSInter is a closed list in PL_010g. If a new package adds a
    reduced interstate rate (for example 10.80 in 2029), this pin fails and the
    DIFAL block in the engine must be reviewed before it is lifted."""
    from pathlib import Path

    import kordena_fiscal.xml as xml_package

    xsd = Path(xml_package.__file__).parent / "official/PL_010g_v1.03/leiauteNFe_v4.00.xsd"
    tree = etree.parse(str(xsd))
    xs = {"xs": "http://www.w3.org/2001/XMLSchema"}
    (element,) = tree.xpath("//xs:element[@name='pICMSInter']", namespaces=xs)
    values = element.xpath(".//xs:enumeration/@value", namespaces=xs)
    assert sorted(values) == ["12.00", "4.00", "7.00"]
    assert "10.80" not in values
