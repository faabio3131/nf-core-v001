"""R1-FOLHA-051: encerramento da retificação dos recibos com a dobra antiga.

Fundamento do encerramento (decisão do proprietário de 18/12/2026, com evidência no código):
o NFCore V1 não tem clientes ativos e a folha nunca roda fora de homologação. Estes testes
mantêm verdadeiras as três condições que sustentam o encerramento. Se alguma deixar de valer,
a 051 tem de ser reaberta.
"""

import os
import re
from pathlib import Path

import pytest
from test_t25_events import V, result

from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.application.payroll_obligations import _vacation_double_reviewed

ROOT = Path(__file__).resolve().parents[1]
OPT_IN = re.compile(r"initialize_payroll|NFCORE_PAYROLL_RUNTIME_ROLE")


def test_payroll_store_refuses_every_environment_but_homologation(monkeypatch):
    from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
    from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase

    dsn = os.getenv("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("R1-FOLHA-051 requires isolated PostgreSQL")
    from support.t23_database import isolated_payroll

    with isolated_payroll(dsn) as db:
        assert isinstance(db, PostgresFiscalDatabase)
        scope = ExecutionScope("tenant", "unit", FiscalEnvironment.PRODUCTION, "trace", "fm-nfcore")
        with pytest.raises(RuntimeError, match="Payroll unavailable"):
            with db.payroll(scope, "operator"):
                pass


def test_no_deploy_path_enables_the_payroll_module():
    """A folha é módulo opt-in: nenhum script de implantação cria o esquema nem liga o papel."""
    hits = []
    for folder in ("deploy", "scripts", ".github"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in {".sh", ".py", ".yml", ".yaml", ".toml", ".env"}:
                if OPT_IN.search(path.read_text(errors="ignore")):
                    hits.append(str(path.relative_to(ROOT)))
    assert hits == []


def test_new_receipts_never_carry_the_legacy_dobra_line():
    r = result(dict(V, acquisition="2024-01-01"))
    assert "Dobra e terço" not in r["credits"]
    assert r["credits"]["Dobra de férias"] == 300000
    assert r["details"]["IRRF da dobra"] == "Incide (SD Cosit nº 1/2009)"
    # O recibo antigo de homologação continua preservado e recusado no fechamento.
    with pytest.raises(Conflict, match="VACATION_DOUBLE_IRRF_REVIEW"):
        _vacation_double_reviewed({"credits": {"Dobra e terço": 400000}})
