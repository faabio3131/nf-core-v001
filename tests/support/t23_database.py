from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
from psycopg import sql

from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase


@contextmanager
def isolated_payroll(dsn):
    name = "dp_" + uuid4().hex
    role = "app_" + name
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
        uri = urlsplit(dsn)
        args = dict(parse_qsl(uri.query), options="-c search_path=" + name)
        db = PostgresFiscalDatabase(
            urlunsplit(uri._replace(query=urlencode(args, quote_via=quote)))
        )
        try:
            db.initialize_payroll(role)
            db.initialize_payroll(role)
            with patch.dict("os.environ", NFCORE_PAYROLL_RUNTIME_ROLE=role):
                yield db
        finally:
            db.close()
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
