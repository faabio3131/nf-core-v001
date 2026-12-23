import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from zipfile import ZipFile

import pytest
from test_bling_canonical import mapping as mapping_fixture
from test_t14_authorized_issuance import economy_database as economy_fixture
from test_t15_historical_audit import _setup
from test_t19_recovery_lifecycle import _session
from test_t20_accounting_dossier import _dossier
from test_t23_department import ITEM, LINK, WORKER, client_for, send
from test_t24_payroll import JAN
from test_t26_collective import month
from test_t27_provisions import close
from test_t29_obligations import commit, facts

from kordena_fiscal.application.dossier_library import DossierLibrary
from kordena_fiscal.application.payroll_recovery import execute
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.tax.payroll_recovery import Audit, evaluate

mapping = mapping_fixture
economy_database = economy_fixture
CNPJ = "12345678000195"
PERIOD = date.fromisoformat(JAN)


def seal(raw):
    pay = raw["payment"]
    pay.pop("proof_sha256", None)
    pay["proof_sha256"] = hashlib.sha256(
        json.dumps(pay, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return raw


def data():
    return seal(
        dict(
            competence=JAN,
            valuation="2026-03-15",
            policy=dict(
                effective_from=JAN,
                effective_to="2026-12-31",
                rat_bps=100,
                fap_10000=10000,
                fap_review="fap",
                legal_review="parecer",
                cprb_review="cprb",
                headcount=dict(
                    term="termo",
                    averages=[
                        dict(year=2024, average_x100=1000, evidence="a24"),
                        dict(year=2025, average_x100=1000, evidence="a25"),
                    ],
                ),
                exclusions=[],
            ),
            payment=dict(
                receipt="darf1",
                cnpj=CNPJ,
                competence=JAN,
                paid_on="2026-02-10",
                employer_cents=46000,
            ),
        )
    )


@pytest.fixture
def setup(economy_database, mapping, monkeypatch, tmp_path):
    db = economy_database
    scope = _setup(db, mapping, Cnpj(CNPJ))
    role = os.environ["NFCORE_ECONOMY_RUNTIME_ROLE"]
    db.initialize_payroll(role)
    monkeypatch.setenv("NFCORE_PAYROLL_RUNTIME_ROLE", role)
    c = client_for(tmp_path, db)
    for item in (WORKER, LINK, ITEM):
        assert send(c, item).status_code == 200
    month(c)
    close(c)
    commit(c, facts())
    recovery, token, csrf = _session(db, scope)
    return _dossier(db, recovery), token, csrf, scope.unit_id, PERIOD


def test_accounting(setup):
    raw = data()
    preview = execute(*setup, "preview", dict(audit=raw))
    assert preview["principal_cents"] == 24000 and preview["adjustment_cents"] == 240
    select = dict(finding_id=preview["finding_id"], review="checked")
    body = dict(audit=raw, selection=select)
    with ThreadPoolExecutor(2) as pool:
        entries = list(pool.map(lambda _: execute(*setup, "post", body), range(2)))
    assert sorted(item["replay"] for item in entries) == [False, True]
    assert execute(*setup, "preview", dict(audit=raw))["active_lots"] == [select["finding_id"]]
    lib = DossierLibrary(setup[0])
    (item,) = lib.page(*setup[1:], 0)["items"]
    archive = lib.select(*setup[1:], item["dossier_id"], 1, item["digest"], action="download")
    with ZipFile(BytesIO(archive)) as z:
        assert {"fontes/folha.json", "dossie.pdf", "memoria.xlsx", "manifesto.json"} <= set(
            z.namelist()
        )
    result = execute(*setup, "reverse", select)
    assert result["balances"]["reversed"] == dict(principal_cents=24000, selic_cents=240)
    assert execute(*setup, "reverse", select)["replay"]
    assert len(lib.page(*setup[1:], 0)["items"]) == 2
    with pytest.raises(FiscalValidationError):
        execute(*setup, "post", body)


def test_components():
    raw = data()

    def run():
        return evaluate(
            Audit.model_validate(raw),
            CNPJ,
            dict(
                request=dict(
                    competence=JAN,
                    terms=dict(cpp_bps=2000, rat_bps=200, fap_10000=15000),
                    pay=[dict(contract="C", rubric="R")],
                ),
                result=dict(
                    totals=dict(cpp=40000, rat=6000),
                    lines={"C": dict(gross=200000, additional=10000)},
                ),
            ),
            dict(cnpj=CNPJ, competence=JAN, payroll=dict(cpp=40000, rat=6000)),
            {"C": "clt"},
            date(2026, 12, 15),
        )

    raw["policy"]["exclusions"] = [dict(contract="C", rubric="R", amount=10000, evidence="review")]
    assert run()["corrected_cents"] == 20900
    raw["payment"]["employer_cents"] = 20900
    seal(raw)
    assert run()["status"] == "no_excess"
    raw["payment"]["employer_cents"] = 46000
    raw["valuation"] = "2026-12-01"
    seal(raw)
    assert run()["adjustment_cents"] == 2741
    assert sum(m["basis_points"] for m in run()["rate_memory"]) == 1092
    raw["policy"]["effective_from"] = "2026-02-01"
    with pytest.raises(ValueError):
        run()
    raw["policy"]["effective_from"] = JAN
    del raw["payment"]
    assert run()["status"] == "payment_missing"
    raw["policy"]["exclusions"][0]["amount"] = 10001
    with pytest.raises(ValueError):
        run()


def test_rollback_stale_and_duplicate(setup, monkeypatch):
    from kordena_fiscal.application import payroll_recovery as service

    raw = data()
    preview = execute(*setup, "preview", dict(audit=raw))
    selection = dict(finding_id=preview["finding_id"], review="valid")

    def post():
        return execute(*setup, "post", dict(audit=raw, selection=selection))

    with monkeypatch.context() as m:

        def fail(*_args):
            raise RuntimeError("synthetic failure")

        m.setattr(service, "_persist", fail)
        with pytest.raises(RuntimeError, match="synthetic failure"):
            post()
    raw["policy"]["fap_10000"] = 15000
    with pytest.raises(FiscalValidationError):
        post()
    raw["policy"]["fap_10000"] = 10000
    assert not post()["replay"]
    raw["policy"]["legal_review"] = "other"
    selection["finding_id"] = execute(*setup, "preview", dict(audit=raw))["finding_id"]
    with pytest.raises(FiscalValidationError):
        post()
    raw["payment"]["employer_cents"] = 1
    with pytest.raises(ValueError):
        execute(*setup, "preview", dict(audit=raw))


def test_http(setup):
    from datetime import UTC, datetime

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from kordena_fiscal.cognitive.api import create_cognitive_router
    from kordena_fiscal.web.portal_api import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE

    service, token, _, unit, _ = setup
    account = service.identity.authenticate_session(
        session_token=token, now=service.clock()
    ).account
    issued = service.identity.issue_session(account, now=datetime.now(UTC))
    live = type(service)(service.db, service.identity, service.step_up)
    app = FastAPI()
    app.include_router(create_cognitive_router(service.identity, None, None, dossier_service=live))
    url = "/v1/portal/cognitive/economy/payroll-recovery/"
    body = dict(unit_id=unit, environment="homologation", competence=JAN, audit=data())
    with TestClient(app) as client:

        def send(op="preview", **changes):
            return client.post(url + op, json=body | changes)

        assert send().status_code == 401
        client.cookies.set(SESSION_COOKIE, issued.session_token)
        client.cookies.set(CSRF_COOKIE, issued.csrf_token)
        assert send().status_code == 403
        client.headers[CSRF_HEADER] = issued.csrf_token
        assert send(unit_id="other").status_code == 403
        assert send(environment="production").status_code == 403
        assert send(tenant_id="other").status_code == 400
        assert send(principal_cents=100).status_code == 409
        result = send()
        assert result.status_code == 200, result.text
        assert result.headers["cache-control"] == "no-store" and "income" not in result.text
        assert (
            send(
                "post", selection=dict(finding_id=result.json()["finding_id"], review="test")
            ).status_code
            == 200
        )


def test_new_obligation_requires_new_preview(setup, tmp_path):
    raw = data()
    prior = execute(*setup, "preview", dict(audit=raw))
    owner = client_for(tmp_path / "second", setup[0].db)
    commit(owner, dict(facts(), review="reconciled-again"))
    with pytest.raises(FiscalValidationError):
        execute(
            *setup,
            "post",
            dict(audit=raw, selection=dict(finding_id=prior["finding_id"], review="a")),
        )
    current = execute(*setup, "preview", dict(audit=raw))
    assert current["finding_id"] != prior["finding_id"]
    assert current["active_lots"] == []


def test_no_accountant_or_mfa(setup):
    from test_t28_portal import scope

    from kordena_fiscal.application.accounting_dossier import DossierAuthorityError
    from kordena_fiscal.security.human_identity import PortalRole

    db = setup[0].db
    for role, mfa in [(PortalRole.OWNER, True), (PortalRole.ACCOUNTANT, False)]:
        service, token, csrf = _session(db, scope(), role=role, step_up=mfa)
        with pytest.raises(DossierAuthorityError):
            execute(
                _dossier(db, service), token, csrf, "unit", PERIOD, "preview", dict(audit=data())
            )


def test_december_sicalc_reference():
    from kordena_fiscal.tax.tax_recovery import DECEMBER_VERSION, federal_interest

    for number, expected in enumerate(
        (1192, 1092, 971, 862, 755, 643, 521, 412, 304, 197, 100, 0), 1
    ):
        interest, _ = federal_interest(
            10000, date(2026, number, 1), date(2026, 12, 16), version=DECEMBER_VERSION
        )
        assert interest == expected
    assert federal_interest(10000, PERIOD, date(2027, 1, 1), version=DECEMBER_VERSION) is None
    assert federal_interest(10000, PERIOD, date(2026, 12, 1)) is None
