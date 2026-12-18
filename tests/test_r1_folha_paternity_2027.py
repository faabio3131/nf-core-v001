"""R1-FOLHA-046: licença-paternidade da Lei 15.371/2026 (vigência 01/01/2027).

Fontes oficiais (texto da lei no portal da Câmara, publicação original, DOU 01/04/2026):
- art. 11: licença e salário-paternidade de 10 dias a partir de 01/01/2027 e 15 a partir
  de 01/01/2028; 20 dias a partir de 01/01/2029 só se a meta fiscal da LDO for cumprida
  (§§ 1º e 2º) -> o motor recusa 2029 em diante até confirmação oficial;
- art. 10: Empresa Cidadã (Lei 11.770/2008, art. 1º, II) = +15 dias além do período legal;
- art. 8º: Lei 8.213/1991, art. 73-D, §1º: a empresa paga o salário-paternidade e é
  reembolsada nos termos de regulamento;
- eSocial S-1.3, Tabela 18 (cons. NT 08/2026): 46 licença-paternidade e 47 prorrogação
  Empresa Cidadã, ambos a partir de 01/01/2027.

Parâmetros de 2027/2028 ainda não publicados: só versões SYNTHETIC- isoladas no teste.
Valores esperados à mão: salário R$ 3.000,00, mês comercial de 30 dias, FGTS 8%.
"""

from dataclasses import replace
from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError
from test_r1_folha_leave_codes import database as db_fixture

from kordena_fiscal.tax import payroll_parameters as pp
from kordena_fiscal.tax.payroll_events import Absence, absence, paternity_days

database = db_fixture


def synthetic(year: int) -> pp.PayrollParameters:
    base = pp.by_version("BR-2026.01")
    return replace(
        base,
        version=f"SYNTHETIC-{year}.01",
        engine_label=f"SYNTHETIC-{year}.01",
        valid_from=date(year, 1, 1),
        valid_until=date(year, 12, 31),
        synthetic=True,
        sources=(),
    )


def paternity(start: str, days: int, extension: str | None = None) -> Absence:
    return Absence(kind="paternity", start=start, days=days, evidence="certidao",
                   extension=extension)


def test_duration_follows_lei_15371_by_start_date():
    assert paternity_days(date(2026, 12, 31)) == (5, 20)
    assert paternity_days(date(2027, 1, 1)) == (10, 25)
    assert paternity_days(date(2027, 12, 31)) == (10, 25)
    assert paternity_days(date(2028, 1, 1)) == (15, 30)
    with pytest.raises(ValueError, match="R1-FOLHA-046"):
        paternity_days(date(2029, 1, 1))


@pytest.mark.parametrize(
    "start,days,extension",
    [
        ("2027-01-01", 5, None),  # regra antiga não vale mais
        ("2027-01-01", 20, "adesao"),
        ("2027-03-10", 25, None),  # prorrogação sem adesão
        ("2028-02-29", 10, None),  # 2028 já exige 15
        ("2029-01-01", 20, None),  # condicionado à meta fiscal (art. 11, §§1º-2º)
        ("2029-01-01", 35, "adesao"),
    ],
)
def test_irregular_periods_are_refused(start, days, extension):
    with pytest.raises(ValidationError):
        paternity(start, days, extension)


def test_2026_rule_is_unchanged():
    s = absence(paternity("2026-12-31", 5), 300000)
    assert s.credits == {"Licença-paternidade": 50000}
    assert "Reembolso" not in s.info


def test_2027_salario_paternidade_paid_by_employer_and_reimbursed():
    with pp.synthetic_registry((synthetic(2027),)):
        s = absence(paternity("2027-01-05", 10), 300000)
        ext = absence(paternity("2027-01-05", 25, "adesao-empresa-cidada"), 300000)
    # 3.000 x 10/30 = 1.000,00; FGTS 8% = 80,00.
    assert s.credits == {"Salário-paternidade (reembolsável)": 100000}
    assert s.fund == 8000
    assert "73-D" in s.info["Reembolso"]
    assert "itens 97-98" in s.info["Contribuição patronal"]
    assert s.info["Contribuição do segurado"].startswith("Incide")
    assert s.info["Fim"] == "2027-01-14"
    # +15 dias Empresa Cidadã: 3.000 x 15/30 = 1.500,00, nunca reembolsável.
    assert ext.credits["Prorrogação Empresa Cidadã (não compensável)"] == 150000
    assert (sum(ext.credits.values()), ext.fund) == (250000, 20000)
    assert ext.info["Fim"] == "2027-01-29"


def test_2028_has_fifteen_days_across_the_leap_day():
    with pp.synthetic_registry((synthetic(2027), synthetic(2028))):
        s = absence(paternity("2028-02-20", 15), 300000)
    # 20 a 29/02 (10 dias, ano bissexto) e 01 a 05/03.
    assert s.info["Fim"] == "2028-03-05"
    assert s.credits == {"Salário-paternidade (reembolsável)": 150000}


def test_2027_without_official_parameters_fails_closed():
    with pytest.raises(ValueError):
        absence(paternity("2027-01-05", 10), 300000)


def test_s2230_codes_46_and_47_split_the_period():
    from kordena_fiscal.application.esocial_reviewed import TABLE_18, _absence_period

    assert TABLE_18["46"] == (date(2027, 1, 1), None)
    assert TABLE_18["47"] == (date(2027, 1, 1), None)
    leave = paternity("2027-01-05", 25, "adesao")
    assert _absence_period(leave, "46") == (date(2027, 1, 5), 10)
    assert _absence_period(leave, "47") == (date(2027, 1, 15), 15)
    plain = paternity("2028-01-10", 15)
    assert _absence_period(plain, "46") == (date(2028, 1, 10), 15)
    from kordena_fiscal.application.payroll import Conflict

    with pytest.raises(Conflict, match="ESOCIAL_LEAVE_REVIEW_REQUIRED"):
        _absence_period(plain, "47")  # sem adesão à Empresa Cidadã
    with pytest.raises(Conflict, match="ESOCIAL_LEAVE_REVIEW_REQUIRED"):
        _absence_period(plain, "17")


def test_s2230_end_to_end_with_official_xsd(database, tmp_path):
    """Emite a licença de 2027 no T25 (parâmetros sintéticos isolados) e gera 46 e 47."""
    import os

    from test_r1_folha_leave_codes import prepared, refused, review, xml_for
    from test_t28_portal import ISSUER, scope, synthetic_a1

    from kordena_fiscal.application.esocial_reviewed import (
        REVIEW_ADAPTER,
        sign_reviewed_preview,
    )
    from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

    event = dict(kind="paternity", start="2027-01-05", days=25, evidence="certidao",
                 extension="adesao-empresa-cidada")
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    with pp.synthetic_registry((synthetic(2027),)):
        _, profile, row = prepared(database, tmp_path, event, vault)
    later = datetime(2027, 2, 1, 12, tzinfo=UTC)
    first = xml_for(database, review(profile, row, "46", last_day="2027-01-14",
                                     return_evidence="fim-licenca"), now=later)
    assert (first["dtIniAfast"], first["codMotAfast"], first["dtTermAfast"]) == (
        "2027-01-05", "46", "2027-01-14",
    )
    second = xml_for(database, review(profile, row, "47", last_day="2027-01-29",
                                      return_evidence="retorno"), now=later)
    assert (second["dtIniAfast"], second["codMotAfast"], second["dtTermAfast"]) == (
        "2027-01-15", "47", "2027-01-29",
    )
    # Antes do início não há S-2230 (XSD regra a); 47 não pode ser antecipado como o 18.
    refused(database, review(profile, row, "46"), now=datetime(2027, 1, 4, 12, tzinfo=UTC))
    refused(database, review(profile, row, "47"), now=datetime(2027, 1, 10, 12, tzinfo=UTC))
    for wrong in ("17", "18", "19"):
        refused(database, review(profile, row, wrong), now=later)
    if not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        if os.getenv("NFCORE_REQUIRE_T33_XSD") == "1":
            pytest.fail("NFCORE_REQUIRE_T33_XSD=1 requires the official eSocial XSD archive")
        pytest.skip("official eSocial XSD archive not configured")
    from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

    schemas = configured_esocial_schemas()
    from test_r1_folha_leave_codes import EMPLOYER

    for reason, last in (("46", "2027-01-14"), ("47", "2027-01-29")):
        request = REVIEW_ADAPTER.validate_python(
            review(profile, row, reason, last_day=last, return_evidence="retorno")
        )
        with database.payroll(scope(), "operator") as store:
            signed, _ = sign_reviewed_preview(
                store, request, employer=EMPLOYER, now=later, vault=vault, schemas=schemas
            )
        assert schemas.validate("S-2230", signed, employer=("1", ISSUER[:8])).xml_sha256
