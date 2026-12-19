"""ERP-12C SAP Business One internal OData v4 contract."""

from __future__ import annotations

import re
from typing import Any

from kordena_fiscal.domain import Cnpj, Cpf
from kordena_fiscal.integrations.erp_registry import ErpConnectorKey
from kordena_fiscal.integrations.sap_odata import Deployment, Installation, Review

KEY = ErpConnectorKey("sapb1", "SAP Business One", "10.0")
BASE = "/b1s/v2/BusinessPartners"


class Adapter(Installation):
    _provider_key = KEY
    _schema = "nfcore.sapb1-installation/v1"
    _namespace = "sapb1"
    source = "854d028797cf387600625952a4ae67aca031fb1dbf61260cd66d19f6a3259393"
    manifest = "7569503ffb6c5e027bc42590f2665c266bbc768723a8f85b4abaf2aaeaacc868"
    kind = "partner"
    entity_set = "BusinessPartners"
    method = "service-layer-session"
    edit_field = "CardForeignName"
    limit = 100
    requirements = {
        "BusinessPartners": {
            "CardCode": "Edm.String",
            "CardName": "Edm.String",
            "FederalTaxID": "Edm.String",
            "CardForeignName": "Edm.String",
        }
    }

    @classmethod
    def path(cls, profile: Deployment, identifier: str) -> str:
        profile.validate()

        if (
            profile.release != "10.0"
            or profile.edition not in {"HANA", "SQLServer"}
            or not re.fullmatch(r"FP2405-PL[0-9]{2}", profile.build)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,50}", identifier)
            or not re.fullmatch(r"[1-9][0-9]{0,8}", profile.branch)
        ):
            raise Review("Require Business One FP2405 and exact CompanyDB branch")
        return f"{BASE}('{identifier}')"

    @classmethod
    def facts(
        cls, row: dict[str, Any], profile: Deployment, identifier: str, competence: str
    ) -> dict[str, Any]:
        cls.path(profile, identifier)
        if (
            row.get("CardCode") != identifier
            or row.get("CardType") != "cCustomer"
            or not isinstance(row.get("CardName"), str)
            or not row["CardName"].strip()
            or not isinstance(row.get("FederalTaxID"), str)
            or not isinstance(row.get("CardForeignName"), str)
        ):
            raise Review("Incomplete or foreign business partner")
        tax_id = row["FederalTaxID"]
        if not re.fullmatch(
            r"(?:[0-9]{11}|[0-9]{14}|[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|"
            r"[0-9]{2}\.[0-9]{3}\.[0-9]{3}/[0-9]{4}-[0-9]{2})",
            tax_id,
        ):
            raise Review("Brazilian partner document required")
        document = re.sub(r"[./-]", "", tax_id)
        (Cnpj if len(document) == 14 else Cpf)(document)
        return {
            "role": "customer",
            "name": row["CardName"].strip(),
            "document": {"kind": "cnpj" if len(document) == 14 else "cpf", "value": document},
        }
