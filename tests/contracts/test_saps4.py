import pytest
from sap_support import MODES, journey
from test_erp_credentials import ca_storage as ca_storage
from test_erp_credentials import db as db

from kordena_fiscal.integrations.saps4 import KEY, Adapter


@pytest.mark.parametrize("mode", MODES + ["basis"])
def test_saps4(ca_storage, mode):
    journey(
        ca_storage,
        Adapter,
        KEY,
        ("1000", "1100", "2025.FPS01", "2025-FPS01-01", "PrivateEdition"),
        "123",
        dict(
            SalesOrder="123",
            SalesOrderType="OR",
            SalesOrganization="1100",
            TransactionCurrency="BRL",
            SalesOrderDate="2026-12-14",
            SoldToParty="C1",
            PurchaseOrderByCustomer="Old",
            TotalNetAmount="20.00",
            _Item=[
                dict(
                    SalesOrder="123",
                    SalesOrderItem="10",
                    Material="P1",
                    RequestedQuantityISOUnit="EA",
                    TransactionCurrency="BRL",
                    RequestedQuantity="2",
                    NetAmount="20.00",
                )
            ],
        ),
        mode,
    )
