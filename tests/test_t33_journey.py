"""One issuer, one unit, one payroll through T23–T32. Synthetic data only."""

import os
from datetime import date
from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from test_bling_canonical import mapping as mapping_fixture
from test_t14_authorized_issuance import economy_database as economy_fixture
from test_t15_historical_audit import _setup
from test_t19_recovery_lifecycle import _session
from test_t20_accounting_dossier import _dossier
from test_t23_department import ITEM, LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t24_payroll import JAN, action, command
from test_t25_events import BASE, ILL, call, issue
from test_t25_events import client as client_fixture
from test_t27_provisions import close
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1
from test_t28_reviewed_events import PREVIEW, body
from test_t29_obligations import commit, facts, post
from test_t31_audit import review
from test_t32_recovery import data

from kordena_fiscal.application.dossier_library import DossierLibrary
from kordena_fiscal.application.payroll_recovery import execute
from kordena_fiscal.domain import Cnpj
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

mapping = mapping_fixture
economy_database = economy_fixture


def test_payroll_to_recovery(economy_database, mapping, monkeypatch, tmp_path):
    if os.getenv("NFCORE_REQUIRE_T33_XSD") == "1":
        assert os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE")
    db = economy_database
    unit = _setup(db, mapping, Cnpj(ISSUER))
    assert unit.identity_material == scope().identity_material
    role = os.environ["NFCORE_ECONOMY_RUNTIME_ROLE"]
    db.initialize_payroll(role)
    monkeypatch.setenv("NFCORE_PAYROLL_RUNTIME_ROLE", role)
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=unit, issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    owner = client_for(tmp_path / "owner", db, vault)
    for record in (WORKER, LINK, ITEM, dict(ITEM, code="D", nature="9201", name="INSS")):
        assert send(owner, record).status_code == 200
    view = owner.get(URL).json()
    (src,) = view["personnel_sources"]
    assert src["kind"] == "admission"
    identity = {k: v for k, v in src.items() if k not in ("contract", "worker", "kind")}
    identity["cpf"] = "52998224725"
    profile = view["profile_sha256"]

    def validate(event, **kw):
        response = owner.post(
            PREVIEW,
            json=body(profile, event, **identity, **kw),
            headers={"X-CSRF-Token": owner.cookies.get("nfcore_csrf")},
        )
        if not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
            assert response.status_code == 503, response.text[:120]
            return
        assert response.status_code == 200, response.text[:120]
        root = etree.fromstring(response.content)
        assert root.xpath("//*[local-name()='SignatureValue']/text()")

    validate(
        "S-2200",
        birth="1990-02-02",
        sex="M",
        race=1,
        education="07",
        born_in_brazil_and_brazilian=True,
        ordinary_urban_clt_101_rgps_first_admission=True,
        union_cnpj="11222333000181",
    )
    payroll = command()
    controls = review()
    preview = action(owner, dict(payroll, review=controls), "audit").json()
    assert preview["audit"]["codes"] == ["LOW_FACTOR_R"]
    closed = action(owner, dict(request=payroll, digest=preview["digest"]), "close-reviewed").json()
    assert closed["digest"] == preview["digest"]
    common = dict(
        statement="M1",
        ordinary_clt_101_single_contract=True,
        competence=JAN,
        payroll_digest=closed["digest"],
    )
    validate(
        "S-1200", **common, lotation="L1", table="DP", income_assessment=0, exposure=1,
        inss_rubric="D",
    )
    validate("S-1210", **common, paid_on="2026-01-30", settlement_evidence="bank")
    factor = action(owner, controls["factor_r"], "factor-r").json()
    assert factor["factor_r"] == preview["audit"]["factor_r"]["current"] == "0.2"
    close(owner)
    obligation = commit(owner, facts())
    assert (
        obligation["payroll"]["cpp"] + obligation["payroll"]["rat"]
        == data()["payment"]["employer_cents"]
    )
    assert post(owner, dict(competence=JAN), "payslips").status_code == 200
    recovery, token, csrf = _session(db, unit)
    accountant = _dossier(db, recovery)
    args = accountant, token, csrf, unit.unit_id, date.fromisoformat(JAN)
    estimate = execute(*args, "preview", dict(audit=data()))
    result = execute(
        *args,
        "post",
        dict(audit=data(), selection=dict(finding_id=estimate["finding_id"], review="review-33")),
    )
    assert result["balances"]["available"] == dict(principal_cents=24000, selic_cents=240)
    library = DossierLibrary(accountant)
    (item,) = library.page(*args[1:], 0)["items"]
    raw = library.select(*args[1:], item["dossier_id"], 1, item["digest"], action="download")
    with ZipFile(BytesIO(raw)) as archive:
        assert closed["digest"].encode() in archive.read("fontes/folha.json")
        assert obligation["digest"].encode() in archive.read("fontes/folha.json")


database = db_fixture
client = client_fixture


def test_reviewed_event(client):
    event = issue(ILL)
    digest = call(client, event, op="preview").json()["rows"][0]["digest"]

    def submit(token):
        return client.post(
            BASE + "issue-reviewed?unit_id=unit",
            json=dict(request=dict(events=[event]), digests=[token]),
            headers={"X-CSRF-Token": client.cookies.get("nfcore_csrf")},
        )

    assert submit("0" * 64).status_code == 409
    assert submit(digest).content.startswith(b"%PDF")
