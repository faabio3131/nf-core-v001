"""Explicit, offline national schema profiles; municipal layouts stay independent."""
from datetime import date
from functools import lru_cache
from importlib.resources import files

from kordena_fiscal.domain import FiscalEnvironment, FiscalValidationError

from .schema import SchemaResource, SchemaSet, XmlSchemaValidator

PRODUCTION_PROFILE = "production-20260209"
NT009_RESTRICTED_PROFILE = "nt009-prodrest-20261020"
NT009_RESTRICTED_FROM = date(2026, 10, 20)
# Planned production cutover requires the actual production package to be
# revalidated. Never silently keep an obsolete production layout afterwards.
PRODUCTION_REVIEW_FROM = date(2026, 12, 1)
NT009_OFFICIAL_SOURCE = (
    "https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/"
    "producao-restrita/esquemas_prod_restrita_20261020.zip"
)
NT009_OFFICIAL_HASHES = {
    "CNC_v1.00.xsd": "7032188bb6f137d52b16512583b739a361e6b1434c42cb539a29b8efa32f8321",
    "DPS_v1.01.xsd": "fe45e5250a48e519aba89fc6a472863b8e602ed957778fb64692804933a00d0c",
    "NFSe_v1.01.xsd": "af0bd2d8c50acba3d9c3f3f515426eca083b3f66e3211ce8dd48a7cf101818b8",
    "evento_v1.01.xsd": "986d0a1c4d27454f712169849aa7c2380aaa4560bd9c920e0ff03ba6599ae28b",
    "pedRegEvento_v1.01.xsd": "e90b6816d29cca0bd5ed8f86ad98d3b7b0d8bbfc11a7583e6ff8f98170fd4009",
    "tiposCnc_v1.00.xsd": "af606b7317824fa8fa7ad8e44bac2ad8530cd5d162ebcdec647205473c41d525",
    "tiposComplexos_v1.01.xsd": "4f66f7c15bd3b05b3a16cbe5fa671b90c10e4c9c74276038730be1c8c794b721",
    "tiposEventos_v1.01.xsd": "1b32bea21089dc232d78b62d805e9c07382f440d4e0ea2cb3fb6b82ebde68c11",
    "tiposSimples_v1.01.xsd": "562e326724f85cd7c41176d35e67c542376784d4c950ec1719704d480a8af226",
    "xmldsig-core-schema.xsd": "8c9792a056aedcadfc95bf16f2d7448a35da40df71533e20aea37d0329980c48",
}


# Explicit schema-version contracts. 1.01 keeps its dated SEFIN profiles; 1.02
# (NT 009/2026, Release 4 planned for 2026-12-24, recommended cutover
# 2027-01-01) is available for offline build and XSD validation only.
SCHEMA_VERSION_1_01 = "1.01"
SCHEMA_VERSION_1_02 = "1.02"
SUPPORTED_NATIONAL_SCHEMA_VERSIONS = (SCHEMA_VERSION_1_01, SCHEMA_VERSION_1_02)
NFSE_1_02_PROFILE = "nfse-nacional-1.02-20261208"
NFSE_1_02_PACKAGE = "NFSE_NACIONAL_1.02_20261208"
# Byte-identical runtime copy of contracts/official/drive_20261221/national_1_02
# (documentary package versioned in PR #724); hashes equal that manifest.
NFSE_1_02_CONTRACT_DIRECTORY = "contracts/official/drive_20261221/national_1_02"
NFSE_1_02_SOURCE = (
    "repository:" + NFSE_1_02_CONTRACT_DIRECTORY
    + " (esquemas-xsd-v1.02-20261208.zip, sha256 "
    "1674752917cda3f7d7ba318c4550e2dd9a1c5af93009680f24f42616db4529e3)"
)
NFSE_1_02_OFFICIAL_HASHES = {
    "CNC_v1.00.xsd": "eec2bfbf7b00e1b098f72d097a2d7a1bb103340ccd760bdfea1d539a5f7b6826",
    "DPS_v1.02.xsd": "9a63a03fc220eb1859075354fd32e7acd96c0903ee905c5dd0ca928074c25a07",
    "NFSe_v1.02.xsd": "c0ff9343af22ba9672882eddffa1f0c8a5718da6aa00e644dfbb436088898d90",
    "evento_v1.02.xsd": "72152f2610bc515d3b7a7ea51def03b2786c09c3c8d57487e7c62493e5de9e38",
    "pedRegEvento_v1.02.xsd": "4577cd8b7ecfa97cf7feb48b34be9c03c67732895768528cc7d7833f37357a03",
    "tiposCnc_v1.02.xsd": "9c71b0764f40c4e0265ce4175e31b8f1654880fbd2f5739fc7c2b44981b709f8",
    "tiposComplexos_v1.02.xsd": "e54883863f2add2dd7e14586cfc56519e2a79422e0d8bca113e962b921effe77",
    "tiposEventos_v1.02.xsd": "4e9ddebf9b88fc1841bda6658d8fce74a86041609372eb73b2add73bfc20faf0",
    "tiposSimples_v1.02.xsd": "62b3de90b9678a587b00da737866399157c11368e3a673686d6ea65f275b9a6a",
    "xmldsig-core-schema.xsd": "8c9792a056aedcadfc95bf16f2d7448a35da40df71533e20aea37d0329980c48",
}
_PROFILE_SCHEMA_VERSIONS = {
    PRODUCTION_PROFILE: SCHEMA_VERSION_1_01,
    NT009_RESTRICTED_PROFILE: SCHEMA_VERSION_1_01,
    NFSE_1_02_PROFILE: SCHEMA_VERSION_1_02,
}


def schema_version_for_profile(profile: object) -> str:
    """The single DPS ``versao`` a profile may carry; unknown profiles fail closed."""
    if not isinstance(profile, str) or profile not in _PROFILE_SCHEMA_VERSIONS:
        raise FiscalValidationError("Unsupported National DPS schema profile")
    return _PROFILE_SCHEMA_VERSIONS[profile]


def select_national_dps_profile(
    *, environment: FiscalEnvironment, schema_version: str, effective_on: date,
) -> str:
    if (
        not isinstance(environment, FiscalEnvironment)
        or schema_version not in SUPPORTED_NATIONAL_SCHEMA_VERSIONS
        or type(effective_on) is not date
    ):
        raise FiscalValidationError("Invalid national schema selection context")
    if schema_version == SCHEMA_VERSION_1_02:
        if environment is FiscalEnvironment.HOMOLOGATION:
            return NFSE_1_02_PROFILE
        if environment is FiscalEnvironment.PRODUCTION:
            # Fail closed: 1.02 production needs proven external homologation
            # and an explicit reviewed change of this gate.
            raise FiscalValidationError(
                "National 1.02 production requires external homologation"
            )
        raise FiscalValidationError("Unsupported national fiscal environment")
    if environment is FiscalEnvironment.HOMOLOGATION:
        return (
            NT009_RESTRICTED_PROFILE if effective_on >= NT009_RESTRICTED_FROM
            else PRODUCTION_PROFILE
        )
    if environment is FiscalEnvironment.PRODUCTION:
        if effective_on >= PRODUCTION_REVIEW_FROM:
            raise FiscalValidationError("National production schema cutover requires review")
        return PRODUCTION_PROFILE
    raise FiscalValidationError("Unsupported national fiscal environment")


@lru_cache(maxsize=4)
def national_restricted_validator(root_schema: str) -> XmlSchemaValidator:
    if root_schema not in (
        "DPS_v1.01.xsd", "NFSe_v1.01.xsd",
        "pedRegEvento_v1.01.xsd", "evento_v1.01.xsd",
    ):
        raise FiscalValidationError("Unsupported National NT009 schema root")
    directory = files("kordena_fiscal.xml").joinpath(
        "official", "NFSE_NACIONAL_1.01_NT009_20261020",
    )
    return XmlSchemaValidator(SchemaSet(
        version=NT009_RESTRICTED_PROFILE,
        root_schema=root_schema,
        resources=tuple(
            SchemaResource(name, directory.joinpath(name).read_bytes(), digest)
            for name, digest in NT009_OFFICIAL_HASHES.items()
        ),
        source_uri=NT009_OFFICIAL_SOURCE,
    ))


_NFSE_1_02_ROOTS = frozenset({
    "DPS_v1.02.xsd", "NFSe_v1.02.xsd", "pedRegEvento_v1.02.xsd", "evento_v1.02.xsd",
})


@lru_cache(maxsize=4)
def national_1_02_validator(root_schema: str) -> XmlSchemaValidator:
    """Offline, hash-pinned NFS-e Nacional 1.02 validator (no I/O, no network)."""
    if root_schema not in _NFSE_1_02_ROOTS:
        raise FiscalValidationError("Unsupported National 1.02 schema root")
    directory = files("kordena_fiscal.xml").joinpath("official", NFSE_1_02_PACKAGE)
    return XmlSchemaValidator(SchemaSet(
        version=NFSE_1_02_PROFILE,
        root_schema=root_schema,
        resources=tuple(
            SchemaResource(name, directory.joinpath(name).read_bytes(), digest)
            for name, digest in NFSE_1_02_OFFICIAL_HASHES.items()
        ),
        source_uri=NFSE_1_02_SOURCE,
    ))
