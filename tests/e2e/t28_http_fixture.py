"""Synthetic issuer and trusted source for the isolated HTTPS browser test."""

import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates

from kordena_fiscal.application.esocial_archive import SyntheticPlan
from kordena_fiscal.application.esocial_reviewed import (
    REVIEW_ADAPTER,
    profile_reference,
    reviewed_xml,
)
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault


def sandbox(portal, database, scope, folder):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from test_t28_portal import synthetic_a1
    from test_t28_reviewed_events import EMPLOYER, table_requests

    database.initialize()
    original = portal.payroll_employer
    portal.payroll_employer = lambda requested: (
        EMPLOYER if requested.identity_material == scope.identity_material else original(requested)
    )
    vault = EncryptedA1Vault(directory=folder / "synthetic-vault", master_key=os.urandom(32))
    pfx, password = synthetic_a1()
    vault.provision(scope=scope, issuer_cnpj=EMPLOYER[0], pkcs12_bytes=pfx, password=password)
    _, cert, _ = load_key_and_certificates(pfx, password)
    with database.payroll(scope, "fixture") as store:
        review = table_requests(profile_reference(store, EMPLOYER))[0]
        _, source = reviewed_xml(
            store, REVIEW_ADAPTER.validate_python(review), employer=EMPLOYER, now=datetime.now(UTC)
        )
    return (
        portal,
        vault,
        SyntheticPlan(
            os.urandom(32),
            database,
            {source: ("company", ())},
            cert.fingerprint(hashes.SHA256()).hex(),
        ),
    )
