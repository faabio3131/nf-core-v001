"""Consulta documental e validação interna cBenef × CST ICMS × vigência por UF.

O índice histórico de presença continua distinto da validação por planilha.
Compatibilidade de tabela não reconhece um benefício nem autoriza a emissão.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from importlib import import_module
from io import BytesIO
from pathlib import Path
from types import MappingProxyType

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_official_artifacts import require_artifact_verified

_OFFICIAL_DIR = Path(__file__).resolve().parent / "official"

_UF_CATALOG_FILES: dict[str, tuple[str, Path, str]] = {
    "GO": (
        "sefaz_go_in_1518_2022_cbenef", _OFFICIAL_DIR / "cbenef_go_in1518_2022.json",
        "c485a6510edc5e8a42cd95eecbdda62ca7d331230c30f5f16f8b3efd923ff31c",
    ),
    "RJ": (
        "sefaz_rj_cbenef_20261204", _OFFICIAL_DIR / "cbenef_rj_20261204.json",
        "92abd3e4c5b37e2b57008472442c4b813014dcd618d8396aaab049b5c0b17763",
    ),
}


def _load_uf_index(uf: str) -> tuple[str, frozenset[str], Mapping[str, str]]:
    if not isinstance(uf, str):
        raise FiscalValidationError("UF invalida para consulta cBenef")
    uf_norm = uf.strip().upper()
    spec = _UF_CATALOG_FILES.get(uf_norm)
    if spec is None:
        raise FiscalValidationError(
            f"tabela oficial cBenef nao carregada ou nao verificada para UF={uf_norm} (fail-closed)"
        )
    artifact_id, json_path, normalized_sha256 = spec
    artifact = require_artifact_verified(artifact_id)
    try:
        raw = json_path.read_bytes()
    except OSError as exc:
        raise FiscalValidationError("indice cBenef indisponivel") from exc
    if hashlib.sha256(raw).hexdigest() != normalized_sha256:
        raise FiscalValidationError("integridade do indice derivado cBenef divergente")
    payload = json.loads(raw)
    codes = payload.get("codes")
    # Código cuja linha de origem é inconsistente fica fora do uso até revisão humana.
    blocked = payload.get("review_blocked", {})
    if (
        payload.get("schema") != "nfcore.rtc.cbenef-uf-official/v1"
        or payload.get("uf") != uf_norm
        or payload.get("source_sha256") != artifact.sha256
        or payload.get("source_size_bytes") != artifact.size_bytes
        or not isinstance(codes, list)
        or len(codes) != payload.get("codes_count")
        or len(codes) != artifact.bundled_entries_count
        or any(not isinstance(code, str) or not re.fullmatch(rf"{uf_norm}[0-9]{{6}}", code)
               for code in codes)
        or len(set(codes)) != len(codes)
        or not isinstance(blocked, dict)
        or not set(blocked) <= set(codes)
        or any(not isinstance(reason, str) or not reason.strip() for reason in blocked.values())
    ):
        raise FiscalValidationError("estrutura ou vinculo da fonte cBenef invalido")
    return uf_norm, frozenset(codes), MappingProxyType(dict(blocked))


def load_official_cbenef_codes(uf: str) -> frozenset[str]:
    """Carrega os códigos cBenef oficiais verificados para a UF (fail-closed se ausente).

    Códigos bloqueados para revisão não entram no conjunto utilizável.
    """
    _, codes, blocked = _load_uf_index(uf)
    return codes - set(blocked)


def validate_cbenef_for_uf(uf: str, cbenef: str) -> str:
    """Confere presença no índice documental; não valida CST, vigência nem aplicabilidade."""
    uf_norm, codes, blocked = _load_uf_index(uf)
    code = cbenef.strip() if isinstance(cbenef, str) else ""
    if not code:
        raise FiscalValidationError("codigo cBenef obrigatorio para validacao operacional")
    if code in blocked:
        raise FiscalValidationError(
            f"codigo cBenef {code!r} bloqueado para revisao na fonte da UF {uf_norm}: "
            f"{blocked[code]}"
        )
    if code not in codes:
        raise FiscalValidationError(
            f"codigo cBenef {code!r} nao consta no indice documental da UF {uf_norm}"
        )
    return code


@dataclass(frozen=True, slots=True)
class _WorkbookSpec:
    artifact_id: str
    file_name: str
    sheet: str
    header_row: int
    code: str
    start: str
    end: str
    basis: str
    cst_columns: frozenset[str]
    sentinel_codes: frozenset[str]


_BENEFIT_WORKBOOKS = {
    ("ES", "2026-11-12"): _WorkbookSpec(
        "sefaz_es_cbenef_20261112", "cBenef_ES_20261112.xlsx", "CBENEF", 2,
        "Cbenef", "DATA INÍCIO", "DT FINAL", "CAPITULAÇÃO LEGAL",
        frozenset({"00", "10", "20", "30", "40", "41", "50", "51", "60", "70", "90"}),
        frozenset({"-", "SEM CBENEF"}),
    ),
    ("RS", "2026-12-14"): _WorkbookSpec(
        "sefaz_rs_cbenef_20261214", "cBenef_RS_20261214.xlsx", "RS", 1,
        "CÓDIGO", "DATA INÍCIO", "DATA FIM", "DESCRIÇÃO",
        frozenset({"00", "02", "10", "15", "20", "30", "40", "41", "50", "51",
                   "53", "60", "61", "70", "90"}),
        frozenset({"NULO", "SEM CBENEF"}),
    ),
}


@dataclass(frozen=True, slots=True)
class _BenefitRow:
    row_number: int
    csts: frozenset[str]
    starts_on: date | None
    ends_on: date | None
    source_statement: str


@dataclass(frozen=True, slots=True)
class OfficialCbenefWorkbook:
    uf: str
    version: str
    source_url: str
    source_sha256: str
    verified_on: date
    sheet: str
    rows: Mapping[str, tuple[_BenefitRow, ...]]


@dataclass(frozen=True, slots=True)
class OfficialCbenefCompatibility:
    """Evidência reprodutível da consulta; não é autorização tributária."""

    uf: str
    code: str
    icms_cst: str
    operation_date: date
    version: str
    source_url: str
    source_sha256: str
    verified_on: date
    sheet: str
    row_number: int
    starts_on: date
    ends_on: date | None
    source_statement: str

    @property
    def transmission_authorized(self) -> bool:
        return False


def _nonempty(value: object) -> bool:
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def _source_date(value: object) -> date | None:
    if not _nonempty(value):
        return None
    if isinstance(value, datetime) and value.time() == time():
        return value.date()
    if type(value) is date:
        return value
    try:
        # A planilha gaúcha usa datas Excel, DD/MM/YYYY e inteiros DDMMYYYY.
        # zfill recupera somente zero de apresentação do dia; não supre datas ausentes.
        if type(value) is int and 10**6 <= value < 10**8:
            return datetime.strptime(f"{value:08d}", "%d%m%Y").date()
        if isinstance(value, str) and re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", value):
            return datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError as exc:
        raise FiscalValidationError("data cBenef inválida na planilha oficial") from exc
    raise FiscalValidationError("data cBenef inválida na planilha oficial")


def load_official_cbenef_workbook(uf: str, version: str) -> OfficialCbenefWorkbook:
    """Carrega exatamente o original pinado, sem acesso de rede ou fallback de versão."""
    if not isinstance(uf, str) or not isinstance(version, str):
        raise FiscalValidationError("UF ou versão cBenef inválida")
    uf_norm = uf.strip().upper()
    spec = _BENEFIT_WORKBOOKS.get((uf_norm, version))
    if spec is None:
        raise FiscalValidationError(
            "planilha cBenef com CST e vigência não verificada para UF/versão",
        )
    artifact = require_artifact_verified(spec.artifact_id)
    try:
        data = (_OFFICIAL_DIR / "rtc_tables" / spec.file_name).read_bytes()
    except OSError as exc:
        raise FiscalValidationError("planilha cBenef oficial indisponível") from exc
    artifact.verify_bytes(data)
    try:
        loader = import_module("openpyxl").load_workbook
    except ImportError as exc:
        raise FiscalValidationError("leitor XLSX cBenef indisponível") from exc
    workbook = loader(BytesIO(data), read_only=True, data_only=True)
    try:
        sheet = workbook[spec.sheet]
        records = enumerate(sheet.values, 1)
        header = next(row for number, row in records if number == spec.header_row)
        required = (spec.code, spec.start, spec.end, spec.basis)
        if any(header.count(name) != 1 for name in required):
            raise FiscalValidationError("cabeçalho cBenef oficial divergente")
        code_col, start_col, end_col, basis_col = (header.index(name) for name in required)
        by_cst: dict[str, int] = {}
        for col, label in enumerate(header):
            match = re.match(r"^CST ([0-9]{2})(?:\s|$)", label) if isinstance(label, str) else None
            if match is None:
                continue
            cst = match[1]
            if cst in by_cst:
                raise FiscalValidationError("CST duplicado no cabeçalho cBenef oficial")
            by_cst[cst] = col
        if set(by_cst) != spec.cst_columns:
            raise FiscalValidationError("colunas de CST da planilha oficial cBenef divergentes")
        entries: dict[str, list[_BenefitRow]] = {}
        for row_number, row in records:
            value = row[code_col]
            if isinstance(value, str) and value.strip() in spec.sentinel_codes:
                continue  # política de omissão não é benefício fiscal
            if not _nonempty(value) and not any(
                _nonempty(row[col]) for col in (start_col, end_col, basis_col, *by_cst.values())
            ):
                continue  # RS preenche células de contagem de caracteres abaixo do catálogo
            code = value.strip() if isinstance(value, str) else ""
            if not re.fullmatch(rf"{uf_norm}[0-9]{{6}}", code):
                raise FiscalValidationError("código inválido na planilha cBenef oficial")
            csts = set()
            for cst, col in by_cst.items():
                flag = row[col]
                if flag == "SIM":
                    csts.add(cst)
                elif _nonempty(flag):
                    raise FiscalValidationError("indicador CST inválido na planilha cBenef oficial")
            begin, until = _source_date(row[start_col]), _source_date(row[end_col])
            basis = row[basis_col]
            if not isinstance(basis, str) or not basis.strip():
                raise FiscalValidationError("referência ausente na planilha cBenef oficial")
            if begin is not None and until is not None and until < begin:
                raise FiscalValidationError("vigência invertida na planilha cBenef oficial")
            entries.setdefault(code, []).append(
                _BenefitRow(row_number, frozenset(csts), begin, until, basis),
            )
        if sum(map(len, entries.values())) != artifact.bundled_entries_count:
            raise FiscalValidationError("contagem divergente na planilha cBenef oficial")
        assert artifact.sha256 is not None
        return OfficialCbenefWorkbook(
            uf_norm, version, artifact.source_url, artifact.sha256,
            date.fromisoformat(artifact.verified_at), spec.sheet,
            MappingProxyType({code: tuple(rows) for code, rows in entries.items()}),
        )
    finally:
        workbook.close()


def verify_cbenef_cst_validity(
    *, uf: str, code: str, version: str, icms_cst: str, operation_date: date,
) -> OfficialCbenefCompatibility:
    """Valida o trio da tabela estadual, não a situação real do contribuinte.

    Recebe CST de ICMS de dois dígitos (não CST IBS/CBS nem CSOSN).
    Um fim vazio não autoriza presumir data futura além da captura da fonte.
    Nenhuma etapa de emissão, cálculo ou habilitação consome essa prova isoladamente.
    """
    if not isinstance(icms_cst, str) or not re.fullmatch(r"[0-9]{2}", icms_cst):
        raise FiscalValidationError("CST ICMS deve ter dois dígitos")
    if type(operation_date) is not date:
        raise FiscalValidationError("data da operação cBenef inválida")
    if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2}[0-9]{6}", code):
        raise FiscalValidationError(
            "cBenef deve ser um código estadual, não um marcador de omissão",
        )
    table = load_official_cbenef_workbook(uf, version)
    if operation_date > table.verified_on:
        raise FiscalValidationError("data da operação posterior à captura cBenef verificada")
    rows = table.rows.get(code)
    if rows is None:
        raise FiscalValidationError("cBenef inexistente na UF/versão oficial")
    # Se há uma linha sem início, não se pode excluir sua sobreposição com outra.
    if any(row.starts_on is None for row in rows):
        raise FiscalValidationError("início cBenef não comprovado na fonte")
    matches = [
        row for row in rows
        if row.starts_on is not None and row.starts_on <= operation_date
        and (row.ends_on is None or operation_date <= row.ends_on)
    ]
    if len(matches) != 1:
        raise FiscalValidationError("vigência cBenef ausente ou ambígua na data da operação")
    row = matches[0]
    if icms_cst not in row.csts:
        raise FiscalValidationError("CST ICMS incompatível com cBenef vigente na UF")
    assert row.starts_on is not None
    return OfficialCbenefCompatibility(
        table.uf, code, icms_cst, operation_date, table.version, table.source_url,
        table.source_sha256, table.verified_on, table.sheet, row.row_number,
        row.starts_on, row.ends_on, row.source_statement,
    )
