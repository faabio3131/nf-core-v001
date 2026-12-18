import os

import pytest
from lxml import etree
from test_t23_department import ITEM, LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t24_payroll import action
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1
from test_t28_reviewed_events import EMPLOYER, NOW, PREVIEW, body
from test_t30_attendance import data

from kordena_fiscal.application.esocial_reviewed import REVIEW_ADAPTER, reviewed_xml
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture


def test_t30_reviewed_discounts(database, tmp_path):
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    for record in (WORKER, LINK, ITEM):
        assert send(c, record).status_code == 200
    for code, nature in [
        ("D", "9201"),
        ("H", "1003"),
        ("F", "9209"),
        ("T", "9216"),
        ("V", "9241"),
        ("A", "9242"),
        ("X", "9216"),
    ]:
        assert (
            send(c, dict(ITEM, code=code, nature=nature, name=code + " teste")).status_code == 200
        )
    view = c.get(URL).json()
    (src,) = view["personnel_sources"]
    row = action(c, data()).json()
    common = {k: v for k, v in src.items() if k not in ("contract", "worker", "kind")}
    refs = {
        key: dict(code=code, revision=1)
        for key, code in zip(["absence", "vt", "vr", "va"], "FTVA", strict=True)
    }
    common.update(
        cpf="52998224725",
        statement="M1",
        ordinary_clt_101_single_contract=True,
        payroll_digest=row["digest"],
        competence="2026-01-01",
        deduction_rubrics=refs,
    )
    earnings = body(
        view["profile_sha256"],
        "S-1200",
        **common,
        lotation="L1",
        table="DP",
        income_assessment=0, exposure=1,
        inss_rubric="D",
        component_rubrics={"overtime": "H"},
    )
    payment = body(
        view["profile_sha256"], "S-1210", **common, paid_on="2026-01-30", settlement_evidence="bank"
    )
    for req in [earnings, payment]:
        with database.payroll(scope(), "operator") as store:

            def project(payload):
                return reviewed_xml(
                    store, REVIEW_ADAPTER.validate_python(payload), employer=EMPLOYER, now=NOW
                )[0]

            xml = etree.fromstring(project(req))
            if req is earnings:
                items = {
                    item[0].text: item[2].text
                    for item in xml.xpath("//*[local-name()='itensRemun']")
                }
                assert items == dict(
                    R="2000.00", H="18.00", F="12.00", T="5.00", V="2.00", A="1.00", D="156.22"
                )
                with pytest.raises(Conflict):
                    project(req | dict(component_rubrics={"overtime": "T"}))
            else:
                assert xml.xpath("//*[local-name()='vrLiq']/text()") == ["1841.78"]
            for invalid in [
                {},
                refs | {"vt": refs["va"]},
                refs | {"va": refs["vr"]},
                refs | {"vt": dict(code="T", revision=2)},
            ]:
                with pytest.raises(Conflict):
                    project(req | dict(deduction_rubrics=invalid))
        if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
            response = c.post(
                PREVIEW, json=req, headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
            )
            assert response.status_code == 200, response.text[:100]
