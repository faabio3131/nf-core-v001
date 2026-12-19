"""FEBRABAN 240 salary simulations. No real beneficiary or routing information."""

import hashlib
import json
from datetime import date
from io import BytesIO
from typing import Annotated, Any
from zipfile import ZipFile, ZipInfo

from pydantic import Field

from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.application.payroll_obligations import Payslips


class BatchQuery(Payslips):
    # R1-FOLHA-008: payment year follows the competence (same or next month), not 2026/27.
    payment_date: Annotated[str, Field(pattern=r"^20[2-9][0-9]-[0-9]{2}-[0-9]{2}$")]


def _num(value: int, width: int) -> str:
    if type(value) is not int or not 0 <= value < 10**width:
        raise ValueError("invalid fixed field")
    return str(value).zfill(width)


def _line(fields: dict[int, str]) -> str:
    result = ""
    for pos, value in sorted(fields.items()):
        if pos <= len(result) or not value.isascii() or not value.isprintable():
            raise ValueError("invalid field")
        result = result.ljust(pos - 1) + value
    if len(result) > 240:
        raise ValueError("record overflow")
    return result.ljust(240)


def _file(pix: bool, entries: list[tuple[str, int]], day: str, total: int) -> bytes:
    # 000, all-zero registrations and reserved email domain intentionally prevent settlement.
    company = {
        18: "2" + "0" * 14,
        33: "NFCORE TESTE",
        53: "00000",
        59: "0" * 12,
        73: "NFCORE HOMOLOGACAO",
    }
    rows = [
        _line(
            {
                1: "00000000",
                **company,
                103: "BANCO SIMULADO",
                143: "1" + day + "00000000000110300000",
                192: "NAO PAGAR",
            }
        ),
        _line(
            {
                1: "00000011C30" + ("45" if pix else "01") + "046",
                **company,
                103: "SIMULACAO SEM VALOR",
                173: "00000",
                213: "00000000",
                223: "01",
            }
        ),
    ]
    for i, (ref, cents) in enumerate(entries, 1):
        seq = "00000013" + _num(len(rows) - 1, 5)
        rows.append(
            _line(
                {
                    1: seq + "A000" + ("009" if pix else "000"),
                    21: "00000000",
                    30: "0" * 12 if pix else _num(i, 12),
                    44: "TESTE " + ref,
                    74: ref,
                    94: day + "BRL" + "0" * 15 + _num(cents, 15),
                    155: "0" * 23,
                    230: "0",
                }
            )
        )
        if pix:
            rows.append(
                _line(
                    {
                        1: "00000013" + _num(len(rows) - 1, 5) + "B02 ",
                        18: "1" + "0" * 14,
                        33: ref,
                        128: ref.lower() + "@example.invalid",
                        227: "0" * 14,
                    }
                )
            )
    rows.append(_line({1: "00000015", 18: _num(len(rows), 6) + _num(total, 18) + "0" * 24}))
    rows.append(_line({1: "00099999", 18: "000001" + _num(len(rows) + 1, 6) + "000000"}))
    return ("\r\n".join(rows) + "\r\n").encode("ascii")


def verify(raw: bytes, pix: bool, entries: list[tuple[str, int]], day: str) -> None:
    records = raw.decode("ascii").split("\r\n")
    stride = 2 if pix else 1
    if (
        records.pop()
        or len(records) != 4 + stride * len(entries)
        or any(len(r) != 240 for r in records)
    ):
        raise ValueError("invalid CNAB framing")
    header, batch, *details, subtotal, trailer = records
    if (
        header[:8] != "00000000"
        or header[163:166] != "103"
        or header[191:200] != "NAO PAGAR"
        or batch[:16] != ("00000011C3045046" if pix else "00000011C3001046")
        or subtotal[:8] != "00000015"
        or trailer[:8] != "00099999"
        or trailer[17:23] != "000001"
        or int(trailer[23:29]) != len(records)
        or int(subtotal[17:23]) != len(details) + 2
    ):
        raise ValueError("invalid CNAB controls")
    total = 0
    for i, (ref, cents) in enumerate(entries):
        a = details[i * stride]
        if (
            a[:14] != "00000013" + _num(i * stride + 1, 5) + "A"
            or a[73:93].strip() != ref
            or a[93:104] != day + "BRL"
            or a[119:134] != _num(cents, 15)
            or a[17:20] != ("009" if pix else "000")
        ):
            raise ValueError("unreconciled credit")
        total += int(a[119:134])
        if pix:
            b = details[i * stride + 1]
            if (
                b[:17] != "00000013" + _num(i * stride + 2, 5) + "B02 "
                or b[32:67].strip() != ref
                or b[127:226].strip() != ref.lower() + "@example.invalid"
            ):
                raise ValueError("unreconciled Pix")
    if subtotal[23:41] != _num(total, 18):
        raise ValueError("invalid batch total")


def archive(row: dict[str, Any], query: BatchQuery) -> tuple[bytes, str, str]:
    paid = date.fromisoformat(query.payment_date)
    month = date.fromisoformat(query.competence)
    if not 0 <= (paid.year - month.year) * 12 + paid.month - month.month <= 1:
        raise ValueError("payment date outside simulation")
    day = paid.strftime("%d%m%Y")
    entries = []
    for worker, values in sorted(row["workers"].items()):
        ref = hashlib.sha256(f"{row['source']}:{worker}".encode()).hexdigest()[:20].upper()
        if values["net"] <= 0:
            raise Conflict("INVALID_BATCH_NET")
        entries.append((ref, values["net"]))
    total = sum(cents for _, cents in entries)
    if (
        not entries
        or len(dict(entries)) != len(entries)
        or total != row["net_total"]
        or row["competence"] != query.competence
    ):
        raise Conflict("INVALID_BATCH_NET")
    output = BytesIO()
    hashes = {}
    with ZipFile(output, "w") as z:
        for kind in ("credito", "pix"):
            raw = _file(kind == "pix", entries, day, total)
            verify(raw, kind == "pix", entries, day)
            hashes[kind] = hashlib.sha256(raw).hexdigest()
            z.writestr(ZipInfo(kind + ".txt"), raw)
        report = dict(
            payable=False,
            source=row["source"],
            revision=row["revision"],
            competence=query.competence,
            payment_date=query.payment_date,
            notice="SIMULACAO. Alternativas para a mesma folha. Nao enviar ao banco.",
            count=len(entries),
            total_cents=total,
            files=hashes,
            pix=[
                dict(reference=ref, cents=cents, key=ref.lower() + "@example.invalid")
                for ref, cents in entries
            ],
        )
        z.writestr(ZipInfo("conferencia.json"), json.dumps(report, indent=2))
    return output.getvalue(), "application/zip", "simulacao-folha-" + query.competence[:7] + ".zip"
