"""R1-FOLHA-041: S-1200 de pró-labore (722/723) e de autônomo por RPA (701).

Tabela 01 e Tabela 03 conferidas no Anexo I dos leiautes S-1.3 (Tabelas, cons. até
NT 08/2026): 701 autônomo em geral, 722 diretor não empregado sem FGTS, 723
empresário/sócio; naturezas 3501 (serviços de contribuinte individual), 3506
(pró-labore de diretor não empregado) e 3508 (pró-labore de sócio). Sem S-2300, o
S-1200 leva {infoComplem}, {infoComplCont} e nenhuma {matricula} (regras do XSD).
Valores à mão: pró-labore R$ 2.000,00, INSS retido 11% = R$ 220,00. Dados sintéticos.
"""

import pytest
from test_r1_folha_esocial_dp import earnings, portal, project, schema_ok, text
from test_t23_department import ITEM, LINK, WORKER
from test_t23_department import database as db_fixture

from kordena_fiscal.application.payroll import Conflict

database = db_fixture
INSS = dict(ITEM, code="D", nature="9201", name="INSS teste")
EXTRA = dict(birth="1980-05-10", cbo="121005", no_ret_registration=True, inss_rubric="D")


def prepared(database, tmp_path, kind, nature):
    return portal(
        database, tmp_path, WORKER, dict(LINK, kind=kind), dict(ITEM, nature=nature), INSS
    )


@pytest.mark.parametrize(
    "kind,category,nature",
    [("pro_labore", "722", "3506"), ("pro_labore", "723", "3508"), ("rpa", "701", "3501")],
)
def test_s1200_for_contribuinte_individual(database, tmp_path, kind, category, nature):
    c = prepared(database, tmp_path, kind, nature)
    req = earnings(c, category=category, **EXTRA)
    xml = project(database, req)
    assert text(xml, "codCateg") == [category]
    assert text(xml, "nmTrab") == ["Nome sintético"]
    assert text(xml, "dtNascto") == ["1980-05-10"]
    assert text(xml, "codCBO") == ["121005"]
    assert text(xml, "matricula") == [] and text(xml, "grauExp") == []
    # Pró-labore R$ 2.000,00 e INSS 11% retido R$ 220,00 (teto não alcançado).
    assert text(xml, "vrRubr") == ["2000.00", "220.00"]
    other = {"722": "723", "723": "701", "701": "722"}[category]
    for bad in (
        dict(category="101"),
        dict(category=other),
        dict(birth=None),
        dict(cbo=None),
        dict(no_ret_registration=None),
        dict(exposure=1),
        dict(birth="2026-01-01"),
        dict(basis="retroactive"),
        dict(worked_days=[3]),
    ):
        with pytest.raises(Conflict):
            project(database, req | bad)
    schema_ok(c, req)


def test_rubric_nature_must_match_table_03(database, tmp_path):
    c = prepared(database, tmp_path, "pro_labore", "1000")
    req = earnings(c, category="723", **EXTRA)
    with pytest.raises(Conflict, match="ESOCIAL_PAYROLL_REVIEW_REQUIRED"):
        project(database, req)


def test_employee_categories_never_take_the_individual_fields(database, tmp_path):
    c = prepared(database, tmp_path, "clt", "1000")
    req = earnings(c, category="101", exposure=1, inss_rubric="D")
    assert text(project(database, req), "matricula") == ["C"]
    for bad in (dict(birth="1980-05-10"), dict(cbo="121005"), dict(category="723")):
        with pytest.raises(Conflict):
            project(database, req | bad)
