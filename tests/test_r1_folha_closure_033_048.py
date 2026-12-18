"""R1-FOLHA-033, 034, 043, 047 e 048: encerramento das pendências da folha.

Fontes conferidas na origem (ver docs/NFCORE_V1_FOLHA_CERTIFICACAO_INTEGRAL.md):
Lei 15.371/2026, Parecer SEI 4140/2026/MF (itens 85, 90, 97-103), Portaria MTP
671/2021 art. 37, eSocial S-1.3 (Tabelas cons. NT 08/2026 e XSD), SD Cosit nº 1/2009.
Fontes citadas pelo Fábio e não lidas na origem (rede): MOS S-1.3 S-1010 §7.1/7.2,
Manual Web Geral S-2298, Manual FGTS Digital §4.1.1.3.3, Lei 8.213 art. 71-A.

Valores esperados à mão: salário R$ 3.000,00, mês comercial de 30 dias, FGTS 8%.
Dados sintéticos; parâmetros de 2027 só em versões SYNTHETIC- isoladas no teste.
"""

from datetime import date

import pytest
from pydantic import ValidationError
from test_r1_folha_cession import month
from test_r1_folha_esocial_dp import identity, portal, project, schema_ok
from test_r1_folha_intermittent import CALL, INTERMITTENT
from test_r1_folha_paternity_2027 import synthetic
from test_t23_department import ITEM, LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t25_events import ILL, SECOND, TERM, C, V, call, issue, pdf, result
from test_t28_portal import URL, scope
from test_t28_reviewed_events import body

from kordena_fiscal.application.payroll import Conflict, Contract
from kordena_fiscal.application.payroll_obligations import _event, _vacation_double_reviewed
from kordena_fiscal.tax import payroll_events as pe
from kordena_fiscal.tax import payroll_parameters as pp
from kordena_fiscal.tax import rubric_incidences as incidences
from kordena_fiscal.tax.payroll_events import Absence, absence, paternity_days

database = db_fixture

ADOPTION = dict(kind="adoption", start="2026-02-10", days=120, evidence="termo-de-guarda")
COURT = "0" * 19 + "1"


def facts(event, key, revision):
    data = issue(event, key=key)
    data["facts"]["contract_revision"] = revision
    return data


# --- R1-FOLHA-033: licença-adotante -------------------------------------------------


def test_adoption_is_paid_by_social_security_and_keeps_fgts():
    r = result(ADOPTION)
    # Lei 8.213 art. 71-A §1º: pago diretamente pela Previdência; nada compensável.
    assert r["credits"] == {} and r["gross"] == 0
    # FGTS (codIncFGTS 11): 3.000 x 120/30 = 12.000,00 x 8% = 960,00.
    assert r["fgts"] == 96000
    d = r["details"]
    assert d["Fim"] == "2026-06-09" and d["Benefício pago pela Previdência"] == 1200000
    assert "71-A" in d["Pagamento"] and d["Natureza eSocial"] == "9930"


def test_adoption_empresa_cidada_extension_is_paid_by_the_employer():
    r = result(dict(ADOPTION, days=180, extension="adesao-empresa-cidada"))
    assert r["credits"] == {"Prorrogação Empresa Cidadã (não compensável)": 600000}
    assert r["fgts"] == 144000 and r["details"]["Fim"] == "2026-08-08"
    # MOS S-1010 item 7.2, motivo 18: incidências mostradas, a rubrica segue revisada.
    assert r["details"]["Incidências da prorrogação"].startswith("codIncCP 15")


def test_maternity_extension_shows_the_mos_incidences_and_paternity_does_not():
    m = absence(Absence(kind="maternity", start="2026-02-10", days=180, evidence="c",
                        extension="adesao"), 300000)
    assert "item 7.2, motivo 18" in m.info["Incidências da prorrogação"]
    with pp.synthetic_registry((synthetic(2027),)):
        p = absence(Absence(kind="paternity", start="2027-01-04", days=25, evidence="c",
                            extension="adesao"), 300000)
    # MOS item 24.1: incidências do salário-paternidade só depois do regulamento.
    assert "Incidências da prorrogação" not in p.info


@pytest.mark.parametrize("days,extension", [(60, None), (150, None), (180, None), (120, "x")])
def test_adoption_period_is_the_legal_one(days, extension):
    with pytest.raises(ValidationError):
        Absence(kind="adoption", start="2026-02-10", days=days, evidence="t", extension=extension)


def test_monthly_close_does_not_pay_the_adoption_days_again(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK, ITEM)
    r = call(c, issue(ADOPTION, key="adocao"))
    assert r.status_code == 200, r.text
    assert "Benefício pago pela Previdência" in pdf(r.content)
    # Fevereiro: dias 1 a 9 pagos pela empresa; 10 em diante pela Previdência.
    assert month(c, "2026-02-01", fixed=60000, working_days=10).status_code == 409
    assert month(c, "2026-02-01", fixed=60000, working_days=9).status_code == 200
    # Março inteiro no benefício: a linha não pode pagar nada (sem pagamento duplicado).
    assert month(c, "2026-03-01", fixed=300000).status_code == 409
    assert month(c, "2026-03-01", fixed=0).status_code == 200


def test_reason_20_has_three_official_descriptions():
    from kordena_fiscal.application.esocial_reviewed import (
        ABSENCE_CODES,
        TABLE_18,
        TABLE_18_DESCRIPTIONS,
        _absence_period,
    )

    assert TABLE_18["20"][0] == date(2014, 1, 1)
    texts = TABLE_18_DESCRIPTIONS["20"]
    assert len(texts) == 3 and texts[-1][0] == date(2027, 1, 1)
    assert "responsável parental sobrevivente" in texts[-1][1]
    assert ABSENCE_CODES["adoption"] == ("20", "18")
    leave = Absence(**dict(ADOPTION, days=180, extension="adesao"))
    assert _absence_period(leave, "20") == (date(2026, 2, 10), 120)
    assert _absence_period(leave, "18") == (date(2026, 6, 10), 60)


# --- R1-FOLHA-048: licença-paternidade (Lei 15.371/2026 e Parecer SEI 4140/2026) -----


def test_paternity_paid_by_social_security_from_2027():
    with pp.synthetic_registry((synthetic(2027),)):
        s = absence(Absence(kind="paternity_inss", start="2027-01-04", days=10, evidence="c"),
                    300000)
    assert s.credits == {} and s.fund == 8000
    assert "73-D, §3º" in s.info["Pagamento"] and s.info["Natureza eSocial"] == "9928"
    assert s.info["Contribuição do segurado"].startswith("Incide")
    assert "itens 97-98" in s.info["Contribuição patronal"]
    with pytest.raises(ValidationError):
        Absence(kind="paternity_inss", start="2026-12-28", days=5, evidence="c")
    with pytest.raises(ValidationError):  # pagamento direto não tem prorrogação
        Absence(kind="paternity_inss", start="2027-01-04", days=25, evidence="c", extension="x")


def test_equivalence_to_maternity_has_120_days_and_no_extension():
    with pp.synthetic_registry((synthetic(2027),)):
        s = absence(Absence(kind="paternity_equivalent", start="2027-01-04", days=120,
                            evidence="certidao"), 300000)
    assert s.credits == {"Salário-paternidade (reembolsável)": 1200000}
    assert "392-D" in s.info["Equiparação"]
    assert s.info["Mecanismo de reembolso"].startswith("Bloqueado")
    with pytest.raises(ValidationError):
        Absence(kind="paternity_equivalent", start="2027-01-04", days=120, evidence="c",
                extension="x")


def test_empresa_cidada_extension_follows_parecer_items_85_and_101():
    with pp.synthetic_registry((synthetic(2027),)):
        s = absence(Absence(kind="paternity", start="2027-01-04", days=25, evidence="c",
                            extension="adesao"), 300000)
    assert s.credits["Prorrogação Empresa Cidadã (não compensável)"] == 150000
    assert "itens 85 e 101" in s.info["Prorrogação"]


def test_twenty_days_in_2029_only_from_a_governed_official_act(monkeypatch):
    with pytest.raises(ValueError, match="R1-FOLHA-046"):
        paternity_days(date(2029, 1, 1))
    with pytest.raises(ValidationError):
        pe.FiscalTargetEvidence(start="2028-12-31", act="ato", review="revisao")
    evidence = pe.FiscalTargetEvidence(start="2029-01-01", act="ato-oficial", review="rev")
    monkeypatch.setattr(pe, "PATERNITY_TWENTY_DAYS_FROM", evidence)
    assert paternity_days(date(2029, 1, 1)) == (20, 35)
    assert paternity_days(date(2028, 12, 31)) == (15, 30)


def test_new_reasons_46_to_52_and_refused_ones():
    from kordena_fiscal.application.esocial_reviewed import ABSENCE_CODES, TABLE_18

    for code in ("46", "47", "48", "49", "50", "51", "52"):
        assert TABLE_18[code] == (date(2027, 1, 1), None)
    assert ABSENCE_CODES["paternity_inss"] == ("46", "48")
    assert ABSENCE_CODES["paternity_equivalent"] == ("51", "52")
    # 49 (atestado) e 50 (deficiência) dependem de regulamento: nenhum evento os produz.
    assert not any(code in ("49", "50") for codes in ABSENCE_CODES.values() for code in codes)


# --- Matriz de incidências (S-1010) ----------------------------------------------------


@pytest.mark.parametrize(
    "nature,start,cp,ir,fgts,ok",
    [
        ("9930", "2026-01-01", "25", "9", "11", True),
        ("9930", "2026-01-01", "21", "9", "11", False),  # pago pela Previdência, não 21
        ("9931", "2026-01-01", "26", "9", "12", True),
        ("4052", "2026-12-01", "23", "11", "11", True),
        ("4052", "2026-11-01", "23", "11", "11", False),  # natureza só de 12/2026
        ("9928", "2027-01-01", "27", "9", "11", True),
        ("9928", "2027-01-01", "27", "11", "11", False),  # benefício não é rendimento
        ("1024", "2026-01-01", "00", "13", "00", True),
        ("1024", "2026-01-01", "11", "13", "11", False),  # dobra: fora de INSS e FGTS
        ("1000", "2026-01-01", "11", "11", "11", True),  # natureza não governada aqui
    ],
)
def test_incidence_matrix(nature, start, cp, ir, fgts, ok):
    assert incidences.check(nature, date.fromisoformat(start), cp, ir, fgts) is ok


def test_rubric_preview_refuses_a_wrong_incidence(database, tmp_path):
    from datetime import UTC, datetime

    from test_t28_portal import ISSUER, REVIEW, client_for

    from kordena_fiscal.application.esocial_projection import RubricReview, rubric_xml
    from kordena_fiscal.domain.identifiers import Cnpj

    c = client_for(tmp_path / "owner", database)
    assert send(c, dict(ITEM, nature="1024")).status_code == 200
    now = datetime.now(UTC)
    with database.payroll(scope(), "operator") as store:
        with pytest.raises(Conflict, match="ESOCIAL_RUBRIC_INCIDENCE"):
            rubric_xml(store, RubricReview.model_validate(REVIEW), issuer=Cnpj(ISSUER), now=now)
        good = dict(REVIEW, social_security="00", income_tax="13", fgts="00")
        data, _ = rubric_xml(store, RubricReview.model_validate(good), issuer=Cnpj(ISSUER),
                             now=now)
    assert b"<e:codIncCP>00</e:codIncCP>" in data


# --- R1-FOLHA-047: dobra de férias -----------------------------------------------------


def test_vacation_dobra_and_its_third_are_irrf_income():
    r = result(dict(V, acquisition="2024-01-01"))
    assert r["credits"]["Dobra de férias"] == 300000
    assert r["credits"]["Terço da dobra"] == 100000
    # INSS e FGTS seguem sem a dobra (Lei 8.212 art. 28 §9º "d"; Lei 8.036 art. 15 §6º).
    plain = result(V)
    assert r["fgts"] == plain["fgts"] == 32000
    assert r["deductions"]["INSS provisório"] == plain["deductions"]["INSS provisório"]
    # IRRF sobre 8.000,00 - desconto simplificado 607,20 = 7.392,80:
    # 27,5% - 908,73 = 1.124,29 (antes da revisão, só 4.000,00 entravam na base).
    assert plain["deductions"]["IRRF férias"] == 0
    assert r["deductions"]["IRRF férias"] == 112429
    assert r["details"]["IRRF da dobra"] == "Incide (SD Cosit nº 1/2009)"
    row = _event(r)
    assert (row["gross"], row["exempt"]) == (800000, 0)


def test_certified_receipts_with_the_old_dobra_block_the_automatic_close():
    _vacation_double_reviewed({"credits": {"Férias": 300000, "Dobra de férias": 300000}})
    with pytest.raises(Conflict, match="VACATION_DOUBLE_IRRF_REVIEW"):
        _vacation_double_reviewed({"credits": {"Dobra e terço": 400000}})


# --- R1-FOLHA-043: reintegração --------------------------------------------------------

REINSTATEMENT = dict(
    kind="reinstatement",
    start="2026-11-03",
    effective="2026-11-03",
    type="1",
    court_case=COURT,
    decision="acordao-sintetico",
    termination="exit",
)


@pytest.mark.parametrize(
    "changes",
    [
        dict(effective="2026-11-04"),  # efeitos financeiros depois do retorno
        dict(court_case=None),
        dict(type="9"),
        dict(type="2", court_case=None),
        dict(back_pay=100000),  # sem evidência
        dict(offsets=1000, offset_evidence="x"),  # compensação maior que as diferenças
        dict(back_pay=100000, back_pay_evidence="d", offsets=1000),  # sem fundamento
    ],
)
def test_reinstatement_facts_are_recorded_never_inferred(changes):
    with pytest.raises(ValidationError):
        pe.Reintegration(**(REINSTATEMENT | changes))


def test_reinstatement_needs_the_termination_it_reverts():
    ended = Contract.model_validate(dict(C.model_dump(mode="json"), end="2026-06-15"))
    term = dict(key="exit", facts=issue(TERM, key="exit")["facts"])
    with pytest.raises(Conflict, match="EVENT_ORDER"):
        result(REINSTATEMENT, contract=ended)
    with pytest.raises(Conflict, match="EVENT_ORDER"):
        result(dict(REINSTATEMENT, termination="other"), contract=ended, prior=[term])
    with pytest.raises(ValueError):  # efeitos antes do desligamento
        result(dict(REINSTATEMENT, effective="2026-06-15"), contract=ended, prior=[term])
    r = result(REINSTATEMENT, contract=ended, prior=[term])
    assert r["gross"] == 0 and r["details"]["Matrícula"].startswith("Mantida")
    assert r["details"]["Processo"] == COURT


def test_reinstated_worker_has_a_regular_payroll(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    assert call(c, issue(TERM, key="exit")).status_code == 200
    # Antes da reintegração nada depois do desligamento é aceito.
    assert call(c, facts(dict(ILL, start="2026-11-10"), "ill", 2)).status_code in (409, 422)
    r = call(c, facts(REINSTATEMENT, "back", 2))
    assert r.status_code == 200, r.text
    assert "Termo de reintegração" in pdf(r.content)
    # Mesma matrícula reaberta (revisão 3, sem data de fim); o desligamento fica no histórico.
    with database.payroll(scope(), "operator") as store:
        rows = store.conn.execute(
            "SELECT event_key FROM fm_dp_events ORDER BY sequence_no"
        ).fetchall()
        revision, raw = store.latest()[("contract", LINK["code"])]
    assert [k for (k,) in rows] == ["exit", "back"]
    assert revision == 3 and raw["end"] is None
    # Eventos posteriores válidos: afastamento depois do retorno.
    r = call(c, facts(dict(ILL, start="2026-11-10"), "ill", 3))
    assert r.status_code == 200, r.text
    # O 13º de 2026 já foi pago na rescisão revertida: revisão, sem compensação automática.
    r = call(c, facts(SECOND, "bonus", 3))
    assert r.status_code == 409 and "REINSTATEMENT_BONUS_REVIEW" in r.text
    # Uma segunda reintegração sem novo desligamento não existe.
    assert call(c, facts(dict(REINSTATEMENT, start="2026-12-01", effective="2026-12-01"),
                         "again", 3)).status_code == 409

    # S-2298: o desligamento revertido é a fonte, e o XML segue os fatos registrados.
    view = c.get(URL).json()
    (src,) = view["reinstatement_sources"]
    assert src["event_key"] == "exit"
    req = body(
        view["profile_sha256"], "S-2298", **identity(src), type="1", court_case=COURT,
        returned="2026-11-03", effective="2026-11-03",
    )
    project(database, req)
    schema_ok(c, req)  # XSD oficial S-1.3 quando o pacote está configurado
    for bad in (
        dict(returned="2026-11-04", effective="2026-11-04"),
        dict(type="2", court_case=None, amnesty_law="L8878de1994"),
        dict(court_case="0" * 19 + "2"),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)


# --- R1-FOLHA-034: rescisão do contrato intermitente -----------------------------------

END = dict(
    kind="intermittent_termination",
    reason="dismissal",
    start="2026-08-31",
    notice="indemnified",
    policy="v1",
    fgts_termination_base=50000,
    fund_statement="extrato-sintetico",
    cause_code="02",
)
POLICY = pe.AveragePolicy(
    version="v1",
    parcels=["remuneration", "weekly_rest", "additions"],
    divisor="months_with_pay",
    basis="parecer-sintetico",
    review="revisao-sintetica",
    notice_length="thirty_days",
)


def convocations():
    may = dict(facts=issue(CALL)["facts"])
    july = dict(facts=issue(dict(CALL, start="2026-07-06", end="2026-07-17"))["facts"])
    return [may, july]


def test_intermittent_termination_is_refused_without_a_reviewed_policy():
    with pytest.raises(Conflict, match="INTERMITTENT_AVERAGE_POLICY"):
        result(END, contract=INTERMITTENT, prior=convocations())
    with pytest.raises(ValueError):  # o evento não vale para contrato comum
        result(END, contract=C)


@pytest.mark.parametrize(
    "changes",
    [
        dict(reason="cause"),  # justa causa sem aviso
        dict(reason="resignation", notice="indemnified"),
        dict(fund_statement=None),
        dict(cause_code="2"),
    ],
)
def test_intermittent_termination_facts(changes):
    with pytest.raises(ValidationError):
        pe.IntermittentTermination(**(END | changes))


def test_intermittent_termination_with_a_reviewed_policy(monkeypatch):
    monkeypatch.setitem(pe.INTERMITTENT_AVERAGE_POLICIES, "v1", POLICY)
    r = result(END, contract=INTERMITTENT, prior=convocations())
    # Duas convocações de 1.000,00 (800 + 160 + 40) em dois meses: média 1.000,00.
    assert r["credits"] == {"Aviso prévio indenizado (média do art. 37)": 100000}
    assert r["fgts"] == 8000
    d = r["details"]
    assert (d["Média apurada"], d["Divisor"], d["Convocações consideradas"]) == (100000, 2, 2)
    assert d["Fundamento"] == "Portaria MTP 671/2021, art. 37"
    # Acordo (CLT 484-A): metade do aviso e multa de 20% sobre 500,00.
    agreement = result(END | dict(reason="agreement"), contract=INTERMITTENT,
                       prior=convocations())
    assert agreement["credits"]["Aviso prévio indenizado (média do art. 37)"] == 50000
    # Outra política revisada, com divisor pelos meses do contrato (01/2024 a 08/2026 = 32).
    other = POLICY.model_copy(update=dict(version="v2", divisor="contract_months",
                                          parcels=["remuneration"]))
    monkeypatch.setitem(pe.INTERMITTENT_AVERAGE_POLICIES, "v2", other)
    r = result(END | dict(policy="v2"), contract=INTERMITTENT, prior=convocations())
    assert (r["details"]["Média apurada"], r["details"]["Divisor"]) == (5000, 32)
    with pytest.raises(Conflict, match="INTERMITTENT_AVERAGE_POLICY"):
        result(END | dict(policy="livre"), contract=INTERMITTENT, prior=convocations())


def test_paternity_inss_days_are_left_out_of_the_monthly_close():
    from kordena_fiscal.tax.payroll_events import PAID_BY_SOCIAL_SECURITY

    assert set(PAID_BY_SOCIAL_SECURITY) == {"adoption", "paternity_inss"}
    assert "paternity_equivalent" not in PAID_BY_SOCIAL_SECURITY  # empresa paga e é reembolsada


def test_s2230_reason_20_for_the_adoption_leave(database, tmp_path):
    from test_r1_folha_leave_codes import prepared, refused, review, xml_for

    _, profile, row = prepared(database, tmp_path, dict(ADOPTION, days=180, extension="ec"))
    got = xml_for(database, review(profile, row, "20", last_day="2026-06-09",
                                   return_evidence="fim-beneficio"))
    assert (got["dtIniAfast"], got["codMotAfast"], got["dtTermAfast"]) == (
        "2026-02-10", "20", "2026-06-09",
    )
    ext = xml_for(database, review(profile, row, "18", last_day="2026-08-08",
                                   return_evidence="retorno"))
    assert (ext["dtIniAfast"], ext["codMotAfast"]) == ("2026-06-10", "18")
    for wrong in ("17", "46", "48"):
        refused(database, review(profile, row, wrong))


def test_reinstatement_shows_the_official_guidance_without_applying_it():
    s = pe.reintegration(pe.Reintegration.model_validate(REINSTATEMENT))
    assert "item 4.1" in s.info["S-2299 revertido"]
    assert "codIncFGTS 11" in s.info["Descontos em salários posteriores"]
    assert "4.1.1.3.3" in s.info["Novo desligamento"]
    assert s.credits == {} and s.debits == {}
