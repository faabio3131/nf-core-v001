"""Render unsigned payroll documents from server-side facts, never browser totals."""

from io import BytesIO
from typing import Any
from zipfile import ZipFile

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from kordena_fiscal.application.payroll_events import Batch, Identification

TITLES = {
    "individual": "Recibo de férias individuais",
    "collective": "Recibo de férias coletivas",
    "first": "Recibo de 13º salário - primeira parcela",
    "second": "Recibo de 13º salário - segunda parcela",
    "illness": "Termo de afastamento por incapacidade",
    "accident": "Termo de afastamento acidentário",
    "maternity": "Termo de licença-maternidade",
    "miscarriage": "Termo de repouso por aborto não criminoso",
    "paternity": "Termo de licença-paternidade",
    "unpaid": "Termo de licença não remunerada",
    "adoption": "Termo de licença-maternidade por adoção ou guarda judicial",
    "paternity_inss": "Termo de licença-paternidade - benefício pago pela Previdência",
    "paternity_equivalent": "Termo de licença-paternidade equiparada à licença-maternidade",
    "reinstatement": "Termo de reintegração",
    "intermittent_termination": "TRCT - Contrato intermitente",
    "convocation": "Recibo de período de convocação - intermitente",
    "recess": "Comunicado de recesso de estágio",
    "intermittent_vacation": "Aviso de férias - intermitente",
    "dismissal": "TRCT - Dispensa sem justa causa",
    "cause": "TRCT - Justa causa",
    "resignation": "TRCT - Pedido de demissão",
    "agreement": "TRCT - Acordo",
    "expiry": "TRCT - Término do contrato a prazo",
    "apprentice_performance": "TRCT - Aprendizagem: desempenho insuficiente (CLT art. 433, I)",
    "apprentice_school": "TRCT - Aprendizagem: ausência à escola (CLT art. 433, III)",
    "cession": "Termo de cessão do empregado",
    "pregnancy": "Registro de confirmação da gravidez (estabilidade)",
    "accident_allowance": "Registro de auxílio-acidente (pago pelo INSS)",
    "cession_end": "Termo de encerramento da cessão",
}


def brl(cents: int) -> str:
    return "R$ " + format(cents // 100, ",").replace(",", ".") + f",{cents % 100:02d}"


def render(row: dict[str, Any], person: Identification) -> bytes:
    pdf = FPDF()
    pdf.core_fonts_encoding = "cp1252"
    pdf.set_margins(14, 13, 14)
    pdf.set_auto_page_break(True, margin=16)
    pdf.add_page()

    def line(text: str, bold: bool = False) -> None:
        text.encode("cp1252")  # Reject unrepresentable data before FPDF wraps the error.
        pdf.set_font("Helvetica", "B" if bold else "", 9)
        pdf.set_text_color(18, 50, 90)
        pdf.multi_cell(0, 4.6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def section(title: str) -> None:
        pdf.set_fill_color(17, 48, 85)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 7, "  " + title, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    facts = row["facts"]
    event = facts["event"]
    result = row["result"]
    title = TITLES[event["kind"]]
    pdf.set_title(title)
    section("NFCore   /   " + title)
    line("Documento para conferência e assinatura   |   Homologação interna   |   " + row["key"])
    line(f"Empregador: {person.employer}   |   CNPJ: {person.cnpj}", True)
    line(f"Endereço: {person.address}   |   CNAE: {person.cnae}")
    line(f"Trabalhador: {row['name']}   |   CPF: {person.cpf}", True)
    line(f"Endereço: {person.employee_address}")
    line(f"CTPS: {person.ctps}   |   PIS: {person.pis}   |   Nascimento: {person.birth}")
    line(f"Filiação: {person.mother}")
    line(
        f"Contrato: {facts['contract']}   |   Admissão: {row['admission']}"
        f"   |   Data do evento: {event['start']}"
    )
    line(f"Salário: {brl(facts['salary'])}   |   Média variável: {brl(facts['variable_average'])}")
    for name, value in result["details"].items():
        line(name + ": " + (brl(value) if name == "Base rescisória FGTS" else str(value)))
    for key, label in (("credits", "Verbas"), ("deductions", "Deduções")):
        section(label)
        for name, cents in result[key].items():
            line(f"{name}: {brl(cents)}")
    if pdf.will_page_break(81):
        pdf.add_page()
    section("Resumo financeiro")
    line(
        f"Bruto: {brl(result['gross'])}     Descontos: {brl(result['withheld'])}"
        f"     Líquido: {brl(result['net'])}",
        True,
    )
    line(f"FGTS: {brl(result['fgts'])}    Multa FGTS: {brl(result['fgts_fine'])} (fora do líquido)")
    line("Identificador de conferência: " + row["digest"])
    line(
        "A assinatura registra ciência dos valores. A quitação depende do comprovante de pagamento."
    )
    line("Este documento não confirma transmissão, concessão de benefício ou depósito.")
    line(f"{person.location}, ______ / ______ / __________")
    pdf.ln(10)
    line("______________________________________       ______________________________________")
    line("Empregador ou representante                              Trabalhador ou representante")
    return bytes(pdf.output())


def documents(batch: Batch, rows: list[dict[str, Any]]) -> tuple[bytes, str, str]:
    if len(rows) == 1:
        return render(rows[0], batch.events[0].identity), "application/pdf", "evento.pdf"
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for i, (item, row) in enumerate(zip(batch.events, rows, strict=True)):
            archive.writestr(f"recibo-{i + 1:03}.pdf", render(row, item.identity))
    return data.getvalue(), "application/zip", "ferias-coletivas.zip"
