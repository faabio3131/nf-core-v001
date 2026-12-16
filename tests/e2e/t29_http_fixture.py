"""Dedicated loopback payroll, independent of T23 and T28 browser state."""

import sys
from pathlib import Path


def seed(portal, database, scope):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from test_t23_department import ITEM, LINK, WORKER
    from test_t24_payroll import command
    from test_t27_provisions import T
    from test_t29_obligations import facts

    from kordena_fiscal.application.monthly_payroll import Close, close
    from kordena_fiscal.application.payroll import Command
    from kordena_fiscal.application.payroll_obligations import Review, process
    from kordena_fiscal.application.payroll_provisions import Statement
    from kordena_fiscal.application.payroll_provisions import process as provision

    employer = ("12345678000195", "Empresa de teste", "1234567")
    portal.payroll_employer = lambda target: (
        employer if target.identity_material == scope.identity_material else None
    )
    with database.payroll(scope, "fixture") as store:
        for record in (WORKER, LINK, ITEM):
            store.write(
                record["category"],
                record["code"],
                0,
                Command.model_validate(dict(record=record, revision=0)),
            )
        for i in range(1, 13):
            m = f"2026-{i:02d}-01"
            close(store, Close.model_validate(command(m)))
            req = Statement.model_validate(dict(T, competence=m))
            preview = provision(store, req, commit=False)
            provision(
                store, req.model_copy(update={"preview_digest": preview["digest"]}), commit=True
            )
            if i < 12:
                review = Review.model_validate(facts(m))
                row = process(store, review, employer[0], commit=False)
                process(
                    store,
                    review.model_copy(update={"preview_digest": row["digest"]}),
                    employer[0],
                    commit=True,
                )
