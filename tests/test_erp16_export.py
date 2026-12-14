"""ERP-16 specimens are synthetic, not certified vendor models."""

import json
from dataclasses import replace
from datetime import date
from unittest.mock import MagicMock

import pytest
from test_t20_accounting_dossier import BUYER, MONTH, _dossier, _export, _fixture, _session
from test_t20_accounting_dossier import economy_database as economy_database
from test_t20_accounting_dossier import mapping as mapping

import kordena_fiscal.application.accounting_export as app
from kordena_fiscal.application.accounting_export import (
    AccountingExport,
    Batch,
    DossierReference,
    MappingAuthority,
    Model,
)
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.integrations.accounting_export import (
    Entry,
    ExportError,
    Layout,
    digest,
    prepare,
    reconcile,
)
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding

ROWS = (
    Entry("01", "2026-01-02", "001", "D", 103, "Ação"),
    Entry("01", "2026-01-02", "002", "C", 103, "Ação"),
)
EXAMPLE = "01;02/01/2026;001;D;1,03;Ação\r\n01;02/01/2026;002;C;1,03;Ação\r\n".encode()
PROFILE = Layout("fortes", "test-v1", "csv", "0001", digest(EXAMPLE))
MODEL = Model(PROFILE, PROFILE.fingerprint(), MONTH, ROWS, EXAMPLE)
SCOPE = ExecutionScope("tenant", "unit", FiscalEnvironment.HOMOLOGATION, "test", "fm-nfcore")
BATCH = Batch("instance", MONTH, ROWS)


def mapping_for(scope):
    b = ErpInstallationBinding(
        scope, "accounting", "fortes", "test-v1", "instance", "0001", BUYER.value, "1"
    )
    return MappingAuthority(lambda s, i: b, ((b, MODEL),))


@pytest.mark.parametrize(
    "product,mode",
    [
        ("dominio-pro", "txt"),
        ("alterdata-prosoft", "txt-1"),
        ("alterdata-prosoft", "txt-2"),
        ("questor", "nli-csv"),
        ("questor", "nli-txt"),
        ("fortes", "csv"),
    ],
)
def test_profile(product, mode):
    nli = b"synthetic" if product == "questor" else b""
    p = replace(PROFILE, product=product, mode=mode, nli_sha256=digest(nli) if nli else "")
    model = replace(MODEL, profile=p, pinned_layout=p.fingerprint(), nli=nli)
    model.verify()
    candidate = prepare(p, ROWS, MONTH, {"actor": "a"})
    assert candidate.content == EXAMPLE
    assert reconcile(p, ROWS, MONTH, candidate.content) == 103
    if product == "alterdata-prosoft":
        assert p.filename(candidate.approval_digest) == "CTBLCTOS0001.TXT"
    for changed in (EXAMPLE[:-1], EXAMPLE + EXAMPLE, EXAMPLE.replace(b"1,03", b"1,04")):
        with pytest.raises(ExportError):
            reconcile(p, ROWS, MONTH, changed)
    with pytest.raises(ExportError):
        replace(model, example_file=b"x").verify()
    with pytest.raises(ExportError):
        replace(model, nli=b"changed").verify()
    with pytest.raises(ExportError):
        replace(model, profile=replace(p, release="v2")).verify()


@pytest.mark.parametrize(
    "changes",
    [
        dict(cents=0),
        dict(cents=True),
        dict(cents=1.2),
        dict(cents=104),
        dict(cents=-1),
        dict(day="2026-02-01"),
        dict(day="2026-01-03"),
        dict(day="oops"),
        dict(side="C"),
        dict(group="02"),
        dict(account="002"),
        dict(memo="=cmd"),
        dict(memo=" X"),
        dict(memo="A\nB"),
        dict(memo="@x"),
        dict(memo="X" * 121),
    ],
)
def test_invalid(changes):
    with pytest.raises(ExportError):
        prepare(PROFILE, (replace(ROWS[0], **changes), ROWS[1]), MONTH, {})


@pytest.mark.parametrize(
    "changes",
    [
        dict(product="unknown"),
        dict(mode="txt"),
        dict(header=("a",)),
        dict(widths=(2,) * 6),
        dict(columns=("date",) * 6),
        dict(decimal="-"),
        dict(encoding="latin1"),
        dict(delimiter="/"),
        dict(company="../1"),
        dict(model_sha256="x"),
    ],
)
def test_bad_layout(changes):
    with pytest.raises(ExportError):
        replace(PROFILE, **changes).fingerprint()


def test_fixed_and_grouped():
    p = replace(
        PROFILE, product="dominio-pro", mode="txt", encoding="cp1252", widths=(2, 10, 3, 1, 4, 4)
    )
    assert prepare(p, ROWS, MONTH, {}).content == EXAMPLE.decode().replace(";", "").encode("cp1252")
    with pytest.raises(ExportError):
        prepare(replace(p, encoding="utf-8"), ROWS, MONTH, {})
    with pytest.raises(ExportError):
        prepare(p, ROWS * 2, MONTH, {})
    lines = (ROWS[0], replace(ROWS[1], cents=3), replace(ROWS[1], account="003", cents=100))
    p = replace(PROFILE, header=("Grupo", "Data", "Conta", "Tipo", "Valor", "Descrição"))
    assert reconcile(p, lines, MONTH, prepare(p, lines, MONTH, {}).content) == 103


@pytest.mark.parametrize("axis", ["tenant_id", "unit_id", "host_namespace", "environment"])
def test_isolation(axis):
    other = replace(
        SCOPE, **{axis: FiscalEnvironment.PRODUCTION if axis == "environment" else "other"}
    )
    assert mapping_for(SCOPE).resolve(other, BUYER.value, "instance") is None
    assert mapping_for(SCOPE).resolve(SCOPE, "other", "instance") is None


@pytest.mark.parametrize("status", ["approved", "stale", "rejected", "pending", "revoked"])
def test_annual(monkeypatch, status):
    service = MagicMock()
    store = MagicMock(scope_identity=SCOPE.identity_material)
    store.record.return_value = None
    human = MagicMock(tenant_id=SCOPE.tenant_id)
    human.account.account_id = "reviewer"
    service._scoped.return_value.__enter__.return_value = (store, BUYER, None, human, date.today())
    monkeypatch.setattr(
        app,
        "_current_subject",
        lambda *args: (BUYER, dict(snapshot={"version": 1}, result_digest="a")),
    )
    review = dict(
        status=status, latest=dict(event_digest="b"), subject_digest="c", current_version=1
    )
    monkeypatch.setattr(app, "project_review", lambda *args: review)
    root = AccountingExport(service, mapping_for(SCOPE))

    def run(batch=BATCH, **kw):
        return root.review("token", "csrf", SCOPE.unit_id, batch, **kw)

    if status != "approved":
        with pytest.raises(ExportError):
            run()
        return
    preview = run()
    assert preview.content is None
    with pytest.raises(ExportError):
        run(approve_digest=preview.approval_digest, returned_file=EXAMPLE)
    with pytest.raises(ExportError):
        run(replace(BATCH, entries=tuple(reversed(ROWS))), approve_digest=preview.approval_digest)
    result = run(approve_digest=preview.approval_digest)
    assert result.content == EXAMPLE and json.loads(result.manifest)["evidence"]["t13"] == "b"
    store.append_snapshot.assert_called_once()
    review["current_version"] = 2
    with pytest.raises(ExportError):
        run(approve_digest=preview.approval_digest)


def test_postgres_dossier(economy_database, mapping):
    db = economy_database
    scope, cmd, _ = _fixture(db, mapping)
    recovery, token, csrf = _session(db, scope)
    service = _dossier(db, recovery)
    source = service.candidates(token, csrf, scope.unit_id, MONTH)["source"]
    export = AccountingExport(service, mapping_for(scope))
    ref = DossierReference(cmd.finding_id, source["version"], source["digest"], "0" * 64)

    def run(reference, **kw):
        return export.review(token, csrf, scope.unit_id, replace(BATCH, dossier=reference), **kw)

    with pytest.raises(FiscalValidationError):
        run(ref)
    archive = _export(service, token, csrf, scope, cmd.finding_id, source)
    with pytest.raises(ExportError):
        run(ref)
    ref = replace(ref, archive_sha256=digest(archive))
    preview = run(ref)
    approved = run(ref, approve_digest=preview.approval_digest)
    assert approved.content == EXAMPLE
    for _ in range(2):
        assert run(ref, approve_digest=preview.approval_digest, returned_file=EXAMPLE) == approved
    with pytest.raises(ExportError):
        run(ref, approve_digest=preview.approval_digest, returned_file=b"x")
