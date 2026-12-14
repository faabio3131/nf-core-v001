"""Protheus CRM, not a live deployment."""

import pytest
from test_erp_credentials import ca_storage as ca_storage
from test_erp_credentials import db as db
from totvs_support import MODES, journey

from kordena_fiscal.integrations.protheus_totvs import KEY, Adapter
from kordena_fiscal.integrations.totvs_sandbox import Profile


@pytest.mark.parametrize("mode", MODES)
def test_protheus(ca_storage, mode):
    profile = Profile(
        KEY,
        "erp.example.test",
        "acct",
        "01",
        "12.1.2510.1",
        "CRM",
        "a" * 64,
        "https://issuer.example.test",
        "synthetic-audience",
        "partners.read",
    )
    assert Adapter.route(profile, "ABC123") == (
        "https://erp.example.test/rest/api/crm/v1/customerVendor/1/ABC12301",
        {},
    )
    journey(
        ca_storage,
        Adapter,
        profile,
        "ABC123",
        dict(code="ABC123", branchId="01", type=1, name="Test", shortName="Old"),
        mode,
    )
