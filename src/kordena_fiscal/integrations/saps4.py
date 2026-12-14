"""ERP-12C SAP S4HANA internal OData v4 contract."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, localcontext
from typing import Any

from kordena_fiscal.integrations.erp_registry import ErpConnectorKey
from kordena_fiscal.integrations.sap_odata import Deployment, Installation, Review

KEY = ErpConnectorKey("saps4", "SAP S4HANA", "2025.FPS01")
BASE = "/sap/opu/odata4/sap/api_salesorder/srvd_a2x/sap/salesorder/0001/SalesOrder"


class Adapter(Installation):
    _provider_key = KEY
    _schema = "nfcore.saps4-installation/v1"
    _namespace = "saps4"
    source = "6cd4991d7ca4e6dba175f1a432510bf2495071bf199667ba5f547bd9951fc5fb"
    manifest = "a1790933a3f7928015fe985b1fa9a3c456387547689e92852b1423125c82ba64"
    kind = "sale"
    entity_set = "SalesOrder"
    method = "a2x-communication"
    edit_field = "PurchaseOrderByCustomer"
    limit = 35
    requirements = {
        "SalesOrder": {
            "SalesOrder": "Edm.String",
            "SalesOrderType": "Edm.String",
            "SalesOrganization": "Edm.String",
            "SoldToParty": "Edm.String",
            "TransactionCurrency": "Edm.String",
            "PurchaseOrderByCustomer": "Edm.String",
            "SalesOrderDate": "Edm.Date",
            "TotalNetAmount": "Edm.Decimal",
        },
        "SalesOrderItem": {
            "SalesOrder": "Edm.String",
            "SalesOrderItem": "Edm.String",
            "Material": "Edm.String",
            "RequestedQuantityISOUnit": "Edm.String",
            "TransactionCurrency": "Edm.String",
            "RequestedQuantity": "Edm.Decimal",
            "NetAmount": "Edm.Decimal",
        },
    }

    @classmethod
    def path(cls, profile: Deployment, identifier: str) -> str:
        profile.validate()

        if (
            profile.release != "2025.FPS01"
            or profile.edition not in {"OnPremise", "PrivateEdition"}
            or not re.fullmatch("2025-FPS01-[0-9]{2}", profile.build)
            or not re.fullmatch("[0-9]{1,10}", identifier)
            or int(identifier) == 0
            or not re.fullmatch("[A-Z0-9]{4}", profile.branch)
            or not re.fullmatch("[A-Z0-9]{4}", profile.account)
        ):
            raise Review("Unsupported sales order communication profile")
        return f"{BASE}('{identifier}')"

    @classmethod
    def facts(
        cls, row: dict[str, Any], profile: Deployment, identifier: str, competence: str
    ) -> dict[str, Any]:
        cls.path(profile, identifier)
        if (
            row["SalesOrder"] != identifier
            or row["SalesOrganization"] != profile.branch
            or row["SalesOrderType"] != "OR"
            or row["TransactionCurrency"] != "BRL"
            or date.fromisoformat(row["SalesOrderDate"]).strftime("%Y-%m") != competence
            or not isinstance(row["SoldToParty"], str)
            or not row["SoldToParty"].strip()
            or not isinstance(row["PurchaseOrderByCustomer"], str)
            or not isinstance(row["_Item"], list)
            or not 1 <= len(row["_Item"]) <= 100
        ):
            raise Review("Unverified standard BRL sales order")
        lines = []
        seen = set()
        for v in row["_Item"]:
            if (
                not isinstance(v, dict)
                or v["SalesOrder"] != identifier
                or v["TransactionCurrency"] != "BRL"
                or not isinstance(v["SalesOrderItem"], str)
                or not re.fullmatch("[0-9]{1,6}", v["SalesOrderItem"])
                or int(v["SalesOrderItem"]) in seen
                or int(v["SalesOrderItem"]) == 0
                or not isinstance(v["Material"], str)
                or not v["Material"].strip()
                or not re.fullmatch("[A-Z0-9]{2,3}", v["RequestedQuantityISOUnit"])
            ):
                raise Review("Unverified sales order line")
            seen.add(int(v["SalesOrderItem"]))
            qty = number(v["RequestedQuantity"])
            net = number(v["NetAmount"])
            if qty <= 0 or net <= 0:
                raise Review("Nonpositive quantity or net amount")
            with localcontext() as ctx:
                ctx.prec = 60
                price = net / qty
                if price != price.quantize(Decimal("0.00000001")) or price * qty != net:
                    raise Review("Non-exact unit value")
            lines.append(
                {
                    "line_id": v["SalesOrderItem"],
                    "product_external_id": v["Material"],
                    "quantity": format(qty, "f"),
                    "unit": v["RequestedQuantityISOUnit"],
                    "unit_price": format(price, "f"),
                    "gross_minor": minor(net),
                }
            )
        total = minor(number(row["TotalNetAmount"]))
        if sum(x["gross_minor"] for x in lines) != total:
            raise Review("Partial or unreconciled sales order")
        return {
            "partner_external_id": row["SoldToParty"],
            "currency": "BRL",
            "payment_external_ids": [],
            "lines": lines,
            "totals": {
                "items_minor": total,
                "discount_minor": 0,
                "other_minor": 0,
                "freight_minor": 0,
                "total_minor": total,
            },
        }


def number(v: object) -> Decimal:
    if type(v) not in {int, str, Decimal} or not re.fullmatch(
        r"[0-9]{1,12}(?:\.[0-9]{1,8})?", str(v)
    ):
        raise Review("Unsupported SAP decimal")
    return Decimal(str(v))


def minor(v: Decimal) -> int:
    if v * 100 != int(v * 100):
        raise Review("Fractional cents")
    return int(v * 100)
