"""Scoped table and leave previews, based on existing T25 and official XSD gate."""

import os
from datetime import UTC, datetime

import pytest
from lxml import etree
from test_t23_department import LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t25_events import ILL, call, issue
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1

from kordena_fiscal.application.esocial_reviewed import (
    REVIEW_ADAPTER,
    profile_reference,
    reviewed_xml,
)
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture
EMPLOYER = (ISSUER, "Empresa de teste", "1234567")
PREVIEW = "/v1/portal/payroll/esocial/reviewed-preview?unit_id=unit"
NOW = datetime(2026, 12, 16, 12, tzinfo=UTC)


def body(profile, event, **fields):
    return dict(profile_sha256=profile, review="review-1", approved=True, event=event, **fields)


def table_requests(profile):
    return [
        body(
            profile,
            "S-1000",
            valid_from="2026-02",
            classification="99",
            non_cooperative_private_company=True,
            construction=0,
            payroll_relief=0,
            small_business=False,
        ),
        body(
            profile,
            "S-1020",
            valid_from="2026-02",
            classification="99",
            lotation="L1",
            fpas="515",
            third_parties="0115",
            ordinary_establishment_without_suspension=True,
        ),
    ]


def test_reviewed_table_source_and_constraints(database, tmp_path):
    c = client_for(tmp_path / "owner", database)
    profile = c.get(URL).json()["profile_sha256"]
    with database.payroll(scope(), "operator") as store:
        assert profile == profile_reference(store, EMPLOYER)
        for data in table_requests(profile):
            request = REVIEW_ADAPTER.validate_python(data)
            xml, proof = reviewed_xml(store, request, employer=EMPLOYER, now=NOW)
            root = etree.fromstring(xml)
            assert root.xpath("string(//*[local-name()='nrInsc'])") == ISSUER[:8]
            assert len(proof) == 64
        bad = table_requests(profile)[1] | {"classification": "01"}
        with pytest.raises(Conflict, match="ESOCIAL_LOTATION_REVIEW_REQUIRED"):
            reviewed_xml(store, REVIEW_ADAPTER.validate_python(bad), employer=EMPLOYER, now=NOW)
    with database.payroll(scope("foreign"), "operator") as store:
        with pytest.raises(Conflict, match="STALE_PAYROLL_REFERENCE"):
            reviewed_xml(
                store,
                REVIEW_ADAPTER.validate_python(table_requests(profile)[0]),
                employer=EMPLOYER,
                now=NOW,
            )


def test_leave_uses_issued_receipt_and_identity(database, tmp_path):
    c = client_for(tmp_path / "owner", database)
    assert send(c, WORKER).status_code == 200
    assert send(c, LINK).status_code == 200
    assert call(c, issue(ILL, key="leave")).status_code == 200
    data = c.get(URL).json()
    (row,) = data["leave_sources"]
    assert "cpf" not in row and "name" not in row
    review = body(
        data["profile_sha256"],
        "S-2230",
        event_key=row["key"],
        receipt_sha256=row["digest"],
        cpf="52998224725",
        reason="03",
        last_day="2026-03-20",
        return_evidence="return-1",
    )
    with database.payroll(scope(), "operator") as store:
        request = REVIEW_ADAPTER.validate_python(review)
        xml, _ = reviewed_xml(store, request, employer=EMPLOYER, now=NOW)
        root = etree.fromstring(xml)
        assert root.xpath("string(//*[local-name()='dtIniAfast'])") == "2026-03-01"
        assert root.xpath("string(//*[local-name()='dtTermAfast'])") == "2026-03-20"
        assert root.xpath("string(//*[local-name()='matricula'])") == "C"
        for changed in (
            {"cpf": "11144477735"},
            {"receipt_sha256": "0" * 64},
            {"event_key": "missing"},
            {"last_day": "2026-03-21"},
            {"reason": "01"},
        ):
            with pytest.raises(Conflict):
                reviewed_xml(
                    store,
                    REVIEW_ADAPTER.validate_python(review | changed),
                    employer=EMPLOYER,
                    now=NOW,
                )


def test_reviewed_previews_official_gate(database, tmp_path, monkeypatch):
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    assert send(c, WORKER).status_code == 200
    assert send(c, LINK).status_code == 200
    assert call(c, issue(ILL, key="leave")).status_code == 200
    view = c.get(URL).json()
    (row,) = view["leave_sources"]
    requests = table_requests(view["profile_sha256"]) + [
        body(
            view["profile_sha256"],
            "S-2230",
            event_key=row["key"],
            receipt_sha256=row["digest"],
            cpf="52998224725",
            reason="03",
        ),
    ]
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
    assert c.post(PREVIEW, json=requests[0]).status_code == 403
    assert (
        c.post(
            PREVIEW,
            json=requests[0] | {"tenant_id": "other"},
            headers=headers,
        ).status_code
        == 422
    )
    if not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        monkeypatch.delenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE", raising=False)
        assert c.post(PREVIEW, json=requests[0], headers=headers).status_code == 503
        return
    from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

    for request in requests:
        response = c.post(PREVIEW, json=request, headers=headers)
        assert response.status_code == 200, response.text
        assert response.headers["X-NFCore-Mode"] == "simulation-preview-no-dispatch"
        assert response.headers["Cache-Control"] == "no-store"
        assert (
            configured_esocial_schemas()
            .validate(
                request["event"],
                response.content,
                employer=("1", ISSUER[:8]),
            )
            .xml_sha256
        )


def test_personnel_and_monthly_projections(database, tmp_path):
    from test_t23_department import ITEM
    from test_t24_payroll import JAN, LINE, PERSON, TERMS
    from test_t25_events import TERM

    from kordena_fiscal.application.monthly_payroll import Close, close

    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates
    from test_t28_portal import PREVIEW as rubric_endpoint
    from test_t28_portal import REVIEW as rubric_review

    from kordena_fiscal.application.esocial_archive import SyntheticPlan

    _, cert, _ = load_key_and_certificates(pfx, password)
    fixtures = {}
    plan = SyntheticPlan(
        os.urandom(32), database, fixtures, cert.fingerprint(hashes.SHA256()).hex()
    )
    database.initialize()
    c = client_for(tmp_path / "owner", database, vault, esocial_synthetic_plan=plan)
    simulated = {}

    def queue(data, response):
        key = response.headers["X-NFCore-Source-SHA256"]
        event = data.get("event", "S-1010")
        fixtures[key] = (event, tuple(simulated.values()))
        path = "/v1/portal/payroll/esocial/simulate?unit_id=unit&expected_source="
        result = c.post(path + key, json=data, headers=headers)
        assert result.status_code == 200, (event, result.text)
        assert result.json()["receipt"].startswith("simulated-esocial:")
        simulated[event] = key

    for record in (WORKER, LINK, ITEM, dict(ITEM, code="D", nature="9201", name="INSS")):
        assert send(c, record).status_code == 200
    assert call(c, issue(ILL, key="prior")).status_code == 200
    with database.payroll(scope(), "operator") as store:
        row = close(
            store,
            Close.model_validate(
                dict(
                    competence=JAN,
                    revision=0,
                    terms=TERMS,
                    pay=[dict(LINE, fixed=200000)],
                    people=[PERSON],
                    wages_paid=dict(month="2026-02-01", evidence="bank"),
                )
            ),
        )
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}

    def preview(data, tag, value):
        review = REVIEW_ADAPTER.validate_python(data)
        with database.payroll(scope(), "operator") as store:
            xml, proof = reviewed_xml(store, review, employer=EMPLOYER, now=NOW)
            assert len(proof) == 64
            assert etree.fromstring(xml).xpath(f"string(//*[local-name()='{tag}'])") == value
        if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
            response = c.post(PREVIEW, json=data, headers=headers)
            assert response.status_code == 200, (data["event"], response.text[:140])
            assert response.headers["X-NFCore-Source-SHA256"] == proof
            queue(data, response)

    def bound(key):
        view = c.get(URL).json()
        src = next(i for i in view["personnel_sources"] if i["event_key"] == key)
        assert "cpf" not in src
        return dict(
            cpf="52998224725",
            **{k: v for k, v in src.items() if k not in ("contract", "worker", "kind")},
        )

    profile = c.get(URL).json()["profile_sha256"]
    if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        company, site = table_requests(profile)
        for request in (company, rubric_review, site):
            path = PREVIEW if "event" in request else rubric_endpoint
            queue(request, c.post(path, json=request, headers=headers))
    person = bound("prior")
    admission = body(
        profile,
        "S-2200",
        **person,
        birth="1990-02-02",
        sex="M",
        race=1,
        education="07",
        born_in_brazil_and_brazilian=True,
        union_cnpj="11222333000181",
        ordinary_urban_clt_101_rgps_first_admission=True,
    )
    preview(admission, "nmTrab", WORKER["name"])
    month = dict(competence=JAN, payroll_digest=row["digest"])
    pay = dict(**person, **month, statement="M1", ordinary_clt_101_single_contract=True)
    earnings = body(
        profile, "S-1200", **pay, lotation="L1", table="DP", income_assessment=0, exposure=1,
        inss_rubric="D",
    )
    preview(earnings, "vrRubr", "2000.00")
    payment = body(profile, "S-1210", **pay, paid_on="2026-02-05", settlement_evidence="bank")
    preview(payment, "perApur", "2026-02")
    preview(body(profile, "S-1299", **month, no_other_periodic_events=True), "evtPgtos", "N")
    with database.payroll(scope(), "operator") as store:
        for bad in (
            payment | {"paid_on": "2026-01-05"},
            payment | {"settlement_evidence": "other"},
            earnings | {"payroll_digest": "0" * 64},
            earnings | {"inss_rubric": None},
            admission | {"cpf": "11144477735"},
            admission | {"worker_revision": 2},
        ):
            with pytest.raises(Conflict):
                reviewed_xml(store, REVIEW_ADAPTER.validate_python(bad), employer=EMPLOYER, now=NOW)
    preview(
        body(
            profile,
            "S-2230",
            event_key="prior",
            receipt_sha256=person["receipt_sha256"],
            cpf=person["cpf"],
            reason="03",
        ),
        "dtIniAfast",
        "2026-03-01",
    )
    assert send(c, dict(LINK, name="Analista"), 1).status_code == 200
    preview(
        body(
            profile,
            "S-2206",
            **bound("prior"),
            effective="2026-04-01",
            position="Analista",
            cbo="212405",
            ordinary_clt_101_rgps=True,
        ),
        "nmCargo",
        "Analista",
    )
    termination = issue(TERM, key="exit")
    termination["facts"]["contract_revision"] = 2
    assert call(c, termination).status_code == 200
    preview(
        body(profile, "S-2299", **bound("exit"), reason="02", alimony="0"), "dtDeslig", "2026-06-15"
    )

    if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        from kordena_fiscal.xml.esocial_schema import EVENTS

        # R1-FOLHA-020 events have their own journey in test_r1_folha_esocial_dp.py.
        assert set(simulated) == set(EVENTS) - {
            "S-1005", "S-1298", "S-2190", "S-2205", "S-2300", "S-2399",
            "S-2231", "S-2298", "S-2306", "S-2210", "S-2220", "S-2240",
            # R1-FOLHA-039: S-3000 has its own journey (test_r1_folha_operacional_b.py).
            "S-3000",
        }
        assert len(c.get(URL).json()["history"]) == 20


def test_encrypted_replay_and_scoped_mock_receipt(database, tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates

    from kordena_fiscal.application.esocial_archive import SyntheticPlan

    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    _, cert, _ = load_key_and_certificates(pfx, password)
    fixtures = {}
    plan = SyntheticPlan(
        os.urandom(32), database, fixtures, cert.fingerprint(hashes.SHA256()).hex()
    )
    database.initialize()
    c = client_for(tmp_path / "owner", database, vault, esocial_synthetic_plan=plan)
    view = c.get(URL).json()
    assert view["history"] == []
    request, child = table_requests(view["profile_sha256"])
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
    endpoint = "/v1/portal/payroll/esocial/simulate?unit_id=unit&expected_source="
    assert c.post(endpoint + "x", json=request).status_code == 403
    if not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        assert c.post(endpoint + "x", json=request, headers=headers).status_code == 503
        return

    def source(data):
        return c.post(PREVIEW, json=data, headers=headers).headers["X-NFCore-Source-SHA256"]

    parent, second = source(request), source(child)
    assert c.post(endpoint + parent, json=request, headers=headers).status_code == 409
    fixtures[parent] = ("company", ())
    fixtures[second] = ("site", (parent,))
    assert c.post(endpoint + second, json=child, headers=headers).status_code == 409
    # Lose the response after the durable enqueue. Replay must pick up the
    # stored XML, not mint another event identity or another receipt.
    from kordena_fiscal.application import esocial_archive

    def interrupted(*args, **kwargs):
        raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(esocial_archive, "isolated_esocial_simulation_worker", interrupted)
        assert c.post(endpoint + parent, json=request, headers=headers).status_code == 503
    (pending,) = c.get(URL).json()["history"]
    assert pending["status"] == "stored" and pending["receipt"] is None
    for key, data in ((parent, request), (second, child)):
        result = c.post(endpoint + key, json=data, headers=headers)
        assert result.status_code == 200, result.text
        assert result.json()["receipt"].startswith("simulated-esocial:")
        assert c.post(endpoint + key, json=data, headers=headers).json() == result.json()
    history = c.get(URL).json()["history"]
    assert [r["status"] for r in history] == ["simulated", "stored"] * 2
    assert len({r["xml_sha256"] for r in history}) == 2
    assert history[2]["xml_sha256"] == pending["xml_sha256"]
    updated = request | {"review": "revision-2"}
    third = source(updated)
    fixtures[third] = ("company", ())
    assert c.post(endpoint + third, json=updated, headers=headers).status_code == 200
    assert c.get(URL).json()["history"][0]["revision"] == 2
    assert c.post(endpoint + parent, json=request, headers=headers).status_code == 409
    assert c.post(endpoint + second, json=child, headers=headers).status_code == 409
    with database.payroll(scope("foreign"), "operator") as store:
        assert plan.history(store) == []
    with database.payroll(scope(), "operator") as store:
        for (encrypted,) in store.conn.execute("SELECT sealed FROM fm_dp_esocial"):
            assert b"eSocial" not in encrypted and ISSUER.encode() not in encrypted


def test_t23_admission_without_prior_receipt_and_variable_components(database, tmp_path):
    from test_t23_department import ITEM
    from test_t24_payroll import command

    from kordena_fiscal.application.monthly_payroll import Close, close

    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    for record in (
        WORKER,
        LINK,
        ITEM,
        dict(ITEM, code="D", nature="9201", name="INSS"),
        dict(ITEM, code="A", name="Complemento"),
    ):
        assert send(c, record).status_code == 200
    view = c.get(URL).json()
    (src,) = view["personnel_sources"]
    assert src["kind"] == "admission"

    def bound(row):
        return {k: v for k, v in row.items() if k not in ("contract", "worker", "kind")}

    profile = view["profile_sha256"]
    request = body(
        profile,
        "S-2200",
        **bound(src),
        cpf="52998224725",
        birth="1990-02-02",
        sex="M",
        race=1,
        education="07",
        born_in_brazil_and_brazilian=True,
        ordinary_urban_clt_101_rgps_first_admission=True,
        union_cnpj="11222333000181",
    )
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
    with database.payroll(scope(), "operator") as store:
        xml, _ = reviewed_xml(
            store, REVIEW_ADAPTER.validate_python(request), employer=EMPLOYER, now=NOW
        )
        assert WORKER["name"].encode() in xml
    if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        assert c.post(PREVIEW, json=request, headers=headers).status_code == 200
    assert call(c, issue(ILL, key="prior")).status_code == 200
    (current,) = c.get(URL).json()["personnel_sources"]
    facts = command()
    facts["pay"][0]["additional"] = 12345
    with database.payroll(scope(), "operator") as store:
        with pytest.raises(Conflict):
            reviewed_xml(store, REVIEW_ADAPTER.validate_python(request), employer=EMPLOYER, now=NOW)
        row = close(store, Close.model_validate(facts))
        earnings = body(
            profile,
            "S-1200",
            **bound(current),
            cpf="52998224725",
            statement="M1",
            ordinary_clt_101_single_contract=True,
            competence=facts["competence"],
            payroll_digest=row["digest"],
            lotation="L1",
            table="DP",
            income_assessment=0, exposure=1,
            inss_rubric="D",
        )
        for mapping in ({}, {"additional": "R"}, {"hourly": "A"}, {"additional": "missing"}):
            with pytest.raises(Conflict):
                reviewed_xml(
                    store,
                    REVIEW_ADAPTER.validate_python(earnings | {"component_rubrics": mapping}),
                    employer=EMPLOYER,
                    now=NOW,
                )
        earnings["component_rubrics"] = {"additional": "A"}
        xml, _ = reviewed_xml(
            store, REVIEW_ADAPTER.validate_python(earnings), employer=EMPLOYER, now=NOW
        )
        assert etree.fromstring(xml).xpath("//*[local-name()='vrRubr']/text()")[:2] == [
            "2000.00",
            "123.45",
        ]
    if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        assert c.post(PREVIEW, json=earnings, headers=headers).status_code == 200


@pytest.mark.parametrize("basis", ["multi", "bonus", "retroactive"])
def test_scoped_statements(database, tmp_path, basis):
    from test_t23_department import ITEM
    from test_t24_payroll import FEB, JAN, MAR, action, command
    from test_t25_events import FIRST, SECOND
    from test_t26_collective import A, run
    from test_t27_provisions import close

    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    for rec in [
        WORKER,
        LINK,
        ITEM,
        dict(ITEM, code="D", nature="9201"),
        dict(ITEM, code="B", nature="5001"),
        dict(ITEM, code="A", nature="9214"),
    ]:
        assert send(c, rec).status_code == 200
    if basis == "multi":
        assert send(c, dict(LINK, code="Z")).status_code == 200
    if basis == "bonus":
        assert call(c, issue(FIRST)).status_code == 200
        assert call(c, issue(SECOND, key="second")).status_code == 200
    months = (
        [JAN]
        if basis == "multi"
        else [JAN, FEB, MAR]
        if basis == "retroactive"
        else [f"2026-{i:02d}-01" for i in range(1, 13)]
    )
    for m in months:
        req = command(m)
        if basis == "multi":
            req["pay"].append(dict(req["pay"][0], contract="Z"))
        row = action(c, req)
        assert row.status_code == 200, row.text
    if basis == "retroactive":
        assert run(c, A, run(c).json()["digest"]).status_code == 200
    if basis != "multi":
        for m in months:
            close(c, m)
    view = c.get(URL).json()
    src = next(
        r
        for r in view["personnel_sources"]
        if r["event_key"] == ("second" if basis == "bonus" else "C")
    )
    data = body(
        view["profile_sha256"],
        "S-1200",
        **{k: v for k, v in src.items() if k not in ("contract", "worker", "kind")},
        cpf="52998224725",
        statement="M1",
        ordinary_clt_101_single_contract=basis != "multi",
        competence=months[-1],
        payroll_digest=row.json()["digest"],
        lotation="L1",
        table="DP",
        income_assessment=0, exposure=1,
        inss_rubric="D",
    )
    if basis == "multi":
        data.update(additional_contracts=["Z"])
        invalid = [dict(additional_contracts=x) for x in [[], ["C"], ["Z", "Z"], ["Y"]]]
    elif basis == "bonus":
        data.update(basis=basis, credit_rubric="B", advance_rubric="A")
        invalid = [dict(credit_rubric="D"), dict(advance_rubric=None)]
    else:
        data.update(
            basis=basis, credit_rubric="B", instrument=A["instrument"], agreement_date="2026-02-20"
        )
        invalid = [dict(instrument="missing"), dict(agreement_date="2026-04-01")]
    with database.payroll(scope(), "operator") as store:
        for patch in invalid:
            with pytest.raises(Conflict):
                reviewed_xml(
                    store, REVIEW_ADAPTER.validate_python(data | patch), employer=EMPLOYER, now=NOW
                )
        xml, _ = reviewed_xml(
            store, REVIEW_ADAPTER.validate_python(data), employer=EMPLOYER, now=NOW
        )
    root = etree.fromstring(xml)
    if basis == "multi":
        assert root.xpath("//*[local-name()='matricula']/text()") == ["C", "Z"]
        assert root.xpath("//*[local-name()='codRubr']/text()") == ["R", "D", "R"]
    elif basis == "bonus":
        assert root.findtext(".//{*}indApuracao") == "2"
        assert root.findtext(".//{*}perApur") == "2026"
        assert root.xpath("//*[local-name()='vrRubr']/text()")[:2] == ["3000.00", "1375.00"]
    else:
        assert root.findtext(".//{*}perRef") == "2026-01"
        assert root.findtext(".//{*}vrRubr") == "200.00"
        assert root.findtext(".//{*}tpAcConv") == "C"
    if os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        result = c.post(PREVIEW, json=data, headers={"X-CSRF-Token": c.cookies.get("nfcore_csrf")})
        assert result.status_code == 200, result.text[:180]
