"""R1-FOLHA-052: {pensAlim} no S-2299 do celetista.

Fonte: XSD oficial eSocial S-1.3 (evtDeslig, infoDeslig/pensAlim, percAliment, vrAlim):
"Preenchimento obrigatório e exclusivo se o vínculo for celetista (tpRegTrab=1)".
Valores 0 (não há), 1 (percentual), 2 (valor), 3 (ambos). O revisor declara a pensão;
o sistema nunca presume. Dados sintéticos.
"""

import pytest
from test_r1_folha_esocial_dp import CPF, identity, portal, project, schema_ok, text
from test_t23_department import LINK, WORKER
from test_t23_department import database as db_fixture
from test_t25_events import TERM, call, issue
from test_t28_portal import URL
from test_t28_reviewed_events import body

from kordena_fiscal.application.esocial_payroll import Exit

database = db_fixture

BASE = dict(event="S-2299", reason="02", profile_sha256="0" * 64, review="r", approved=True,
            event_key="k", receipt_sha256="0" * 64, cpf=CPF, contract_revision=1,
            worker_revision=1)


def exit_request(database, tmp_path):
    c = portal(database, tmp_path, WORKER, LINK)
    assert call(c, issue(TERM, key="exit")).status_code == 200
    view = c.get(URL).json()
    (src,) = [s for s in view["personnel_sources"] if s["event_key"] == "exit"]
    return c, body(view["profile_sha256"], "S-2299", **identity(src), reason="02")


@pytest.mark.parametrize(
    ("declared", "pens", "perc", "valor"),
    [
        (dict(alimony="0"), ["0"], [], []),
        (dict(alimony="1", alimony_percent=1250), ["1"], ["12.50"], []),
        (dict(alimony="2", alimony_amount=45678), ["2"], [], ["456.78"]),
        (dict(alimony="3", alimony_percent=3000, alimony_amount=10005), ["3"], ["30.00"],
         ["100.05"]),
    ],
)
def test_s2299_celetista_declares_pensao_alimenticia(
    database, tmp_path, declared, pens, perc, valor
):
    c, req = exit_request(database, tmp_path)
    req |= declared
    xml = project(database, req)
    assert text(xml, "pensAlim") == pens
    assert text(xml, "percAliment") == perc
    assert text(xml, "vrAlim") == valor
    schema_ok(c, req)  # XSD oficial S-1.3 quando o pacote está configurado


def test_s2299_pensao_must_be_declared_never_presumed():
    with pytest.raises(ValueError):
        Exit.model_validate(BASE)


@pytest.mark.parametrize(
    "bad",
    [
        dict(alimony="1"),  # percentual exigido
        dict(alimony="2"),  # valor exigido
        dict(alimony="3", alimony_percent=1000),  # ambos exigidos
        dict(alimony="0", alimony_percent=1000),  # 0 não admite percentual
        dict(alimony="0", alimony_amount=100),  # 0 não admite valor
        dict(alimony="2", alimony_amount=100, alimony_percent=500),  # 2 só valor
        dict(alimony="1", alimony_percent=0),  # TS_percentual_positivo
        dict(alimony="1", alimony_percent=10001),
        dict(alimony="1", alimony_percent="12.50"),  # inteiro em centésimos
        dict(alimony="2", alimony_amount=0),
        dict(alimony="4"),
    ],
)
def test_s2299_pensao_follows_the_xsd_rules(bad):
    with pytest.raises(ValueError):
        Exit.model_validate(BASE | bad)


def test_s2299_pensao_accepts_the_xsd_limits():
    ok = Exit.model_validate(BASE | dict(alimony="1", alimony_percent=10000))
    assert ok.alimony_percent == 10000
