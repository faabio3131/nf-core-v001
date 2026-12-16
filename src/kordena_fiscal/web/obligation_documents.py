"""Non-payable statements rendered only from validated server projections."""

import json
from io import BytesIO
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from kordena_fiscal.web.payroll_documents import brl


def _document(title: str, subject: str, reference: str, lines: dict[str, int]) -> bytes:
    pdf = FPDF()
    pdf.set_margins(18, 20, 18)
    pdf.add_page()

    def line(label: str, size: int = 11, bold: bool = False) -> None:
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.multi_cell(0, 8, label, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_text_color(19, 54, 105)
    line("NFCore    /    Folha    /    Homologação", 11, True)
    pdf.ln(5)
    line(title, 17, True)
    line(subject)
    pdf.ln(4)
    pdf.set_text_color(130, 53, 12)
    line("CONTROLE INTERNO   |   SEM VALOR FISCAL OU PARA PAGAMENTO", 10, True)
    pdf.ln(7)
    height = 7 if len(lines) > 12 else 10
    for i, (name, value) in enumerate(lines.items()):
        pdf.set_fill_color(235, 243, 251) if i % 2 == 0 else pdf.set_fill_color(247, 250, 253)
        pdf.set_text_color(17, 42, 76)
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(116, height, "  " + name, fill=True)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(
            0, height, brl(value) + "  ", align="R", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT
        )
    pdf.ln(10)
    line("Referência SHA-256", 9, True)
    line(reference, 9)
    line("Dados do recorte de folha. Confira as fontes oficiais antes de qualquer declaração.", 9)
    return bytes(pdf.output())


def render(row: dict[str, Any], operation: str) -> tuple[bytes, str, str]:
    subject = "CNPJ " + row["cnpj"]
    if operation == "payslips":
        period = row["competence"][:7]
        archive = BytesIO()
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as batch:
            for index, (worker, values) in enumerate(sorted(row["workers"].items()), 1):
                labels = {
                    "fixed": "Salário fixo antes das faltas",
                    "hourly": "Horas regulares",
                    "commission": "Comissões",
                    "overtime": "Horas extras",
                    "night": "Adicional noturno",
                    "night_overtime_premium": "Adicional noturno em extras",
                    "risk": "Adicional de risco",
                    "additional": "Outros adicionais",
                    "dsr": "Repouso remunerado",
                    "absence": "Faltas (desconto no bruto)",
                }
                parts = row["components"][worker]
                pdf = _document(
                    "Holerite mensal - folha ordinária",
                    f"{subject}   /   {period} / Revisão {row['revision']} / Trabalhador {worker}",
                    row["source"],
                    {
                        **{label: parts[key] for key, label in labels.items() if parts[key]},
                        "Remuneração bruta": values["gross"],
                        "INSS": values["inss"],
                        "IRRF": values["irrf"],
                        **(
                            {
                                "Vale-transporte": values["vt"],
                                "Vale-refeição": values["vr"],
                                "Vale-alimentação": values["va"],
                            }
                            if "vt" in values
                            else {}
                        ),
                        "Líquido da folha ordinária": values["net"],
                        "FGTS (informativo)": parts["fgts"],
                    },
                )
                batch.writestr(f"holerite-{index:04d}.pdf", pdf)
        return archive.getvalue(), "application/zip", f"holerites-{period}.zip"
    if operation == "income":
        return (
            _document(
                "Informe de rendimentos",
                subject + "   /   Ano " + str(row["year"]) + "   /   Trabalhador " + row["worker"],
                row["source"],
                {
                    "Rendimentos tributáveis": row["taxable"],
                    "Previdência oficial": row["inss"],
                    "IRRF": row["irrf"],
                    "Rendimentos isentos identificados": row["exempt"],
                    "13º salário líquido": row["bonus_net"],
                    "IRRF sobre o 13º": row["bonus_irrf"],
                },
            ),
            "application/pdf",
            "informe-interno.pdf",
        )
    subject += "   /   " + row["competence"][:7] + "   /   Revisão " + str(row["revision"])
    stamp = row["digest"]
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr(
            "dctfweb.pdf",
            _document(
                "DCTFWeb parcial - débitos",
                subject,
                stamp,
                {
                    "Previdenciário": row["darf"]["previdenciario"],
                    "IRRF": row["darf"]["irrf"],
                    "Total do recorte": row["dctfweb"],
                },
            ),
        )
        for k, title in [("previdenciario", "Previdenciário"), ("irrf", "IRRF")]:
            extra = row["reinf"]["inss" if k == "previdenciario" else "irrf"]
            total = row["darf"][k]
            z.writestr(
                "darf-" + k + ".pdf",
                _document(
                    "DARF interno - " + title,
                    subject,
                    stamp,
                    {"Folha": total - extra, "EFD-Reinf": extra, "Total": total},
                ),
            )
        z.writestr(
            "fgts-digital.pdf",
            _document(
                "FGTS Digital",
                subject,
                stamp,
                {
                    "Depósitos": row["payroll"]["fgts"],
                    "Multa": row["payroll"]["fgts_fine"],
                    "Total": row["fgts_digital"]["cents"],
                },
            ),
        )
        z.writestr(
            "fgts-pix-sandbox.json",
            json.dumps(
                {**row["fgts_digital"], "digest": stamp, "payment_authorized": False},
                sort_keys=True,
            ),
        )
    return buf.getvalue(), "application/zip", "guias-internas.zip"
