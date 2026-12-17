"""R1-FOLHA-032: IRRF do abono pecuniário e do terço sobre o abono (resolvido por norma).

Fundamento oficial: Solução de Consulta Cosit nº 209, de 16/12/2021 (DOU 29/12/2021),
vinculante na RFB desde a publicação (IN RFB 2.058/2021, art. 33, I):
- o abono pecuniário de férias tem o IR afastado (AD PGFN 6/2006; IN RFB 936/2009);
- o adicional de férias (1/3) sobre o abono pago durante o contrato é tributado.
O motor (tax/payroll_events.vacation) já segue isso: o teste fixa o comportamento.
Valores à mão: salário R$ 12.000,00; 20 dias de férias e 10 vendidos.
"""

from datetime import date

from test_t25_events import V, result

from kordena_fiscal.tax.monthly_payroll import Person, withholding
from kordena_fiscal.tax.payroll_parameters import select


def test_abono_is_exempt_and_its_third_is_taxed():
    pay = result(dict(V, days=20, sell=10, agreement="request"), salary=1200000)
    credits = pay["credits"]
    # 20/30 x 12.000 = 8.000,00; 1/3 = 2.666,67; abono 10/30 = 4.000,00; 1/3 = 1.333,33.
    assert credits["Férias"] == 800000 and credits["Terço de férias"] == 266667
    assert credits["Abono pecuniário"] == 400000 and credits["Terço sobre abono"] == 133333
    inss = pay["deductions"]["INSS provisório"]
    person = Person(worker="W", revision=1, prior_social_base=0, dependents=0)
    p = select(date(2026, 3, 2))
    taxed = withholding(1066667 + 133333, inss, person, p)["irrf"]
    exempt_third = withholding(1066667, inss, person, p)["irrf"]
    with_abono = withholding(1066667 + 400000 + 133333, inss, person, p)["irrf"]
    assert pay["deductions"]["IRRF férias"] == taxed
    # A base distingue as três leituras (o teste perderia força se coincidissem).
    assert len({taxed, exempt_third, with_abono}) == 3
