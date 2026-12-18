"""R1-FOLHA-023: accounting entries of a closed monthly payroll.

Turns the totals of a closed ``nfcore.payroll`` result into balanced double
entries for the existing ERP-16 exporter (``integrations.accounting_export``).
The account codes come from a chart reviewed by the accountant; nothing here
invents an account, posts to a ledger or transmits a file. Release of the file
still goes through ``AccountingExport.review`` with its own evidence.

Groups (each balanced, one side per account inside a group):

- ``FOLHA``: D remuneração / C líquido a pagar, INSS retido, IRRF retido,
  pensão, consignado, contribuição assistencial e coparticipação de benefícios.
- ``SALFAM``: salário-família pago ao empregado e compensado no INSS a recolher.
- ``ENCARGOS``: D encargos patronais / C INSS patronal a recolher.
- ``FGTS``: D despesa de FGTS / C FGTS a recolher.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Self

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.integrations.accounting_export import Entry, validate

Account = Annotated[str, Field(pattern=r"^[0-9][0-9.-]{0,31}$")]


class PayrollChart(ContractModel):
    review: Ref
    remuneration: Account
    employer_expense: Account
    fgts_expense: Account
    net_payable: Account
    inss_payable: Account
    irrf_payable: Account
    fgts_payable: Account
    alimony_payable: Account
    consigned_payable: Account
    union_payable: Account
    benefits_recovery: Account

    @model_validator(mode="after")
    def _distinct(self) -> Self:
        codes = [v for k, v in self.model_dump().items() if k != "review"]
        if len(set(codes)) != len(codes):
            raise ValueError("each payroll account needs its own code")
        return self


def payroll_entries(totals: dict[str, int], chart: PayrollChart, day: date) -> tuple[Entry, ...]:
    """Balanced entries for one competence; zero amounts are left out."""
    label = day.strftime("%Y-%m")
    family = totals.get("family_allowance", 0)
    credits = [
        (chart.net_payable, totals["net"] - family, "liquido a pagar"),
        (chart.inss_payable, totals["inss"], "INSS retido"),
        (chart.irrf_payable, totals["irrf"], "IRRF retido"),
        (chart.alimony_payable, totals.get("alimony", 0), "pensao alimenticia"),
        (chart.consigned_payable, totals.get("consigned", 0), "consignado"),
        (chart.union_payable, totals.get("union_due", 0), "contribuicao assistencial"),
        (chart.benefits_recovery, totals.get("benefits", 0), "coparticipacao de beneficios"),
    ]
    if sum(value for _, value, _ in credits) != totals["gross"]:
        raise ValueError("payroll totals do not reconcile with the gross pay")
    rows: list[tuple[str, str, str, int, str]] = [
        ("FOLHA", chart.remuneration, "D", totals["gross"], "remuneracao"),
        *(("FOLHA", account, "C", value, memo) for account, value, memo in credits),
        ("SALFAM", chart.inss_payable, "D", family, "salario-familia compensado"),
        ("SALFAM", chart.net_payable, "C", family, "salario-familia a pagar"),
        ("ENCARGOS", chart.employer_expense, "D", totals["employer"], "encargos patronais"),
        ("ENCARGOS", chart.inss_payable, "C", totals["employer"], "INSS patronal"),
        ("FGTS", chart.fgts_expense, "D", totals["fgts"], "FGTS do mes"),
        ("FGTS", chart.fgts_payable, "C", totals["fgts"], "FGTS a recolher"),
    ]
    entries = tuple(
        Entry(group, day.isoformat(), account, side, value, f"Folha {label} {memo}")
        for group, account, side, value, memo in rows
        if value
    )
    validate(entries, day.replace(day=1))
    return entries
