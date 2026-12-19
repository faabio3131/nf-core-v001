"""Consulta interna a tabelas RTC originais, sem autorizar escrita ou emissão."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from functools import lru_cache
from importlib import import_module
from io import BytesIO
from pathlib import Path
from types import MappingProxyType

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_official_artifacts import require_artifact_verified

_DIRECTORY = Path(__file__).parent / "official" / "rtc_tables"
_PINS = {
    ("cCredPres", "1.70"): (
        "IT 2025.002 v.1.70 - cCredPres.xlsx", "tabela_ccredpres_nfe",
        {"cCredPres": ("cCredPres", 2, 13), "Planilha2": ("cCredPres", 2, 13)},
    ),
    ("cClassTrib", "1.71"): (
        "Tabela IT 2025.002 v.1.71 - cClassTrib.xlsx", "tabela_cclasstrib_ibs_cbs",
        {"cClass 2026-09-01": ("cClassTrib", 6, 173), "CST 2026-09-01": ("CST-IBS/CBS", 3, 18)},
    ),
    ("ISClass", "1.00"): (
        "IT 2026_004-v.1.00-Tabela_cClassTribIS.xlsx", "tabela_cclasstribis_nfe",
        {"cClassIS": ("cClassTribIS", 6, 39), "CSTIS": ("CST-IS", 3, 5)},
    ),
    ("NCMIS", "1.00"): (
        "IT 2026_004-v.1.00-Tabela_NCMIS.xlsx", "tabela_ncmis_nfe",
        {"NCM × EXTIPI": ("NCM", 8, 149)},
    ),
}
_DOC_COLUMNS = {"NFe": "indNFe", "NFCe": "indNFCe", "CTe": "indCTe", "NFSe": "indNFSe"}
_MODES = {"documento": "Apropria via NF?", "evento": "Apropria via evento?"}
Row = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class OfficialRtcTable:
    version: str
    source_url: str
    sha256: str
    sheets: Mapping[str, Mapping[str, Row]]


def _code(value: object, width: int) -> str:
    if type(value) is int:
        value = str(value).zfill(width)
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9]{{{width}}}", value):
        raise FiscalValidationError("código fiscal inválido na tabela RTC")
    return value


def _cell_date(value: object) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime) and value.time() == time():
        return value.date()
    raise FiscalValidationError("vigência RTC inválida na fonte")


def _require_period(start: object, end: object, operation_date: date) -> None:
    first, last = _cell_date(start), _cell_date(end)
    if (
        type(operation_date) is not date
        or first is None
        or operation_date < first
        or (last is not None and operation_date > last)
    ):
        raise FiscalValidationError("operação fora da vigência comprovada na tabela RTC")


@lru_cache(maxsize=len(_PINS))
def load_official_rtc_table(table: str, version: str) -> OfficialRtcTable:
    """Importa a versão exata; não recua para outra versão nem usa conteúdo do usuário."""
    spec = _PINS.get((table, version))
    if spec is None:
        raise FiscalValidationError("versão oficial RTC não disponível no acervo")
    filename, artifact_id, sheets = spec
    artifact = require_artifact_verified(artifact_id)
    data = (_DIRECTORY / filename).read_bytes()
    artifact.verify_bytes(data)
    # Instalação offline de revisão usa o extra web/dev já adotado pelo projeto.
    workbook = import_module("openpyxl").load_workbook(
        BytesIO(data), read_only=True, data_only=True,
    )
    result: dict[str, Mapping[str, Row]] = {}
    try:
        for sheet, (key_column, width, expected) in sheets.items():
            raw = iter(workbook[sheet].values)
            header = tuple(next(raw))
            columns = [name for name in header if isinstance(name, str)]
            header_size = len(columns)
            if list(header[:header_size]) != columns or len(set(columns)) != header_size:
                raise FiscalValidationError("cabeçalho inválido na tabela oficial RTC")
            key_idx = columns.index(key_column)
            entries: dict[str, Row] = {}
            for row in raw:
                value = row[key_idx]
                # A planilha CST tem legenda abaixo dos registros, sem código na primeira coluna.
                if value is None:
                    continue
                code = _code(value, width)
                if table == "NCMIS":
                    exception = row[columns.index("EXTIPI")]
                    if exception is not None:
                        code += ":" + _code(exception, 2)
                if code in entries:
                    raise FiscalValidationError("código duplicado na tabela oficial RTC")
                entries[code] = MappingProxyType(dict(zip(columns, row, strict=False)))
            if len(entries) != expected:
                raise FiscalValidationError("contagem divergente na tabela oficial RTC")
            result[sheet] = MappingProxyType(entries)
        if table == "cCredPres" and result["cCredPres"].keys() != result["Planilha2"].keys():
            raise FiscalValidationError("anexo de cálculo não corresponde aos códigos de crédito")
        if table == "cClassTrib":
            for code, row in result["cClass 2026-09-01"].items():
                cst = _code(row["CST-IBS/CBS"], 3)
                if cst not in result["CST 2026-09-01"] or not code.startswith(cst):
                    raise FiscalValidationError("CST incompatível na tabela cClassTrib")
        if table == "ISClass":
            for code, row in result["cClassIS"].items():
                cst = _code(row["CST-IS"], 3)
                if cst not in result["CSTIS"] or not code.startswith(cst):
                    raise FiscalValidationError("CST incompatível na tabela cClassTribIS")
        assert artifact.sha256 is not None
        return OfficialRtcTable(version, artifact.source_url, artifact.sha256,
                                MappingProxyType(result))
    finally:
        workbook.close()


def check_presumed_credit_metadata(
    *, code: str, version: str, tax: str, document: str, appropriation: str,
    operation_date: date, deduct: bool = False,
) -> Row:
    """Checa a linha oficial; não atesta pagamento, alíquota nem direito ao crédito."""
    table = load_official_rtc_table("cCredPres", version)
    row = table.sheets["cCredPres"].get(code)
    if row is None:
        raise FiscalValidationError("cCredPres inexistente na versão informada")
    if tax not in {"CBS", "IBS"} or row[f"ind_g{tax}CredPres"] != 1:
        raise FiscalValidationError("tributo incompatível com cCredPres")
    if document not in _DOC_COLUMNS or row[_DOC_COLUMNS[document]] != 1:
        raise FiscalValidationError("documento incompatível com cCredPres")
    if appropriation not in _MODES or row[_MODES[appropriation]] != 1:
        raise FiscalValidationError("modalidade de apropriação incompatível com cCredPres")
    if type(deduct) is not bool or (deduct and row["indDeduzCredPres"] != 1):
        raise FiscalValidationError("dedução não autorizada pela tabela cCredPres")
    _require_period(row[f"dIniVig{tax}"], row[f"dFimVig{tax}"], operation_date)
    return row


def check_classification_metadata(
    *, cst: str, classification: str, version: str, operation_date: date, document: str,
) -> Row:
    """Confere CST/cClassTrib e aplicabilidade; não seleciona a classificação da operação."""
    table = load_official_rtc_table("cClassTrib", version)
    row = table.sheets["cClass 2026-09-01"].get(classification)
    if row is None or _code(row["CST-IBS/CBS"], 3) != cst:
        raise FiscalValidationError("CST incompatível com cClassTrib")
    if document not in _DOC_COLUMNS or row[_DOC_COLUMNS[document]] != 1:
        raise FiscalValidationError("documento incompatível com cClassTrib")
    _require_period(row["dIniVig"], row["dFimVig"], operation_date)
    return row
