"""NFS-e Nacional 1.01/1.02 coexistence: explicit profiles, offline XSD, no mixing.

1.02 (NT 009/2026) is built and validated offline only. Production stays
fail-closed: neither the dated 1.01 production gate nor a 1.02 production
contract can be selected before external homologation.
"""
import hashlib
import json
from dataclasses import replace
from datetime import date
from importlib.resources import files
from pathlib import Path

import pytest
from lxml import etree
from test_nfse_dps_builder import _certificate, _document, _issuer, _request, _service
from test_nfse_reviewed_deduction_documents import _reviewed

from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    Cpf,
    FiscalAddress,
    FiscalEnvironment,
    FiscalValidationError,
    Money,
    TaxRegimeCode,
)
from kordena_fiscal.gateway.nfse_national_environment import (
    ENV_PRODUCTION_ENABLED,
    ENV_PRODUCTION_URL,
    NationalEnvironmentProfile,
    resolve_national_environment,
)
from kordena_fiscal.issuance.nfe_nfse import NfseNationalTaxTreatment, NfseServiceTaker
from kordena_fiscal.issuance.nfse_dps_builder import (
    SEFIN_DISPATCH_SCHEMA_VERSION,
    build_signed_dps,
    build_unsigned_dps,
    validate_sefin_dps_input,
)
from kordena_fiscal.xml.nfse_nacional_schema import national_dps_validator
from kordena_fiscal.xml.nfse_national_profiles import (
    NFSE_1_02_CONTRACT_DIRECTORY,
    NFSE_1_02_OFFICIAL_HASHES,
    NFSE_1_02_PACKAGE,
    NFSE_1_02_PROFILE,
    NT009_RESTRICTED_PROFILE,
    PRODUCTION_PROFILE,
    PRODUCTION_REVIEW_FROM,
    national_1_02_validator,
    national_restricted_validator,
    schema_version_for_profile,
    select_national_dps_profile,
)
from kordena_fiscal.xml.schema import XmlSchemaValidationError

NS = {"n": "http://www.sped.fazenda.gov.br/nfse"}
ROOT = Path(__file__).resolve().parents[2]
_OFFICIAL_URL = "https://sefin.nfse.gov.br/SefinNacional/nfse"


def _children(element) -> list[str]:
    return [etree.QName(child).localname for child in element]


def _taker() -> NfseServiceTaker:
    return NfseServiceTaker(
        tax_id=Cpf("52998224725"), legal_name="Tomador Nacional",
        address=FiscalAddress(
            street="Rua Central", number="10", district="Centro",
            municipality_name="Sao Paulo",
            jurisdiction=BrazilianJurisdiction("SP", "3550308"),
            postal_code="01001000",
        ),
    )


# RF-001 -- explicit profiles -------------------------------------------------

def test_production_review_gate_is_preserved():
    assert PRODUCTION_REVIEW_FROM == date(2026, 12, 1)


@pytest.mark.parametrize("day", [date(2026, 11, 30), date(2026, 12, 24), date(2027, 1, 1)])
def test_1_02_profile_is_selected_only_for_homologation(day):
    assert select_national_dps_profile(
        environment=FiscalEnvironment.HOMOLOGATION, schema_version="1.02", effective_on=day,
    ) == NFSE_1_02_PROFILE
    with pytest.raises(FiscalValidationError, match="external homologation"):
        select_national_dps_profile(
            environment=FiscalEnvironment.PRODUCTION, schema_version="1.02", effective_on=day,
        )


def test_1_01_selection_and_production_cutover_gate_are_unchanged():
    assert select_national_dps_profile(
        environment=FiscalEnvironment.HOMOLOGATION, schema_version="1.01",
        effective_on=date(2026, 12, 22),
    ) == NT009_RESTRICTED_PROFILE
    assert select_national_dps_profile(
        environment=FiscalEnvironment.PRODUCTION, schema_version="1.01",
        effective_on=date(2026, 11, 30),
    ) == PRODUCTION_PROFILE
    with pytest.raises(FiscalValidationError, match="cutover"):
        select_national_dps_profile(
            environment=FiscalEnvironment.PRODUCTION, schema_version="1.01",
            effective_on=date(2027, 1, 1),
        )


@pytest.mark.parametrize("version", ["1.00", "1.03", "1.2", "", None, 1.02])
def test_unknown_schema_versions_fail_closed(version):
    with pytest.raises(FiscalValidationError):
        select_national_dps_profile(
            environment=FiscalEnvironment.HOMOLOGATION, schema_version=version,
            effective_on=date(2026, 12, 22),
        )


@pytest.mark.parametrize("profile,version", [
    (PRODUCTION_PROFILE, "1.01"), (NT009_RESTRICTED_PROFILE, "1.01"),
    (NFSE_1_02_PROFILE, "1.02"),
])
def test_each_profile_is_bound_to_one_schema_version(profile, version):
    assert schema_version_for_profile(profile) == version


def test_unknown_profile_has_no_schema_version():
    with pytest.raises(FiscalValidationError):
        schema_version_for_profile("unreviewed-profile")


def test_runtime_1_02_package_is_byte_identical_to_versioned_contracts():
    package = files("kordena_fiscal.xml").joinpath("official", NFSE_1_02_PACKAGE)
    contracts = ROOT / NFSE_1_02_CONTRACT_DIRECTORY
    drive_manifest = json.loads(
        (contracts.parent / "manifest.json").read_text(encoding="utf-8"),
    )
    documentary = {
        Path(item["path"]).name: item["sha256"]
        for item in drive_manifest["national_archive"]["files"]
    }
    assert documentary == NFSE_1_02_OFFICIAL_HASHES
    runtime_manifest = json.loads(package.joinpath("manifest.json").read_bytes())
    assert runtime_manifest["files"] == NFSE_1_02_OFFICIAL_HASHES
    assert runtime_manifest["source_archive_sha256"] == (
        drive_manifest["national_archive"]["sha256"]
    )
    for name, digest in NFSE_1_02_OFFICIAL_HASHES.items():
        runtime_bytes = package.joinpath(name).read_bytes()
        assert runtime_bytes == (contracts / name).read_bytes()
        assert hashlib.sha256(runtime_bytes).hexdigest() == digest


@pytest.mark.parametrize("root", [
    "DPS_v1.02.xsd", "NFSe_v1.02.xsd", "pedRegEvento_v1.02.xsd", "evento_v1.02.xsd",
])
def test_all_1_02_roots_compile_offline(root):
    assert national_1_02_validator(root)


def test_1_02_validator_refuses_foreign_roots():
    with pytest.raises(FiscalValidationError):
        national_1_02_validator("DPS_v1.01.xsd")


# RF-002 -- parametrized builder ----------------------------------------------

def test_builder_emits_1_02_and_validates_against_the_1_02_xsd_only():
    xml = build_unsigned_dps(_request(), schema_profile=NFSE_1_02_PROFILE)
    root = etree.fromstring(xml)
    assert root.get("versao") == "1.02"
    national_1_02_validator("DPS_v1.02.xsd").validate_document(xml)
    national_dps_validator("1.02", profile=NFSE_1_02_PROFILE).validate_document(xml)
    with pytest.raises(XmlSchemaValidationError):
        national_restricted_validator("DPS_v1.01.xsd").validate_document(xml)
    info = root.find("n:infDPS", NS)
    # No taker: indDest follows prest directly; RTC layout kept from NT009.
    assert _children(info)[_children(info).index("prest") + 1] == "indDest"
    assert info.findtext("n:indDest", namespaces=NS) == "0"
    assert info.find("n:dest", NS) is None
    assert info.findtext("n:finNFSe", namespaces=NS) == "0"


def test_1_01_output_is_unchanged_and_rejected_by_the_1_02_xsd():
    for profile in (PRODUCTION_PROFILE, NT009_RESTRICTED_PROFILE):
        xml = build_unsigned_dps(_request(), schema_profile=profile)
        root = etree.fromstring(xml)
        assert root.get("versao") == "1.01"
        assert root.find("n:infDPS/n:indDest", NS) is None
        with pytest.raises(XmlSchemaValidationError):
            national_1_02_validator("DPS_v1.02.xsd").validate_document(xml)
    # Default call path is byte-identical with an explicit 1.01 request.
    assert build_unsigned_dps(_request()) == build_unsigned_dps(
        _request(), schema_profile=PRODUCTION_PROFILE, schema_version="1.01",
    )


def test_1_02_and_nt009_differ_only_by_version_and_recipient_indicator():
    nt009 = etree.fromstring(build_unsigned_dps(
        _request(), schema_profile=NT009_RESTRICTED_PROFILE,
    ))
    v102 = etree.fromstring(build_unsigned_dps(_request(), schema_profile=NFSE_1_02_PROFILE))
    indicator = v102.find("n:infDPS/n:indDest", NS)
    v102.find("n:infDPS", NS).remove(indicator)
    v102.set("versao", "1.01")
    assert etree.tostring(v102) == etree.tostring(nt009)


def test_signed_1_02_dps_with_taker_places_indicator_after_toma():
    document = replace(_document(), service_taker=_taker(), dps_number=77)
    signed = build_signed_dps(
        _request(document), _certificate(), schema_profile=NFSE_1_02_PROFILE,
    )
    national_1_02_validator("DPS_v1.02.xsd").validate_document(signed)
    names = _children(etree.fromstring(signed).find("n:infDPS", NS))
    assert names[names.index("toma") + 1] == "indDest"
    assert names[names.index("indDest") + 1] == "serv"


@pytest.mark.parametrize("profile,version", [
    (PRODUCTION_PROFILE, "1.02"), (NT009_RESTRICTED_PROFILE, "1.02"),
    (NFSE_1_02_PROFILE, "1.01"), (NFSE_1_02_PROFILE, "1.00"),
    ("unreviewed-profile", None),
])
def test_profile_and_version_mismatch_never_builds(profile, version):
    with pytest.raises(FiscalValidationError):
        build_unsigned_dps(_request(), schema_profile=profile, schema_version=version)


def test_validator_refuses_1_02_against_any_1_0x_package():
    with pytest.raises(FiscalValidationError):
        national_dps_validator("1.02")
    with pytest.raises(FiscalValidationError):
        national_dps_validator("1.02", profile=NT009_RESTRICTED_PROFILE)
    with pytest.raises(FiscalValidationError):
        national_dps_validator("1.01", profile=NFSE_1_02_PROFILE)


@pytest.mark.parametrize("tax_regime,op_simp_nac", [
    (TaxRegimeCode.NORMAL, "1"),
    (TaxRegimeCode.MEI, "2"),
    (TaxRegimeCode.SIMPLES_NACIONAL, "3"),
    (TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT, "3"),
])
def test_simples_nacional_regimes_validate_offline_under_1_02(tax_regime, op_simp_nac):
    treatment = (
        NfseNationalTaxTreatment(
            iss_taxation_code="1", special_regime_code="0", simples_assessment_code="3",
            normative_reference="Reviewed synthetic Simples sublimit decision",
            rule_version=2, effective_from=date(2026, 1, 1),
        )
        if tax_regime is TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT else None
    )
    services = (_service(iss_amount=Money.zero()),) if tax_regime is TaxRegimeCode.MEI else None
    document = _document(
        issuer=_issuer(tax_regime=tax_regime), services=services, tax_treatment=treatment,
    )
    xml = build_unsigned_dps(_request(document), schema_profile=NFSE_1_02_PROFILE)
    national_1_02_validator("DPS_v1.02.xsd").validate_document(xml)
    reg_trib = etree.fromstring(xml).find("n:infDPS/n:prest/n:regTrib", NS)
    assert reg_trib.findtext("n:opSimpNac", namespaces=NS) == op_simp_nac
    # The DPS IBSCBS group stays optional in 1.02; this builder emits none.
    assert etree.fromstring(xml).find("n:infDPS/n:IBSCBS", NS) is None


def test_simples_excess_sublimit_still_requires_reviewed_decision_under_1_02():
    document = _document(issuer=_issuer(tax_regime=TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT))
    with pytest.raises(FiscalValidationError, match="regApTribSN"):
        build_unsigned_dps(_request(document), schema_profile=NFSE_1_02_PROFILE)


def test_rtc_base_adjustment_with_national_dfe_validates_under_1_02():
    xml = build_signed_dps(
        _request(_reviewed()), _certificate(), schema_profile=NFSE_1_02_PROFILE,
    )
    national_1_02_validator("DPS_v1.02.xsd").validate_document(xml)
    root = etree.fromstring(xml)
    assert root.findtext(
        ".//n:docAjusteBC/n:dFeNacional/n:chaveDFe", namespaces=NS,
    ) == "3" * 50
    assert root.findtext(".//n:vAjusteBC/n:vAjusteBCISSQN", namespaces=NS) == "10.00"


def test_1_02_series_contract_matches_nt009_range():
    accepted = replace(_document(), dps_series=89999)
    national_1_02_validator("DPS_v1.02.xsd").validate_document(
        build_unsigned_dps(_request(accepted), schema_profile=NFSE_1_02_PROFILE),
    )
    with pytest.raises(XmlSchemaValidationError):
        build_unsigned_dps(
            _request(replace(_document(), dps_series=90000)), schema_profile=NFSE_1_02_PROFILE,
        )


def test_live_sefin_dispatch_sends_1_02_in_homologation_only(monkeypatch):
    from kordena_fiscal.gateway.nfse_national_environment import (
        ENV_HOMOLOGATION_DPS_VERSION,
        national_dispatch_schema_version,
    )

    monkeypatch.delenv(ENV_HOMOLOGATION_DPS_VERSION, raising=False)
    # Production keeps its 1.01 contract (and its own review gate).
    assert SEFIN_DISPATCH_SCHEMA_VERSION == "1.01"
    assert national_dispatch_schema_version(FiscalEnvironment.PRODUCTION, env={
        ENV_HOMOLOGATION_DPS_VERSION: "1.02",
    }) == "1.01"
    # Produção restrita transmits NT 009 / DPS 1.02 by default.
    assert validate_sefin_dps_input(_document()) == NFSE_1_02_PROFILE
    # Host rollback to the 1.01 contract, and invalid values fail closed.
    monkeypatch.setenv(ENV_HOMOLOGATION_DPS_VERSION, "1.01")
    assert validate_sefin_dps_input(_document()) == NT009_RESTRICTED_PROFILE
    monkeypatch.setenv(ENV_HOMOLOGATION_DPS_VERSION, "1.03")
    with pytest.raises(FiscalValidationError, match="DPS version setting"):
        validate_sefin_dps_input(_document())


# RF-003 -- environment binding ------------------------------------------------

def test_homologation_environment_binds_schema_version_explicitly():
    default = resolve_national_environment(FiscalEnvironment.HOMOLOGATION, env={})
    assert default.schema_version == "1.01"
    v102 = resolve_national_environment(
        FiscalEnvironment.HOMOLOGATION, env={}, schema_version="1.02",
    )
    assert v102.schema_version == "1.02"
    assert v102.nfse_url == default.nfse_url and v102.tp_amb == 2


def test_production_environment_refuses_1_02_before_reading_host_configuration():
    enabled = {ENV_PRODUCTION_ENABLED: "true", ENV_PRODUCTION_URL: _OFFICIAL_URL}
    assert resolve_national_environment(
        FiscalEnvironment.PRODUCTION, env=enabled,
    ).schema_version == "1.01"
    for env in ({}, enabled):
        with pytest.raises(FiscalValidationError, match="schema version"):
            resolve_national_environment(
                FiscalEnvironment.PRODUCTION, env=env, schema_version="1.02",
            )
    with pytest.raises(FiscalValidationError):
        NationalEnvironmentProfile(
            FiscalEnvironment.PRODUCTION, 1, _OFFICIAL_URL, "nfse-nacional-producao", "1.02",
        )
    with pytest.raises(FiscalValidationError):
        resolve_national_environment(
            FiscalEnvironment.HOMOLOGATION, env={}, schema_version="1.00",
        )


def test_environment_refuses_dps_from_another_contract():
    v101 = resolve_national_environment(FiscalEnvironment.HOMOLOGATION, env={})
    v102 = resolve_national_environment(
        FiscalEnvironment.HOMOLOGATION, env={}, schema_version="1.02",
    )
    xml_101 = build_unsigned_dps(_request(), schema_profile=NT009_RESTRICTED_PROFILE)
    xml_102 = build_unsigned_dps(_request(), schema_profile=NFSE_1_02_PROFILE)
    v101.require_dps_version(xml_101)
    v102.require_dps_version(xml_102)
    with pytest.raises(FiscalValidationError, match="schema version"):
        v101.require_dps_version(xml_102)
    with pytest.raises(FiscalValidationError, match="schema version"):
        v102.require_dps_version(xml_101)
    with pytest.raises(FiscalValidationError):
        v101.require_dps_version(b"<not-xml")

