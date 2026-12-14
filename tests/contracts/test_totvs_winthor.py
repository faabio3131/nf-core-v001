"""WinThor 31 internal customer journey."""

import pytest
from test_erp_credentials import ca_storage as ca_storage
from test_erp_credentials import db as db
from totvs_support import MODES, journey

from kordena_fiscal.integrations.totvs_sandbox import Profile, ReviewRequired
from kordena_fiscal.integrations.winthor_totvs import KEY, Adapter

PROFILE = Profile(
    KEY,
    "erp.example.test",
    "acct",
    "1",
    "31.0.1",
    "25",
    "a" * 64,
    "https://issuer.example.test",
    "synthetic-audience",
    "partners.read",
)


@pytest.mark.parametrize("mode", MODES)
def test_winthor(ca_storage, mode):
    assert Adapter.route(PROFILE, "123") == (
        "https://erp.example.test/api/wholesale/v1/customer/",
        {"customerId": "123"},
    )
    journey(
        ca_storage,
        Adapter,
        PROFILE,
        "123",
        dict(
            id=123,
            corporate=True,
            personIdentificationNumber="11.222.333/0001-81",
            name="Test",
            tradeName="Old",
        ),
        mode,
    )


@pytest.mark.parametrize("invalid", ["0", "001", "12.3", "1&x=3", "9999999999", "1/2"])
def test_winthor_rejects_invalid_customer(invalid):
    with pytest.raises(ReviewRequired):
        Adapter.route(PROFILE, invalid)
