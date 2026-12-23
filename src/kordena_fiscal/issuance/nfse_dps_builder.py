"""Builds the official National NFS-e DPS XML from the canonical domain model.

Constructs the ``<DPS>`` document defined by the real, hash-pinned schema
shipped under ``xml/official/NFSE_NACIONAL_1.0x`` directly from an
``NfseAuthorizationRequest`` -- no field is invented beyond what the
canonical issuer/document already carries. The unsigned XML is validated
against the pinned XSD (``national_dps_validator``) before being handed to
the existing XMLDSig signer (``sign_nfse_dps_xml``); this module performs no
cryptography of its own and never reads or writes the A1 vault.

DPS series and serial MUST be reserved by the canonical durable fiscal
Unit of Work before calling this builder. Neither hashes nor MAX+1 can
allocate fiscal numbers. Special ISS regimes and Simples sublimit assessment
require an effective-dated reviewed treatment, never a provisional fallback.
"""
from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from lxml import etree

from kordena_fiscal.domain import (
    Cnpj,
    Cpf,
    FiscalEnvironment,
    FiscalValidationError,
    TaxRegimeCode,
)
from kordena_fiscal.issuance.nfe_nfse import (
    NfseAuthorizationRequest,
    NfseCanonicalDocument,
    NfseDeductionDocument,
    NfseForeignAddress,
)
from kordena_fiscal.issuance.nfse_dps_identity import national_dps_id
from kordena_fiscal.signing.nfse_xmldsig import sign_nfse_dps_xml
from kordena_fiscal.vault import EphemeralCertificateMaterial
from kordena_fiscal.xml.nfse_nacional_schema import national_dps_validator
from kordena_fiscal.xml.nfse_national_profiles import (
    NFSE_1_02_PROFILE,
    NT009_RESTRICTED_PROFILE,
    PRODUCTION_PROFILE,
    SCHEMA_VERSION_1_01,
    SCHEMA_VERSION_1_02,
    SUPPORTED_NATIONAL_SCHEMA_VERSIONS,
    schema_version_for_profile,
    select_national_dps_profile,
)

_NFSE_NS = "http://www.sped.fazenda.gov.br/nfse"
# Default/legacy DPS layout. 1.02 is opt-in per call and bound to its own
# profile and XSD package; the live SEFIN dispatch path stays on 1.01 until
# the 1.02 external homologation is proven and an explicit change enables it.
_SCHEMA_VERSION = SCHEMA_VERSION_1_01
# Production dispatch layout. Homologation (produção restrita) transmits 1.02;
# see ``national_dispatch_schema_version`` for the per-environment binding.
SEFIN_DISPATCH_SCHEMA_VERSION = SCHEMA_VERSION_1_01
_VER_APLIC = "nfcore-dps-v1"  # TSVerAplic: TSString, maxLength 20
_CENT = Decimal("0.01")

# National DPS "opSimpNac" is a distinct official code table from our domain's
# TaxRegimeCode (CRT); the two enumerations are NOT numerically compatible
# and must be translated explicitly rather than passed through.
_OP_SIMP_NAC: dict[TaxRegimeCode, str] = {
    TaxRegimeCode.NORMAL: "1",  # Nao optante
    TaxRegimeCode.MEI: "2",  # Optante - MEI
    TaxRegimeCode.SIMPLES_NACIONAL: "3",  # Optante - ME/EPP
    TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT: "3",  # Optante - ME/EPP (sublimite excedido)
}


def _child(parent: etree._Element, tag: str, text: str) -> etree._Element:
    element = etree.SubElement(parent, f"{{{_NFSE_NS}}}{tag}")
    element.text = text
    return element


def _money(value: Decimal) -> str:
    # TSDec15V2 accepts "0", "0.NN" or "[1-9]...[.NN]"; two fixed decimals
    # satisfy every branch of that pattern.
    return f"{value:.2f}"


def _deduction_reference(
    record: etree._Element, item: NfseDeductionDocument, *, nt009: bool,
) -> None:
    """Serialize only reviewed identifiers in the choice allowed by each XSD."""
    if item.kind in ("nfe", "nfse"):
        if nt009:
            dfe = etree.SubElement(record, f"{{{_NFSE_NS}}}dFeNacional")
            _child(dfe, "tipoChaveDFe", "2" if item.kind == "nfe" else "1")
            _child(dfe, "chaveDFe", item.access_key)
        else:
            _child(record, "chNFe" if item.kind == "nfe" else "chNFSe", item.access_key)
        return
    assert item.document_number is not None and item.document_label is not None
    if nt009:
        if item.kind == "non_fiscal":
            other = etree.SubElement(record, f"{{{_NFSE_NS}}}docOutro")
            _child(other, "nDoc", item.document_number)
            _child(other, "xDoc", item.document_label)
        else:
            assert item.document_municipality is not None
            other = etree.SubElement(record, f"{{{_NFSE_NS}}}docFiscalOutro")
            _child(other, "cMunDocFiscal", item.document_municipality)
            _child(other, "nDocFiscal", item.document_number)
            _child(other, "xDocFiscal", item.document_label)
    elif item.kind == "municipal_nfse":
        municipal = etree.SubElement(record, f"{{{_NFSE_NS}}}NFSeMun")
        _child(municipal, "cMunNFSeMun", item.document_municipality or "")
        _child(municipal, "nNFSeMun", item.document_number)
        _child(municipal, "cVerifNFSeMun", item.verification_code or "")
    elif item.kind == "paper_invoice":
        paper = etree.SubElement(record, f"{{{_NFSE_NS}}}NFNFS")
        _child(paper, "nNFS", item.document_number)
        _child(paper, "modNFS", item.paper_model or "")
        _child(paper, "serieNFS", item.paper_series or "")
    else:
        _child(record, "nDoc" if item.kind == "non_fiscal" else "nDocFisc",
               item.document_number)


def _require_durable_dps_numbering(request: NfseAuthorizationRequest) -> tuple[str, str]:
    """Use only a UoW-assigned, fingerprint-bound DPS series and serial.

    An unnumbered request is safe for read-only preaudit/recovery but must not
    be signed or transmitted, even to a production-restrita endpoint.
    """
    document = request.document
    if document.dps_number is None:
        raise FiscalValidationError(
            "DPS number not reserved by durable fiscal Unit of Work"
        )
    return str(document.dps_series), str(document.dps_number)

def resolve_dps_schema_version(schema_profile: str, schema_version: str | None) -> str:
    """Bind the DPS ``versao`` to the profile; a mismatch never builds."""
    expected = schema_version_for_profile(schema_profile)
    if schema_version is None:
        return expected
    if schema_version not in SUPPORTED_NATIONAL_SCHEMA_VERSIONS:
        raise FiscalValidationError("Unsupported National DPS schema version")
    if schema_version != expected:
        raise FiscalValidationError(
            "National DPS schema version does not match the selected profile"
        )
    return schema_version


def build_unsigned_dps(
    request: NfseAuthorizationRequest, *, schema_profile: str = PRODUCTION_PROFILE,
    schema_version: str | None = None,
) -> bytes:
    """Build and schema-validate the exact canonical DPS before signing.

    Fail-closed: any field this builder cannot populate confidently from
    verified document data raises ``FiscalValidationError`` rather than
    guessing or silently omitting a required XSD element.

    ``schema_version`` defaults to the profile's own version (1.01 for the
    dated SEFIN profiles, 1.02 for ``NFSE_1_02_PROFILE``); the root ``versao``
    attribute and the XSD validator always come from that same binding.
    """
    if not isinstance(request, NfseAuthorizationRequest):
        raise FiscalValidationError("DPS builder requires an NfseAuthorizationRequest")
    version = resolve_dps_schema_version(schema_profile, schema_version)
    is_1_02 = version == SCHEMA_VERSION_1_02
    # 1.02 keeps the NT009 (RTC) DPS structure: finNFSe, cNBS before
    # xDescServ, vAjusteBC and dFeNacional references.
    is_nt009 = schema_profile in (NT009_RESTRICTED_PROFILE, NFSE_1_02_PROFILE)
    validator = national_dps_validator(version, profile=schema_profile)
    document = request.document
    issuer = document.issuer

    if len(document.services) != 1:
        raise FiscalValidationError(
            "National DPS schema models exactly one service per DPS; split "
            "multi-line NFS-e documents into one DPS submission per line"
        )
    service = document.services[0]

    if service.national_taxation_code is None or not (
        len(service.national_taxation_code) == 6 and service.national_taxation_code.isdigit()
    ):
        raise FiscalValidationError(
            "NFS-e service line requires a 6-digit numeric national_taxation_code (cTribNac)"
        )

    cnpj = issuer.cnpj.value
    if not cnpj.isdigit():
        raise FiscalValidationError(
            "DPS Id/CNPJ elements require a purely numeric CNPJ; this issuer "
            "carries an alphanumeric CNPJ not yet supported by the pinned schema"
        )

    issuer_municipality = issuer.address.jurisdiction.municipality_ibge_code
    if issuer_municipality is None or not issuer_municipality.isdigit():
        raise FiscalValidationError("DPS requires a numeric issuer municipality IBGE code")
    issuer_municipality = issuer_municipality.zfill(7)
    if len(issuer_municipality) != 7:
        raise FiscalValidationError("issuer municipality IBGE code must have 7 digits")

    service_municipality = document.service_jurisdiction.municipality_ibge_code
    if service_municipality is None or not service_municipality.isdigit():
        raise FiscalValidationError("DPS requires a numeric service jurisdiction IBGE code")
    service_municipality = service_municipality.zfill(7)

    op_simp_nac = _OP_SIMP_NAC.get(issuer.tax_regime)
    if op_simp_nac is None:
        raise FiscalValidationError(
            f"unsupported tax regime for NFS-e Nacional: {issuer.tax_regime!r}"
        )

    serie, n_dps = _require_durable_dps_numbering(request)
    dps_id = national_dps_id(issuer_municipality, cnpj, int(serie), int(n_dps))

    root = etree.Element(f"{{{_NFSE_NS}}}DPS", nsmap={None: _NFSE_NS})  # type: ignore[dict-item]
    root.set("versao", version)
    info = etree.SubElement(root, f"{{{_NFSE_NS}}}infDPS", Id=dps_id)

    # Environment comes only from the durable document scope; the transport
    # additionally requires an explicit production grant before any send.
    _child(
        info, "tpAmb",
        "1" if document.scope.environment is FiscalEnvironment.PRODUCTION else "2",
    )
    _child(
        info,
        "dhEmi",
        document.issued_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S") + "+00:00",
    )
    _child(info, "verAplic", _VER_APLIC)
    _child(info, "serie", serie)
    _child(info, "nDPS", n_dps)
    _child(info, "dCompet", document.competence_date.strftime("%Y-%m-%d"))
    _child(info, "tpEmit", "1")  # Prestador -- this flow always submits on the issuer's own behalf
    if is_nt009:
        _child(info, "finNFSe", "0")  # Regular NFS-e; no credit/debit adjustment inferred.
    _child(info, "cLocEmi", issuer_municipality)

    if document.national_substitution is not None:
        # Official 1.01 order: cLocEmi, subst, prest. A replacement is ONE new
        # DPS with the original key, never a stand-alone cancellation POST.
        review = document.national_substitution
        original_key = review.original_invoice_reference
        if not original_key.startswith(issuer_municipality[:2]):
            raise FiscalValidationError("National replacement original UF mismatch")
        subst = etree.SubElement(info, f"{{{_NFSE_NS}}}subst")
        _child(subst, "chSubstda", original_key)
        _child(subst, "cMotivo", review.reason_code)
        _child(subst, "xMotivo", review.reason_description.strip())

    prest = etree.SubElement(info, f"{{{_NFSE_NS}}}prest")
    _child(prest, "CNPJ", cnpj)
    if issuer.municipal_registration is not None:
        im = issuer.municipal_registration.number
        if len(im) > 15:
            raise FiscalValidationError("municipal registration exceeds the 15-character IM limit")
        _child(prest, "IM", im)
    _child(prest, "xNome", issuer.legal_name.strip())
    end = etree.SubElement(prest, f"{{{_NFSE_NS}}}end")
    # Official National DPS 1.01 TCEndereco requires endNac/endExt before
    # xLgr. This issuer carries a Brazilian CNPJ/IBGE and must use endNac.
    end_nac = etree.SubElement(end, f"{{{_NFSE_NS}}}endNac")
    _child(end_nac, "cMun", issuer_municipality)
    _child(end_nac, "CEP", issuer.address.postal_code)
    _child(end, "xLgr", issuer.address.street.strip())
    _child(end, "nro", issuer.address.number.strip())
    if issuer.address.complement:
        _child(end, "xCpl", issuer.address.complement.strip())
    _child(end, "xBairro", issuer.address.district.strip())
    reg_trib = etree.SubElement(prest, f"{{{_NFSE_NS}}}regTrib")
    _child(reg_trib, "opSimpNac", op_simp_nac)
    treatment = document.national_tax_treatment
    if issuer.tax_regime is TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT and (
        treatment is None or treatment.simples_assessment_code is None
    ):
        raise FiscalValidationError(
            "Simples excess sublimit requires a reviewed regApTribSN decision"
        )
    if treatment is not None and treatment.simples_assessment_code is not None:
        _child(reg_trib, "regApTribSN", treatment.simples_assessment_code)
    # For an ordinary profile without a special fiscal decision, '0' is
    # the explicit official "Nenhum" regime. Nonzero regimes can only come
    # from the reviewed document decision, versioned with competence.
    _child(reg_trib, "regEspTrib", (
        treatment.special_regime_code if treatment is not None else "0"
    ))

    # Toma is placed after prest and before serv under the official 1.01 XSD.
    # The source reference is NOT a tax identity and is never substituted here.
    if document.service_taker is not None:
        taker = document.service_taker
        toma = etree.SubElement(info, f"{{{_NFSE_NS}}}toma")
        if isinstance(taker.tax_id, Cnpj):
            _child(toma, "CNPJ", taker.tax_id.value)
        elif isinstance(taker.tax_id, Cpf):
            _child(toma, "CPF", taker.tax_id.value)
        elif taker.nif is not None:
            _child(toma, "NIF", taker.nif)
        elif taker.no_nif_reason is not None:
            _child(toma, "cNaoNIF", taker.no_nif_reason)
        else:
            raise FiscalValidationError("Canonical taker tax identity is missing")
        if taker.municipal_registration is not None:
            _child(toma, "IM", taker.municipal_registration)
        _child(toma, "xNome", taker.legal_name)
        if taker.address is not None:
            address = taker.address
            end_taker = etree.SubElement(toma, f"{{{_NFSE_NS}}}end")
            if isinstance(address, NfseForeignAddress):
                ext = etree.SubElement(end_taker, f"{{{_NFSE_NS}}}endExt")
                _child(ext, "cPais", address.country_code)
                _child(ext, "cEndPost", address.postal_code)
                _child(ext, "xCidade", address.city)
                _child(ext, "xEstProvReg", address.region)
            else:
                national = etree.SubElement(end_taker, f"{{{_NFSE_NS}}}endNac")
                _child(national, "cMun", address.jurisdiction.municipality_ibge_code or "")
                _child(national, "CEP", address.postal_code)
            _child(end_taker, "xLgr", address.street)
            _child(end_taker, "nro", address.number)
            if address.complement is not None:
                _child(end_taker, "xCpl", address.complement)
            _child(end_taker, "xBairro", address.district)

    if is_1_02:
        # 1.02 moved the RTC recipient indicator from IBSCBS to infDPS and
        # made it mandatory right after toma. The canonical document has no
        # recipient distinct from the taker, so only "0" (tomador = adquirente
        # = destinatario) is truthful; <dest> is never emitted from here.
        _child(info, "indDest", "0")

    serv = etree.SubElement(info, f"{{{_NFSE_NS}}}serv")
    loc_prest = etree.SubElement(serv, f"{{{_NFSE_NS}}}locPrest")
    _child(loc_prest, "cLocPrestacao", service_municipality)
    c_serv = etree.SubElement(serv, f"{{{_NFSE_NS}}}cServ")
    _child(c_serv, "cTribNac", service.national_taxation_code)
    if service.municipal_taxation_detail is not None:
        _child(c_serv, "cTribMun", service.municipal_taxation_detail)
    if not is_nt009:
        _child(c_serv, "xDescServ", service.description.strip())
    if service.nbs_code is not None:
        # NBS 2.0 required by Santana's official XSD.
        # The user must provide the reviewed classification.
        _child(c_serv, "cNBS", service.nbs_code)
    if is_nt009:
        _child(c_serv, "xDescServ", service.description.strip())

    if treatment is not None and treatment.complementary_information is not None:
        additional = etree.SubElement(serv, f"{{{_NFSE_NS}}}infoCompl")
        _child(additional, "xInfComp", treatment.complementary_information)

    valores = etree.SubElement(info, f"{{{_NFSE_NS}}}valores")
    v_serv_prest = etree.SubElement(valores, f"{{{_NFSE_NS}}}vServPrest")
    _child(v_serv_prest, "vServ", _money(service.gross_amount.amount))
    if service.deduction_amount.amount > 0:
        group = "vAjusteBC" if is_nt009 else "vDedRed"
        amount_field = "vAjusteBCISSQN" if is_nt009 else "vDR"
        ded_red = etree.SubElement(valores, f"{{{_NFSE_NS}}}{group}")
        documents = treatment.deduction_documents if treatment is not None else ()
        if not documents:
            _child(ded_red, amount_field, _money(service.deduction_amount.amount))
        else:
            # The legacy XSD uses a choice, while NT009 admits the document
            # list alongside the explicit ISS adjustment. Do not infer codes.
            if is_nt009:
                _child(ded_red, amount_field, _money(service.deduction_amount.amount))
            records = etree.SubElement(ded_red, f"{{{_NFSE_NS}}}documentos")
            for item in documents:
                name = "docAjusteBC" if is_nt009 else "docDedRed"
                record = etree.SubElement(records, f"{{{_NFSE_NS}}}{name}")
                if is_nt009:
                    _child(record, "tpAjusteBC", item.nt009_code)
                    if item.description is not None:
                        _child(record, "xTpAjusteBC", item.description)
                    _child(record, "vTotDoc", _money(item.document_total_amount.amount))
                    _child(record, "vAjusteAplic", _money(item.applied_amount.amount))
                    _child(record, "dtEmiDoc", item.issued_on.isoformat())
                    _deduction_reference(record, item, nt009=True)
                else:
                    _deduction_reference(record, item, nt009=False)
                    _child(record, "tpDedRed", item.legacy_code)
                    if item.legacy_code == "99" and item.description is not None:
                        _child(record, "xDescOutDed", item.description)
                    _child(record, "dtEmiDoc", item.issued_on.isoformat())
                    _child(record, "vDedutivelRedutivel", _money(item.eligible_amount.amount))
                    _child(record, "vDeducaoReducao", _money(item.applied_amount.amount))
                if item.supplier_tax_id is not None:
                    supplier = etree.SubElement(record, f"{{{_NFSE_NS}}}fornec")
                    _child(supplier, "CNPJ" if len(item.supplier_tax_id) == 14 else "CPF",
                           item.supplier_tax_id)
                    _child(supplier, "xNome", item.supplier_name or "")
    trib = etree.SubElement(valores, f"{{{_NFSE_NS}}}trib")
    trib_mun = etree.SubElement(trib, f"{{{_NFSE_NS}}}tribMun")
    iss_taxation = treatment.iss_taxation_code if treatment is not None else "1"
    _child(trib_mun, "tribISSQN", iss_taxation)
    if treatment is not None and iss_taxation == "3":
        if treatment.result_country_code is None:
            raise FiscalValidationError("Exported ISS service requires country")
        _child(trib_mun, "cPaisResult", treatment.result_country_code)
    if treatment is not None and iss_taxation == "2":
        if treatment.immunity_type_code is None:
            raise FiscalValidationError("Immune ISS service requires immunity type")
        _child(trib_mun, "tpImunidade", treatment.immunity_type_code)
    # The pinned 1.01 XSD orders the optional BM before tpRetISSQN.
    if treatment is not None and treatment.municipal_benefit_id is not None:
        benefit = etree.SubElement(trib_mun, f"{{{_NFSE_NS}}}BM")
        _child(benefit, "nBM", treatment.municipal_benefit_id)
    taxable = service.taxable_amount.amount
    iss_amount = service.iss_amount.amount
    # XSD 1.01 changed TCTribMunicipal field order: tpRetISSQN before pAliq.
    _child(trib_mun, "tpRetISSQN", "2" if service.iss_withheld else "1")
    if treatment is not None and treatment.iss_rate is not None:
        # Exact reviewed rate, never reverse-engineer from a rounded cent amount.
        _child(trib_mun, "pAliq", treatment.iss_rate)
    elif taxable > 0 and iss_amount > 0:
        # Legacy offline/synthetic preparation only; the live SEFIN boundary
        # rejects ordinary taxable policies without their exact reviewed rate.
        rate = (iss_amount / taxable * 100).quantize(_CENT, rounding=ROUND_HALF_UP)
        _child(trib_mun, "pAliq", _money(rate))
    withholding = document.federal_withholding
    if withholding is not None:
        # Reviewed values only (review_reference is mandatory on the object).
        if withholding.base != service.gross_amount.amount.quantize(_CENT):
            raise FiscalValidationError("federal withholding base must equal the service value")
        trib_fed = etree.SubElement(trib, f"{{{_NFSE_NS}}}tribFed")
        if withholding.pis or withholding.cofins:
            pis_cofins = etree.SubElement(trib_fed, f"{{{_NFSE_NS}}}piscofins")
            _child(pis_cofins, "CST", withholding.cst)
            _child(pis_cofins, "vBCPisCofins", _money(withholding.base))
            _child(pis_cofins, "pAliqPis", _money(withholding.pis_rate))
            _child(pis_cofins, "pAliqCofins", _money(withholding.cofins_rate))
            _child(pis_cofins, "vPis", _money(withholding.pis))
            _child(pis_cofins, "vCofins", _money(withholding.cofins))
            _child(pis_cofins, "tpRetPisCofins", withholding.retention_type)
        if withholding.irrf:
            _child(trib_fed, "vRetIRRF", _money(withholding.irrf))
        if withholding.csll:
            _child(trib_fed, "vRetCSLL", _money(withholding.csll))
    tot_trib = etree.SubElement(trib, f"{{{_NFSE_NS}}}totTrib")
    _child(tot_trib, "indTotTrib", "0")  # Decreto 8.264/2014: no tax-total estimate declared

    unsigned_xml = etree.tostring(root, encoding="utf-8", xml_declaration=False)
    validator.validate_document(unsigned_xml)
    return unsigned_xml


def build_signed_dps(
    request: NfseAuthorizationRequest, certificate: EphemeralCertificateMaterial,
    *, schema_profile: str = PRODUCTION_PROFILE, schema_version: str | None = None,
) -> bytes:
    """Sign the same schema-validated DPS used to correlate fiscal receipts."""
    return sign_nfse_dps_xml(
        build_unsigned_dps(
            request, schema_profile=schema_profile, schema_version=schema_version,
        ),
        certificate,
    )


def validate_sefin_dps_input(document: NfseCanonicalDocument) -> str:
    """Deterministic profile checks before reservation/dispatch; no A1 or I/O.

    Dispatch uses the active endpoint release, not the backdated competence or
    issue date. A prepared legacy document is checked again before transmission.
    """
    from kordena_fiscal.gateway.nfse_national_environment import (
        national_dispatch_schema_version,
    )

    if document.scope.environment not in (
        FiscalEnvironment.HOMOLOGATION, FiscalEnvironment.PRODUCTION,
    ):
        raise FiscalValidationError("Unsupported SEFIN fiscal environment")
    profile = select_national_dps_profile(
        environment=document.scope.environment,
        schema_version=national_dispatch_schema_version(document.scope.environment),
        effective_on=datetime.now(UTC).date(),
    )
    # NT 009 keeps the DPS series range (1..89999) in 1.01 and 1.02.
    if (
        profile in (NT009_RESTRICTED_PROFILE, NFSE_1_02_PROFILE)
        and document.dps_series >= 90000
    ):
        raise FiscalValidationError("NT009 DPS series must be between 1 and 89999")
    return profile


def build_sefin_signed_dps(
    request: NfseAuthorizationRequest, certificate: EphemeralCertificateMaterial,
) -> bytes:
    """SEFIN uses its own dated profile; municipal Simpliss retains its contract."""
    profile = validate_sefin_dps_input(request.document)
    return build_signed_dps(request, certificate, schema_profile=profile)
