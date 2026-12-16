"""AFD 004 monthly synthetic REP-A/P import into the existing T24 close."""

import base64
import calendar
import hashlib
import re
from datetime import date, datetime
from typing import Annotated, Any

from pydantic import Field

from kordena_fiscal.application.monthly_payroll import Close, close, digest, snapshot
from kordena_fiscal.application.payroll import Conflict, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cpf
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll


class Source(ContractModel):
    request: Close
    bindings: dict[Annotated[str, Field(pattern=r"^[0-9]{11}$")], Ref] = Field(
        min_length=1, max_length=2000
    )
    afd: Annotated[str, Field(min_length=1, max_length=2800000)]
    digest: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None


def _check(ok: bool) -> None:
    if not ok:
        raise ValueError("invalid AFD or incompatible monthly schedule")


def _crc(line: bytes) -> None:
    value = 0
    for byte in line[:-4]:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ (0x8408 if value & 1 else 0)
    _check(line[-4:].upper() == f"{value:04X}".encode())


def _stamp(raw: bytes) -> datetime:
    _check(bool(re.fullmatch(rb"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00[+-][0-9]{4}", raw)))
    return datetime.strptime(raw.decode("ascii"), "%Y-%m-%dT%H:%M:%S%z")


def _read(source: Source, cnpj: str) -> Close:
    raw = base64.b64decode(source.afd, validate=True)
    _check(len(raw) <= 2097152 and raw.endswith(b"\r\n"))
    rows = raw[:-2].split(b"\r\n")
    _check(4 <= len(rows) <= 41000 and all(r and b"\n" not in r and b"\r" not in r for r in rows))
    header, *records, trailer, signature = rows
    _check(signature == b"ASSINATURA_DIGITAL_EM_ARQUIVO_P7S".ljust(100))
    _check(len(header) == 302 and header[:11] == b"00000000011" and header[11:25] == cnpj.encode())
    _crc(header)
    _check(
        header[189:206].isdigit()
        and header[250:253] == b"004"
        and header[253:254] in (b"1", b"2")
        and header[268:298] == b" " * 30
        and bool(header[39:189].strip())
        and header[254:268].strip().isdigit()
    )
    start = date.fromisoformat(source.request.competence)
    end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
    _check(header[206:226] == (start.isoformat() + end.isoformat()).encode())
    created = _stamp(header[226:250])
    _check(created.date() >= end)
    _check(
        len(trailer) == 64
        and trailer[:9] == b"999999999"
        and trailer[-1:] == b"9"
        and trailer.isdigit()
    )
    contracts = {p.contract: p for p in source.request.pay if p.attendance}
    _check(
        set(contracts) == set(source.bindings.values()) and len(contracts) == len(source.bindings)
    )
    days: dict[str, dict[int, list[int]]] = {}
    for cpf, code in source.bindings.items():
        Cpf(cpf)
        plan = contracts[code].attendance
        if not plan or any(d.punches for d in plan.days):
            raise ValueError("ambiguous punches")
        days[cpf] = {d.day: [] for d in plan.days}
    last = 0
    chain = b""
    counts = [0] * 6
    modes = {r[9:10] for r in records} & {b"3", b"7"}
    _check(len(modes) == 1)
    kind = modes.pop()
    widths = {b"2": 331, b"3": 50, b"4": 73, b"5": 118, b"6": 36, b"7": 137}
    seen = set()
    for line in records:
        record = line[9:10]
        _check(len(line) == widths.get(record, -1) and line[:9].isdigit())
        nsr = int(line[:9])
        _check(last < nsr < 999999999)
        last = nsr
        counts[int(record) - 2] += 1
        stamp = _stamp(line[10:34])
        _check(
            start <= stamp.date() <= end
            and stamp <= created
            and stamp.utcoffset() == created.utcoffset()
        )
        if record in (b"2", b"3", b"4", b"5"):
            _crc(line)
        if record == b"2":
            _check(line[34:48].isdigit() and line[48:63] == b"1" + cnpj.encode())
            continue
        if record == b"4":
            # Corrections require separate review. Never infer a different work duration.
            raise ValueError("clock adjustment needs review")
        if record == b"5":
            _check(
                line[34:35] in (b"I", b"A", b"E")
                and line[35:47].isdigit()
                and line[103:114].isdigit()
            )
            continue
        if record == b"6":
            _check(kind == b"7" and line[34:36] in (b"02", b"07", b"08"))
            continue
        if kind == b"7":
            _check(
                stamp <= _stamp(line[46:70]) <= created
                and line[70:72] in (b"01", b"02", b"03", b"04", b"05")
                and line[72:73] in (b"0", b"1")
            )
            _check(hashlib.sha256(line[:73] + chain).hexdigest().encode() == line[73:].lower())
            chain = line[73:]
        _check(line[34:35] == b"0" and line[35:46].isdigit())
        cpf = line[35:46].decode("ascii")
        _check(cpf in days and stamp.day in days[cpf])
        seen.add(cpf)
        days[cpf][stamp.day].append(stamp.hour * 60 + stamp.minute)
    _check(seen == set(days))
    _check(trailer[9:63] == b"".join(f"{n:09d}".encode() for n in counts))
    # Only the normalized minutes and a reference to the exact file enter payroll.
    facts = source.request.model_dump()
    fingerprint = hashlib.sha256(raw).hexdigest()
    mapping = {code: cpf for cpf, code in source.bindings.items()}
    for item in facts["pay"]:
        if plan_data := item["attendance"]:
            code = item["contract"]
            for day in plan_data["days"]:
                day["punches"] = days[mapping[code]][day["day"]]
            proof = ":".join([fingerprint, code, mapping[code], plan_data["review"]])
            plan_data["review"] = hashlib.sha256(proof.encode()).hexdigest()
    return Close.model_validate(facts)


def import_afd(store: Payroll, body: dict[str, Any], cnpj: str, commit: bool) -> dict[str, Any]:
    if store.scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise Conflict("SANDBOX_REQUIRED")
    source = Source.model_validate(body)
    request = _read(source, cnpj)
    store.lock()
    identities = {code: digest([cnpj, cpf]) for cpf, code in source.bindings.items()}
    if not store.conn.execute("SELECT 1 WHERE row_security_active('fm_dp_events')").fetchone():
        raise RuntimeError("missing scoped event history")
    for contract, proof in store.conn.execute(
        "SELECT DISTINCT contract,payload->>'person_digest' FROM fm_dp_events "
        "WHERE contract=ANY(%s)",
        (list(identities),),
    ):
        if identities[contract] != proof:
            raise Conflict("AFD_IDENTITY_MISMATCH")
    preview = snapshot(store, request)
    if not commit:
        return preview
    if preview["digest"] != source.digest:
        raise Conflict("STALE_REVISION")
    return close(store, request)
