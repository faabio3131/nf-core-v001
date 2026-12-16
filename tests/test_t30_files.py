import base64
import hashlib
import json
from io import BytesIO
from zipfile import ZipFile

import pytest
from test_t23_department import LINK, client_for, send
from test_t23_department import database as db_fixture
from test_t24_payroll import JAN, action, command
from test_t24_payroll import session as monthly_session
from test_t29_obligations import post
from test_t30_attendance import carry

database = db_fixture
session = monthly_session
CPF = "52998224725"
CNPJ = "12345678000195"


def checked(line):
    crc = 0
    for byte in line.encode("latin1"):
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8408 if crc & 1 else 0)
    return line + f"{crc:04X}"


def sample(mode="A", company=CNPJ):
    header = "00000000011" + company + "0" * 14 + "Empresa Sintética".ljust(150) + "9" * 17
    header += "2026-01-012026-01-312026-01-31T22:00:00-03000041" + CNPJ + " " * 30
    lines = [checked(header)]
    prev = ""
    for i, hour in enumerate([8, 12, 13, 18], 1):
        stamp = f"2026-01-01T{hour:02d}:00:00-0300"
        head = f"{i:09d}" + ("3" if mode == "A" else "7") + stamp + "0" + CPF
        if mode == "A":
            lines.append(checked(head))
        else:
            head += stamp + "020"
            prev = hashlib.sha256((head + prev).encode()).hexdigest()
            lines.append(head + prev)
    counts = [0, 4, 0, 0, 0, 0] if mode == "A" else [0, 0, 0, 0, 0, 4]
    lines += [
        "999999999" + "".join(f"{n:09d}" for n in counts) + "9",
        "ASSINATURA_DIGITAL_EM_ARQUIVO_P7S".ljust(100),
    ]
    return ("\r\n".join(lines) + "\r\n").encode("latin1")


def payload(raw):
    req = carry(1)
    req["pay"][0]["attendance"]["days"][0]["punches"] = []
    return dict(request=req, afd=base64.b64encode(raw).decode(), bindings={CPF: "C"})


@pytest.mark.parametrize("mode", ["A", "P"])
def test_native(session, mode):
    assert checked("123456789").endswith("2189")
    raw = sample(mode)
    body = payload(raw)
    preview = action(session, body, "afd-preview")
    assert preview.status_code == 200, preview.text[:140]
    row = preview.json()
    assert CPF not in preview.text and body["afd"] not in preview.text
    assert row["result"]["lines"]["C"]["overtime"] == 1800
    assert action(session, body | dict(digest="0" * 64), "afd-close").status_code == 409
    req = body | dict(digest=row["digest"])
    saved = action(session, req, "afd-close").json()
    assert saved["revision"] == 1 and saved["digest"] == row["digest"]
    assert action(session, req, "afd-close").json() == saved


@pytest.mark.parametrize(
    "bad",
    ["crc", "hash", "sequence", "counts", "cpf", "issuer", "crlf", "manual", "period", "signature"],
)
def test_reject(session, bad):
    raw = sample("P" if bad == "hash" else "A")
    if bad in ("crc", "hash"):
        raw = raw.replace(b"T08:", b"T09:", 1)
    if bad == "sequence":
        parts = raw.split(b"\r\n")
        parts[1], parts[2] = parts[2], parts[1]
        raw = b"\r\n".join(parts)
    if bad == "counts":
        raw = raw.replace(b"000000004000", b"000000003000")
    if bad == "issuer":
        raw = sample(company="11222333000181")
    if bad == "crlf":
        raw = raw.replace(b"\r", b"")
    if bad == "signature":
        raw = raw.replace(b"ASSINATURA", b"INVALIDADA")
    body = payload(raw)
    if bad == "cpf":
        body["bindings"] = {"11144477735": "C"}
    if bad == "manual":
        body["request"] = carry(1)
    if bad == "period":
        body["request"]["competence"] = "2026-02-01"
    assert action(session, body, "afd-preview").status_code in (409, 422)


def test_batch(session, database, tmp_path):
    q = dict(competence=JAN, payment_date="2026-01-30")
    assert post(session, q, "batches").status_code == 409
    row = action(session, command()).json()
    assert post(session, q | dict(net=1), "batches").status_code == 422
    assert post(session, q | dict(payment_date="2025-12-30"), "batches").status_code == 422
    assert post(session, q, "batches", unit="other").status_code == 403
    assert (
        post(client_for(tmp_path / "op", database, role="operator"), q, "batches").status_code
        == 403
    )
    assert (
        post(client_for(tmp_path / "other", database, tenant="other"), q, "batches").status_code
        == 409
    )
    r = post(session, q, "batches")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.content == post(session, q, "batches").content
    with ZipFile(BytesIO(r.content)) as z:
        manifest = json.loads(z.read("conferencia.json"))
        assert manifest["source"] == row["digest"] and not manifest["payable"]
        for kind, form in [("credito", "01"), ("pix", "45")]:
            raw = z.read(kind + ".txt")
            assert hashlib.sha256(raw).hexdigest() == manifest["files"][kind]
            lines = raw.decode("ascii").split("\r\n")
            assert lines.pop() == "" and all(len(s) == 240 for s in lines)
            assert lines[0][163:166] == "103" and lines[1][9:16] == "30" + form + "046"
            assert lines[2][13] == "A" and lines[2][93:101] == "30012026"
            assert int(lines[2][119:134]) == int(lines[-2][23:41]) == 184432
            assert int(lines[-1][23:29]) == len(lines)
            if kind == "pix":
                assert lines[2][17:20] == "009" and lines[3][13:17] == "B02 "
                assert lines[3][127:226].strip().endswith("@example.invalid")
    assert send(session, dict(LINK, name="Alterado"), revision=1).status_code == 200
    assert post(session, q, "batches").status_code == 409


def test_auxiliary_records(session):
    lines = sample("P").decode("latin1").split("\r\n")
    lines.insert(-3, "00000000562026-01-01T18:30:00-030007")
    lines[-3] = lines[-3][:45] + "000000001" + lines[-3][54:]
    request = payload("\r\n".join(lines).encode("latin1"))
    assert action(session, request, "afd-preview").status_code == 200
    lines[-4] = lines[-4][:-2] + "01"
    assert (
        action(session, payload("\r\n".join(lines).encode("latin1")), "afd-preview").status_code
        == 422
    )


@pytest.mark.parametrize("pos", [(0, 163), (1, 11), (2, 119), (3, 127), (4, 23), (5, 23)])
def test_cnab_reject_mutation(pos):
    from kordena_fiscal.application.payroll_batches import _file, verify

    entries = [("A" * 20, 123)]
    raw = bytearray(_file(True, entries, "01012026", 123))
    raw[pos[0] * 242 + pos[1]] = ord("9")
    with pytest.raises(ValueError):
        verify(bytes(raw), True, entries, "01012026")


def test_two_workers_and_centavos(session):
    from test_t23_department import WORKER

    for record in (dict(WORKER, code="W2"), dict(LINK, code="C2", worker="W2")):
        assert send(session, record).status_code == 200
    req = command()
    req["people"].append(dict(req["people"][0], worker="W2"))
    req["pay"].append(dict(req["pay"][0], contract="C2", fixed=300001))
    row = action(session, req).json()
    q = dict(competence=JAN, payment_date="2026-02-03")
    with ZipFile(BytesIO(post(session, q, "batches").content)) as z:
        lines = z.read("pix.txt").splitlines()
        assert [r[8:14] for r in lines[2:-2]] == [b"00001A", b"00002B", b"00003A", b"00004B"]
        assert lines[3][127:226] != lines[5][127:226]
        assert sum(int(r[119:134]) for r in lines[2:-2:2]) == row["result"]["totals"]["net"]
        assert int(lines[-2][23:41]) == row["result"]["totals"]["net"]


def test_previous_identity(session):
    from test_t25_events import FIRST, call, issue

    req = issue(FIRST)
    req["identity"] = dict(req["identity"], cpf="11144477735")
    assert call(session, req).status_code == 200
    r = action(session, payload(sample()), "afd-preview")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "AFD_IDENTITY_MISMATCH"
