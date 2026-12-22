"""R1-FOLHA bloco C: intermitente, aprendiz, paternidade 2029, reintegração e PR #707.

Synthetic data only. Hand-worked amounts in each test.
"""

import os

import pytest
from lxml import etree
from pydantic import ValidationError
from test_r1_folha_closure_033_048 import END, INTERMITTENT, POLICY, REINSTATEMENT, convocations
from test_r1_folha_internship import INTERN, RECESS
from test_t23_department import ITEM, LINK, WORKER, send
from test_t23_department import client_for as plain_client
from test_t23_department import database as db_fixture
from test_t24_payroll import LINE, action, command
from test_t25_events import FIRST, SECOND, TERM, C, issue, result
from test_t27_provisions import close
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1
from test_t28_reviewed_events import EMPLOYER, NOW, PREVIEW, body
from test_t29_obligations import facts, post

from kordena_fiscal.application.esocial_reviewed import REVIEW_ADAPTER, reviewed_xml
from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.tax import payroll_events as pe
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture
APPRENTICE = Contract.model_validate(dict(C.model_dump(mode="json"), kind="apprentice"))


# --- C1: R1-FOLHA-034, política revisada do próprio empregador ------------------------


def test_intermittent_with_the_employers_reviewed_policy_and_empty_registry():
    assert pe.INTERMITTENT_AVERAGE_POLICIES == {}
    event = END | dict(reviewed_policy=POLICY.model_dump(mode="json"))
    r = result(event, contract=INTERMITTENT, prior=convocations())
    assert r["credits"] == {"Aviso prévio indenizado (média do art. 37)": 100000}
    assert r["details"]["Revisão da política"] == "revisao-sintetica"
    assert r["details"]["Fundamento da política"] == "parecer-sintetico"
    with pytest.raises(ValidationError):  # a versão revisada é a que o evento nomeia
        pe.IntermittentTermination(**(event | dict(policy="v2")))
    with pytest.raises(Conflict, match="INTERMITTENT_AVERAGE_POLICY"):
        result(END, contract=INTERMITTENT, prior=convocations())


# --- C2: R1-FOLHA-022, desligamentos do aprendiz --------------------------------------

APPRENTICE_END = dict(TERM, notice="none")


def test_apprentice_terminations_of_clt_art_433():
    for kind, code in (("apprentice_performance", "41"), ("apprentice_school", "42")):
        r = result(dict(APPRENTICE_END, kind=kind, cause_code=code), contract=APPRENTICE)
        assert "Indenização art. 479 CLT" not in r["credits"]
        with pytest.raises(ValueError):  # Tabela 19: motivo 41/42
            result(dict(APPRENTICE_END, kind=kind, cause_code="02"), contract=APPRENTICE)
        with pytest.raises(ValueError):  # só para aprendiz
            result(dict(APPRENTICE_END, kind=kind, cause_code=code))
    with pytest.raises(ValueError):  # acordo (art. 484-A) sem regra para aprendiz
        result(dict(TERM, kind="agreement"), contract=APPRENTICE)


def test_early_dismissal_of_the_apprentice_pays_clt_art_479():
    # 60 days left (15/06 -> 14/08): half of 3.000,00 x 60/30 = 3.000,00.
    r = result(dict(APPRENTICE_END, contract_term="2026-08-14"), contract=APPRENTICE)
    assert r["credits"]["Indenização art. 479 CLT"] == 300000
    assert r["details"]["Termo original"] == "2026-08-14"
    for bad in (
        dict(APPRENTICE_END),  # o termo original nunca é inferido
        dict(APPRENTICE_END, contract_term="2026-06-15"),
        dict(TERM, contract_term="2026-08-14"),  # aviso indenizado não cabe
    ):
        with pytest.raises(ValueError):
            result(bad, contract=APPRENTICE)
    with pytest.raises(ValueError):  # CLT comum não tem art. 479 aqui
        result(dict(TERM, contract_term="2026-08-14"))


# --- C3: R1-FOLHA-048, 20 dias de paternidade só com o ato oficial ---------------------

PATERNITY = dict(kind="paternity", start="2029-03-01", days=20, evidence="certidao")
TARGET = dict(start="2029-01-01", act="ato-oficial-sintetico", review="dp")


def test_paternity_twenty_days_from_the_attached_official_act():
    assert pe.PATERNITY_TWENTY_DAYS_FROM is None
    with pytest.raises(ValidationError):
        pe.Absence(**PATERNITY)
    assert pe.Absence(**PATERNITY, fiscal_target=TARGET).legal_days() == 20
    assert pe.Absence(**(PATERNITY | dict(days=35, extension="cidada")), fiscal_target=TARGET)
    with pytest.raises(ValidationError):  # o ato nunca antecipa para antes de 2029
        pe.Absence(**PATERNITY, fiscal_target=TARGET | dict(start="2028-12-31"))
    with pytest.raises(ValidationError):  # e não vale para outras licenças
        pe.Absence(kind="maternity", start="2029-03-01", days=120, evidence="x",
                   fiscal_target=TARGET)
    # Antes do início indicado pelo ato continuam os 15 dias de 2028.
    late = TARGET | dict(start="2030-01-01")
    with pytest.raises(ValidationError):
        pe.Absence(**PATERNITY, fiscal_target=late)


# --- C3: R1-FOLHA-050, 13º do desligamento revertido ---------------------------------


def test_reinstatement_nets_the_reverted_13th_with_review():
    term = dict(facts=issue(TERM, key="exit")["facts"], result=result(TERM))
    paid = term["result"]["credits"]["13º salário"]
    rein = dict(facts=issue(REINSTATEMENT, key="rein")["facts"])
    with pytest.raises(Conflict, match="REINSTATEMENT_BONUS_REVIEW"):
        result(SECOND, prior=[term, rein])
    netted = result(dict(SECOND, reinstatement_review="dp"), prior=[term, rein])
    plain = result(dict(SECOND, external_advance=paid, advance_evidence="x"))
    assert netted["net"] == plain["net"] and netted["gross"] == plain["gross"]
    with pytest.raises(ValueError):  # a revisão só existe depois de uma reintegração
        result(dict(SECOND, reinstatement_review="dp", external_advance=1,
                    advance_evidence="x"))


def test_reinstatement_does_not_deduct_the_first_installment_twice():
    # Codex review of PR #731: first installment, termination, reinstatement, second.
    first = dict(FIRST, start="2026-05-04")
    paid_first = dict(facts=issue(first, key="f1")["facts"], result=result(first))
    term = dict(facts=issue(TERM, key="exit")["facts"],
                result=result(TERM, prior=[paid_first]))
    assert term["result"]["deductions"]["Adiantamento 13º"] == paid_first["result"]["gross"]
    total = term["result"]["credits"]["13º salário"]
    rein = dict(facts=issue(REINSTATEMENT, key="rein")["facts"])
    netted = result(dict(SECOND, reinstatement_review="dp"), prior=[paid_first, term, rein])
    # Everything already paid for the year (first installment plus the termination's
    # balance) counts once: the same as an evidenced advance of the whole 13º.
    plain = result(dict(SECOND, external_advance=total, advance_evidence="x"))
    assert netted["net"] == plain["net"] and netted["gross"] == plain["gross"]


# --- C4: review do Codex na PR #707 --------------------------------------------------


def test_recess_taken_in_the_same_cycle_counts():
    first = dict(facts=issue(RECESS, key="r1")["facts"])
    # 10/01 -> 01/09 = 7 complete months -> 17 days; 15 already taken in the cycle.
    later = dict(RECESS, start="2026-09-01", days=3)
    assert result(later, contract=INTERN)["details"]["Dias de direito"] == "17"
    with pytest.raises(ValueError):
        result(later, contract=INTERN, prior=[first])
    r = result(dict(later, days=2), contract=INTERN, prior=[first])
    assert r["details"]["Dias já usufruídos no ciclo"] == "15"


OBLIGATION = dict(
    worker="W",
    family=dict(children=1, evidence="certidao"),
    alimony=[dict(order="proc-1", beneficiary="benef-1", mode="fixed", amount=10000)],
)


def monthly(c):
    r = action(c, dict(command(), pay=[dict(LINE, fixed=150000)], obligations=[OBLIGATION]))
    assert r.status_code == 200, r.text
    return r.json()


def test_s1200_and_s1210_carry_the_monthly_obligations(database, tmp_path):
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    for record in (WORKER, LINK, ITEM):
        assert send(c, record).status_code == 200
    for code, nature in (("D", "9201"), ("P", "9213"), ("S", "1409")):
        assert send(c, dict(ITEM, code=code, nature=nature, name=code + " teste")).status_code \
            == 200
    view = c.get(URL).json()
    (src,) = view["personnel_sources"]
    row = monthly(c)
    w = row["result"]["workers"]["W"]
    # 1.500,00: INSS 112,50; salário-família 67,54; pensão 100,00 -> líquido 1.355,04.
    assert (w["family_allowance"], w["alimony"], w["net"]) == (6754, 10000, 135504)
    refs = dict(alimony=dict(code="P", revision=1), family_allowance=dict(code="S", revision=1))
    common = {k: v for k, v in src.items() if k not in ("contract", "worker", "kind")}
    common.update(cpf="52998224725", statement="M1", ordinary_clt_101_single_contract=True,
                  payroll_digest=row["digest"], competence="2026-01-01", deduction_rubrics=refs)
    earnings = body(view["profile_sha256"], "S-1200", **common, lotation="L1", table="DP",
                    income_assessment=0, exposure=1, inss_rubric="D")
    payment = body(view["profile_sha256"], "S-1210", **common, paid_on="2026-01-30",
                   settlement_evidence="bank")
    with database.payroll(scope(), "operator") as store:

        def project(payload):
            return etree.fromstring(reviewed_xml(
                store, REVIEW_ADAPTER.validate_python(payload), employer=EMPLOYER, now=NOW
            )[0])

        items = {i[0].text: i[2].text
                 for i in project(earnings).xpath("//*[local-name()='itensRemun']")}
        assert items == dict(R="1500.00", D="112.50", P="100.00", S="67.54")
        assert project(payment).xpath("//*[local-name()='vrLiq']/text()") == ["1355.04"]
        for invalid in ({}, dict(alimony=refs["alimony"]),
                        refs | dict(alimony=dict(code="S", revision=1))):
            with pytest.raises(Conflict):
                project(earnings | dict(deduction_rubrics=invalid))
    if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        for req in (earnings, payment):
            r = c.post(PREVIEW, json=req, headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")})
            assert r.status_code == 200, r.text[:200]


def test_family_allowance_is_deducted_from_the_social_security_guide(database, tmp_path):
    c = plain_client(tmp_path, database)
    for item in (WORKER, LINK, ITEM):
        assert send(c, item).status_code == 200
    totals = monthly(c)["result"]["totals"]
    close(c)
    social = sum(totals.get(k, 0) for k in ("inss", "cpp", "rat", "third_party"))
    data = facts()
    data["esocial"].update(previdenciario=social, fgts=totals["fgts"])
    preview = post(c, data)
    assert preview.status_code == 200, preview.text
    row = preview.json()
    # Lei 8.213 art. 68: the employer pays the quota and deducts it from the guide.
    assert row["deductions"] == dict(salario_familia=6754)
    assert row["darf"]["previdenciario"] == social - 6754 + 100
