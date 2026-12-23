"""Canonical DPS identity formatting; never allocates a fiscal number."""
import re

from kordena_fiscal.domain import FiscalValidationError


def national_dps_id(municipality: str, cnpj: str, series: int, number: int) -> str:
    if (
        len(municipality) != 7 or not municipality.isascii() or not municipality.isdecimal()
        or len(cnpj) != 14 or not cnpj.isascii() or not cnpj.isdecimal()
        or type(series) is not int or not 1 <= series <= 99_999
        or type(number) is not int or not 1 <= number <= 999_999_999_999_999
    ):
        raise FiscalValidationError("DPS identity requires a legal reserved issuer serial")
    return f"DPS{municipality}1{cnpj}{series:05d}{number:015d}"


# Official TSChaveNFSe patterns. 1.01 (NT 004) keys are 50 digits. 1.02
# (NT 009, XSD 2026-12-08) keeps 50 positions but admits an alphanumeric
# federal inscription and a 4-character random code before the check digit:
# Mun(7) AmbGer(1) TpInsc(1) Insc(14) nNFSe(13) AAMM(4) serie(5) cod(4) DV(1).
_KEY_1_02 = re.compile(r"[0-9]{9}[0-9A-Z]{14}[0-9]{22}[0-9A-Z]{4}[0-9]")


def is_national_nfse_key(key: object, versao: str) -> bool:
    """True only for a key in the official shape of the given NFS-e layout."""
    if not isinstance(key, str) or len(key) != 50 or not key.isascii():
        return False
    if versao == "1.01":
        return key.isdecimal()
    if versao == "1.02":
        return _KEY_1_02.fullmatch(key) is not None
    return False


def is_any_national_nfse_key(key: object) -> bool:
    """Shape check before the layout is known; the receipt still binds versao."""
    return is_national_nfse_key(key, "1.01") or is_national_nfse_key(key, "1.02")
