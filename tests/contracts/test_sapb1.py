import pytest
from sap_support import MODES, journey
from test_erp_credentials import ca_storage as ca_storage
from test_erp_credentials import db as db

from kordena_fiscal.integrations.sapb1 import KEY, Adapter


@pytest.mark.parametrize("mode", MODES)
def test_sapb1(ca_storage, mode):
    journey(
        ca_storage,
        Adapter,
        KEY,
        ("COMPANY", "1", "10.0", "FP2405-PL01", "HANA"),
        "C1",
        dict(
            CardCode="C1",
            CardType="cCustomer",
            CardName="Example",
            FederalTaxID="11222333000181",
            CardForeignName="Old",
        ),
        mode,
    )
