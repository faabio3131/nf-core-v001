"""R1-FOLHA-049: S-2299 do trabalhador intermitente (categoria 111).

Fontes conferidas nos documentos enviados pelo Fábio em 18/12/2026: MOS S-1.3
(consolidado até a NO 13/2026), S-2299 itens 13.1 (um {dia} por dia trabalhado no
mês do desligamento) e 22 (motivo 31 vedado desde 18/09/2024); XSD S-1.3 evtDeslig
({infoInterm} obrigatório para 111, até 31 ocorrências; {hrsTrab} só para classTrib
22); Tabelas S-1.3 cons. NT 08/2026, Tabela 19 (código 35 encerrado em 30/06/2018).

A média do art. 37 da Portaria MTP 671/2021 continua sem política revisada
(R1-FOLHA-034): a política v1 abaixo é sintética e existe só neste teste.
Dados sintéticos.
"""

import pytest
from test_r1_folha_closure_033_048 import END, POLICY
from test_r1_folha_esocial_dp import CPF, identity, portal, project, schema_ok, text
from test_r1_folha_intermittent import CALL
from test_t23_department import LINK, WORKER
from test_t23_department import database as db_fixture
from test_t25_events import TERM, call, issue
from test_t28_portal import URL
from test_t28_reviewed_events import body

from kordena_fiscal.application.esocial_payroll import Exit
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.tax import payroll_events as pe

database = db_fixture
INTERMITTENT_LINK = dict(LINK, kind="intermittent", start="2025-06-02")
AUGUST = dict(CALL, start="2026-08-10", end="2026-08-14")


def ended(database, tmp_path, monkeypatch, end=END, calls=(("may", CALL), ("aug", AUGUST))):
    monkeypatch.setitem(pe.INTERMITTENT_AVERAGE_POLICIES, "v1", POLICY)
    c = portal(database, tmp_path, WORKER, INTERMITTENT_LINK)
    for key, event in calls:
        assert call(c, issue(event, key=key)).status_code == 200
    r = call(c, issue(end, key="exit"))
    assert r.status_code == 200, r.text
    view = c.get(URL).json()
    (src,) = [s for s in view["category_sources"] if s["event_key"] == "exit"]
    assert "cpf" not in src
    return c, body(view["profile_sha256"], "S-2299", **identity(src), reason="02",
                   alimony="0", worked_days=[10, 11, 14])


def test_s2299_intermittent_lists_the_days_of_the_termination_month(
    database, tmp_path, monkeypatch
):
    c, req = ended(database, tmp_path, monkeypatch)
    xml = project(database, req)
    assert text(xml, "mtvDeslig") == ["02"] and text(xml, "dtDeslig") == ["2026-08-31"]
    assert text(xml, "dia") == ["10", "11", "14"]
    assert not text(xml, "hrsTrab")  # só para classTrib 22 (S-1000)
    # Política sintética com aviso de 30 dias: 31/08 + 30 dias = 30/09.
    assert text(xml, "indPagtoAPI") == ["S"] and text(xml, "dtProjFimAPI") == ["2026-09-30"]
    for bad in (
        dict(worked_days=None),  # {infoInterm} é obrigatório para 111
        dict(worked_days=[15]),  # dia sem convocação registrada
        dict(worked_days=[10, 10]),
        dict(worked_days=[0, 10]),
        dict(reason="07"),  # o motivo segue o recibo T25 (dispensa = 02)
        dict(cpf="11144477735"),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)  # XSD oficial S-1.3 quando o pacote está configurado


def test_s2299_intermittent_without_work_in_the_month(database, tmp_path, monkeypatch):
    c, req = ended(
        database, tmp_path, monkeypatch, END | dict(start="2026-08-07"), (("may", CALL),)
    )
    zero = req | dict(worked_days=[0])
    assert text(project(database, zero), "dia") == ["0"]
    with pytest.raises(Conflict):  # dias depois do desligamento
        project(database, req | dict(worked_days=[10]))
    schema_ok(c, zero)


def test_s2299_intermittent_stays_blocked_without_the_reviewed_policy(
    database, tmp_path, monkeypatch
):
    c, req = ended(database, tmp_path, monkeypatch)
    # A política sai do registro governado: o S-2299 volta a ser recusado.
    monkeypatch.delitem(pe.INTERMITTENT_AVERAGE_POLICIES, "v1")
    with pytest.raises(Conflict, match="INTERMITTENT_AVERAGE_POLICY"):
        project(database, req)


def test_notice_length_comes_from_the_reviewed_policy(monkeypatch):
    from test_r1_folha_closure_033_048 import convocations
    from test_r1_folha_intermittent import INTERMITTENT
    from test_t25_events import result

    unset = POLICY.model_copy(update=dict(notice_length=None))
    monkeypatch.setitem(pe.INTERMITTENT_AVERAGE_POLICIES, "v1", unset)
    with pytest.raises(ValueError):  # a política não fixa a duração do aviso
        result(END, contract=INTERMITTENT, prior=convocations())
    # Sem aviso indenizado a duração não importa.
    r = result(END | dict(reason="resignation", notice="worked"), contract=INTERMITTENT,
               prior=convocations())
    assert "Projeção" not in r["details"]
    # Aviso proporcional (Lei 12.506/2011) no contrato sintético de 01/2024: 2 anos = 36 dias.
    longer = POLICY.model_copy(update=dict(notice_length="proportional_12506"))
    monkeypatch.setitem(pe.INTERMITTENT_AVERAGE_POLICIES, "v1", longer)
    r = result(END, contract=INTERMITTENT, prior=convocations())
    # Média 1.000,00 (duas convocações em dois meses) x 36/30 = 1.200,00.
    assert r["credits"]["Aviso prévio indenizado (média do art. 37)"] == 120000
    assert (r["details"]["Dias projetados"], r["details"]["Projeção"]) == (36, "2026-10-06")


def test_reasons_follow_table_19():
    # 35 (extinção do intermitente) terminou em 30/06/2018; 31 terminou em 17/09/2024.
    for retired in ("35", "31"):
        with pytest.raises(ValueError):
            Exit.model_validate(
                dict(event="S-2299", reason=retired, alimony="0", profile_sha256="0" * 64,
                     review="r",
                     approved=True, event_key="k", receipt_sha256="0" * 64, cpf=CPF,
                     contract_revision=1, worker_revision=1)
            )


def test_clt_exit_refuses_intermittent_days(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    assert call(c, issue(TERM, key="exit")).status_code == 200
    view = c.get(URL).json()
    (src,) = [s for s in view["personnel_sources"] if s["event_key"] == "exit"]
    req = body(view["profile_sha256"], "S-2299", **identity(src), reason="02", alimony="0")
    assert text(project(database, req), "mtvDeslig") == ["02"]
    assert not text(project(database, req), "dia")
    with pytest.raises(Conflict):
        project(database, req | dict(worked_days=[3]))
