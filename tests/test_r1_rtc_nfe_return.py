"""R1-RTC (C1): NF-e de devolução (finNFe 4) referenciando a NF-e original.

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

from kordena_fiscal.documents import FiscalPaymentSnapshot, PaymentMethodKind
from kordena_fiscal.domain import ElectronicInvoiceModel, FiscalValidationError, Money
from kordena_fiscal.issuance.nfe_builder import (
    NfeReturnDirection,
    NfeReturnReference,
    NfeSaleOptions,
    build_nfe_return,
    build_nfe_sale,
)
from kordena_fiscal.signing.nfe_xmldsig import (
    NfeSignatureProfile,
    sign_nfe_envi_xml,
    verify_official_nfe4_signature,
)
from kordena_fiscal.tax import TaxFactKind
from kordena_fiscal.tax.engine import transition_crossings
from kordena_fiscal.xml import AccessKeyInput, build_access_key
from kordena_fiscal.xml.official_nfe_schema import OfficialNfeEnvelopeValidator

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}
SALE_AT = datetime(2026, 11, 9, 15, tzinfo=UTC)
RETURN_AT = datetime(2026, 12, 10, 15, tzinfo=UTC)
OPTIONS = NfeSaleOptions("DEVOLUCAO DE VENDA", 1, 9)


def _key(issued_at, cnpj, number, code, model=ElectronicInvoiceModel.NFE):
    return build_access_key(AccessKeyInput("35", issued_at, cnpj, model, 1, number, 1, code))


def _return_document(mapping, *, cfop="1202", origin=SALE_AT, event=RETURN_AT, fact=True):
    document = sale_document(mapping, normal=True)
    origin_day = origin.date()
    event_day = event.date()
    items = []
    for line in document.items:
        decision = line.tax_decision
        items.append(
            replace(
                line,
                tax_decision=replace(
                    decision,
                    outcome=replace(decision.outcome, cfop=cfop),
                    fact_kind=TaxFactKind.RETURN if fact else TaxFactKind.NEW_FACT,
                    origin_competence=origin_day if fact else None,
                    event_competence=event_day if fact else None,
                    transition_crossings=transition_crossings(origin_day, event_day)
                    if fact
                    else (),
                ),
            )
        )
    return replace(document, items=tuple(items), payments=(), issued_at=event)


def _inbound(document, sale_at=SALE_AT, cnpj=None):
    original = _key(sale_at, cnpj or document.issuer.cnpj, 77, 87654321)
    return NfeReturnReference(original, NfeReturnDirection.INBOUND)


def test_inbound_return_passes_official_schema_and_references_the_sale(mapping, signing_material):
    document = _return_document(mapping)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    reference = _inbound(document)
    unsigned = build_nfe_return(document, key, OPTIONS, reference)
    signed = sign_nfe_envi_xml(
        unsigned,
        signing_material,
        profile=NfeSignatureProfile.NFE4_OFFICIAL_RSA_SHA1,
    )
    OfficialNfeEnvelopeValidator()(signed)
    root = etree.fromstring(signed)
    verify_official_nfe4_signature(root, signing_material)

    def text(path):
        return root.xpath(f"string({path})", namespaces=NS)

    assert text("//n:ide/n:finNFe") == "4"
    assert text("//n:ide/n:tpNF") == "0"
    assert text("//n:ide/n:NFref/n:refNFe") == reference.original_access_key.value
    assert text("//n:det/n:prod/n:CFOP") == "1202"
    assert text("//n:pag/n:detPag/n:tPag") == "90"
    assert text("//n:pag/n:detPag/n:vPag") == "0.00"


def test_2027_return_of_a_2026_sale_is_refused_until_the_transition_rule_exists(mapping):
    event = datetime(2027, 1, 12, 15, tzinfo=UTC)
    document = _return_document(mapping, origin=datetime(2026, 12, 20, 15, tzinfo=UTC), event=event)
    key = _key(event, document.issuer.cnpj, 2, 12345678)
    reference = _inbound(document, sale_at=datetime(2026, 12, 20, 15, tzinfo=UTC))
    with pytest.raises(FiscalValidationError, match=r"PIS_COFINS.*dúvida A5"):
        build_nfe_return(document, key, OPTIONS, reference)


def test_original_key_month_must_match_the_origin_competence(mapping):
    document = _return_document(mapping)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    reference = _inbound(document, sale_at=datetime(2026, 10, 9, 15, tzinfo=UTC))
    with pytest.raises(FiscalValidationError, match="competência de origem"):
        build_nfe_return(document, key, OPTIONS, reference)


def test_inbound_return_must_reference_a_sale_by_the_same_issuer(mapping):
    from kordena_fiscal.domain import Cnpj

    document = _return_document(mapping)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    reference = _inbound(document, cnpj=Cnpj("11222333000181"))
    with pytest.raises(FiscalValidationError, match="próprio emitente"):
        build_nfe_return(document, key, OPTIONS, reference)


def test_outbound_return_to_the_supplier_passes_official_schema(mapping, signing_material):
    from kordena_fiscal.domain import Cnpj

    supplier = Cnpj("11222333000181")
    document = _return_document(mapping, cfop="5202")
    document = replace(document, recipient=replace(document.recipient, document=supplier))
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    reference = NfeReturnReference(
        _key(SALE_AT, supplier, 77, 87654321),
        NfeReturnDirection.OUTBOUND,
    )
    signed = sign_nfe_envi_xml(
        build_nfe_return(document, key, OPTIONS, reference),
        signing_material,
        profile=NfeSignatureProfile.NFE4_OFFICIAL_RSA_SHA1,
    )
    OfficialNfeEnvelopeValidator()(signed)
    root = etree.fromstring(signed)
    assert root.xpath("string(//n:ide/n:tpNF)", namespaces=NS) == "1"
    assert root.xpath("string(//n:ide/n:finNFe)", namespaces=NS) == "4"


def test_outbound_return_must_reference_a_purchase_from_the_recipient(mapping):
    from kordena_fiscal.domain import Cnpj

    document = _return_document(mapping, cfop="5202")
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    reference = NfeReturnReference(
        _key(SALE_AT, Cnpj("11222333000181"), 77, 87654321),
        NfeReturnDirection.OUTBOUND,
    )
    with pytest.raises(FiscalValidationError, match="emitida pelo destinatário"):
        build_nfe_return(document, key, OPTIONS, reference)


@pytest.mark.parametrize("cfop", ["1102", "5202"])
def test_return_cfop_must_be_a_return_cfop_in_the_right_direction(mapping, cfop):
    document = _return_document(mapping, cfop=cfop)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    with pytest.raises(FiscalValidationError, match="CFOP"):
        build_nfe_return(document, key, OPTIONS, _inbound(document))


def test_return_document_does_not_reconcile_payments(mapping):
    document = _return_document(mapping)
    document = replace(
        document,
        payments=(FiscalPaymentSnapshot(PaymentMethodKind.PIX, Money(Decimal("1.00"))),),
    )
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    with pytest.raises(FiscalValidationError, match="não concilia pagamento"):
        build_nfe_return(document, key, OPTIONS, _inbound(document))


def test_new_fact_lines_cannot_be_issued_as_a_return(mapping):
    document = _return_document(mapping, fact=False)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    with pytest.raises(FiscalValidationError, match="devolução revisada"):
        build_nfe_return(document, key, OPTIONS, _inbound(document))


def test_return_cannot_reference_itself(mapping):
    document = _return_document(mapping)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    reference = NfeReturnReference(key, NfeReturnDirection.INBOUND)
    with pytest.raises(FiscalValidationError, match="própria chave|competência"):
        build_nfe_return(document, key, OPTIONS, reference)


def test_sale_builder_still_refuses_return_lines(mapping):
    document = _return_document(mapping)
    key = _key(RETURN_AT, document.issuer.cnpj, 2, 12345678)
    with pytest.raises(FiscalValidationError, match="devolução, estorno ou ajuste"):
        build_nfe_sale(document, key, OPTIONS)


def test_reference_requires_an_access_key_and_a_direction():
    with pytest.raises(FiscalValidationError, match="chave de acesso"):
        NfeReturnReference("35261111222333000181550010000000771876543210", "inbound")  # type: ignore[arg-type]
