"""ERP-16. Deterministic BRL interchange for reviewed, versioned file profiles only."""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from kordena_fiscal.archive.accounting_dossier import digest, json_bytes
from kordena_fiscal.domain import FiscalValidationError

SCHEMA = "nfcore.accounting-export/v1"
FIELDS = ("group", "date", "account", "side", "amount", "memo")
FORMATS = {
    "dominio-pro": {"txt"},
    "alterdata-prosoft": {"txt-1", "txt-2"},
    "questor": {"nli-csv", "nli-txt"},
    "fortes": {"csv"},
}


class ExportError(FiscalValidationError):
    """Missing mapping, invalid batch or unverified file."""


@dataclass(frozen=True, slots=True)
class Entry:
    group: str
    day: str
    account: str
    side: str
    cents: int
    memo: str


@dataclass(frozen=True, slots=True)
class Layout:
    product: str
    release: str
    mode: str
    company: str
    model_sha256: str
    columns: tuple[str, ...] = FIELDS
    widths: tuple[int, ...] = ()
    delimiter: str = ";"
    encoding: str = "utf-8"
    decimal: str = ","
    date_format: str = "%d/%m/%Y"
    header: tuple[str, ...] = ()
    nli_sha256: str = ""

    def fingerprint(self) -> str:
        if (
            self.mode not in FORMATS.get(self.product, set())
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}", self.release)
            or not re.fullmatch(r"[A-Za-z0-9]{1,20}", self.company)
            or not re.fullmatch("[a-f0-9]{64}", self.model_sha256)
            or self.encoding not in {"utf-8", "cp1252"}
            or self.decimal not in {".", ","}
            or self.date_format not in {"%d/%m/%Y", "%Y%m%d", "%Y-%m-%d", "%d%m%Y"}
            or self.delimiter not in {";", "|", ",", "\t"}
            or type(self.columns) is not tuple
            or sorted(self.columns) != sorted(FIELDS)
            or type(self.header) is not tuple
            or type(self.widths) is not tuple
            or (
                self.header
                and (
                    len(set(self.header)) != len(FIELDS)
                    or len(self.header) != len(FIELDS)
                    or any(not safe(x) for x in self.header)
                )
            )
            or (
                self.widths
                and (
                    len(self.widths) != len(FIELDS)
                    or self.header
                    or self.mode.endswith("csv")
                    or any(type(x) is not int or not 1 <= x <= 160 for x in self.widths)
                )
            )
            or (self.product == "alterdata-prosoft" and not re.fullmatch("[0-9]{4}", self.company))
            or (self.product == "questor" and not re.fullmatch("[a-f0-9]{64}", self.nli_sha256))
            or (self.product != "questor" and self.nli_sha256 != "")
        ):
            raise ExportError("Unsupported accounting profile")
        return digest(json_bytes(asdict(self)))

    def filename(self, batch_hash: str) -> str:
        if self.product == "alterdata-prosoft":
            return f"CTBLCTOS{self.company}.TXT"
        suffix = "csv" if self.mode.endswith("csv") else "txt"
        return f"{self.product}-{self.company}-{batch_hash}.{suffix}"


def safe(value: str) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= 120
        and value == value.strip()
        and value.isprintable()
        and value[0].isalnum()
    )


def validate(entries: tuple[Entry, ...], period: date) -> int:
    if (
        type(period) is not date
        or period.day != 1
        or type(entries) is not tuple
        or not 2 <= len(entries) <= 5000
    ):
        raise ExportError("Invalid period or batch size")
    balances: Counter[str] = Counter()
    dates: dict[str, str] = {}
    accounts: dict[tuple[str, str], str] = {}
    total = 0
    for row in entries:
        if (
            not isinstance(row, Entry)
            or not re.fullmatch("[A-Za-z0-9]{1,32}", row.group)
            or not re.fullmatch(r"[0-9][0-9.-]{0,31}", row.account)
            or row.side not in {"D", "C"}
            or type(row.cents) is not int
            or not 1 <= row.cents <= 999_999_999_999_999
            or not safe(row.memo)
            or dates.setdefault(row.group, row.day) != row.day
            or accounts.setdefault((row.group, row.account), row.side) != row.side
        ):
            raise ExportError("Invalid posting")
        try:
            day = date.fromisoformat(row.day)
        except (TypeError, ValueError):
            raise ExportError("Invalid posting date") from None
        if day.isoformat() != row.day or day.replace(day=1) != period:
            raise ExportError("Posting outside competence")
        if row.side == "D":
            balances[row.group] += row.cents
            total += row.cents
        else:
            balances[row.group] -= row.cents
    if any(balances.values()) or total > 999_999_999_999_999 or len(set(entries)) != len(entries):
        raise ExportError("Duplicated, unbalanced or oversized batch")
    return total


def _rows(profile: Layout, entries: tuple[Entry, ...]) -> list[list[str]]:
    rows = [list(profile.header)] if profile.header else []
    for row in entries:
        fields = dict(
            group=row.group,
            account=row.account,
            side=row.side,
            memo=row.memo,
            date=date.fromisoformat(row.day).strftime(profile.date_format),
            amount=f"{row.cents // 100}{profile.decimal}{row.cents % 100:02d}",
        )
        rows.append([fields[k] for k in profile.columns])
    return rows


def _encode(profile: Layout, rows: list[list[str]]) -> bytes:
    try:
        if profile.widths:
            out = bytearray()
            for row in rows:
                for value, n in zip(row, profile.widths, strict=True):
                    raw = value.encode(profile.encoding)
                    if len(raw) > n:
                        raise ExportError("Field would be truncated")
                    out.extend(raw.ljust(n))
                out.extend(b"\r\n")
            return bytes(out)
        buf = io.StringIO(newline="")
        csv.writer(buf, delimiter=profile.delimiter, lineterminator="\r\n").writerows(rows)
        return buf.getvalue().encode(profile.encoding)
    except (UnicodeError, csv.Error):
        raise ExportError("Lossy encoding refused") from None


def reconcile(profile: Layout, entries: tuple[Entry, ...], period: date, raw: bytes) -> int:
    profile.fingerprint()
    total = validate(entries, period)
    expected = _rows(profile, entries)
    if type(raw) is not bytes or raw != _encode(profile, expected):
        raise ExportError("Accounting bytes differ")
    try:
        if profile.widths:
            rows = []
            for line in raw.split(b"\r\n")[:-1]:
                cells = []
                for n in profile.widths:
                    cells.append(line[:n].rstrip(b" ").decode(profile.encoding))
                    line = line[n:]
                rows.append(cells)
        else:
            rows = list(
                csv.reader(
                    io.StringIO(raw.decode(profile.encoding), newline=""),
                    delimiter=profile.delimiter,
                    strict=True,
                )
            )
    except (UnicodeError, csv.Error):
        raise ExportError("Unreadable accounting file") from None
    if rows != expected:
        raise ExportError("Round trip changed accounting data")
    return total


@dataclass(frozen=True, slots=True)
class Candidate:
    manifest: bytes
    content: bytes

    @property
    def approval_digest(self) -> str:
        return digest(self.manifest)


def prepare(
    profile: Layout, entries: tuple[Entry, ...], period: date, evidence: dict[str, Any]
) -> Candidate:
    layout_hash = profile.fingerprint()
    validate(entries, period)
    raw = _encode(profile, _rows(profile, entries))
    total = reconcile(profile, entries, period, raw)
    manifest = json_bytes(
        dict(
            schema_version=SCHEMA,
            profile=asdict(profile),
            layout_sha256=layout_hash,
            competence=period.isoformat(),
            currency="BRL",
            entries=[asdict(x) for x in entries],
            debit_cents=total,
            credit_cents=total,
            evidence=evidence,
            file_sha256=digest(raw),
            posted=False,
            transmitted=False,
        )
    )
    return Candidate(manifest, raw)
