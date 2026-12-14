"""ERP-12B. TOTVS Protheus 12.1.2510. Internal customer contract only."""

from __future__ import annotations

import re
from typing import Any

from kordena_fiscal.integrations.erp_registry import ErpConnectorKey
from kordena_fiscal.integrations.totvs_sandbox import Installation, Profile, Proof, ReviewRequired

KEY = ErpConnectorKey("protheus", "TOTVS Protheus", "12.1.2510")


class Adapter(Installation):
    _provider_key = KEY
    _namespace = "protheus"
    _schema = "nfcore.protheus-installation/v1"
    resource = "protheus"
    manifest = "7877de77720df7c365fabd3946a2314d9cc88bfae4937fbd862aeb5fcedadd3e"
    source = "6b3937af447bc2046645122c6bdb1000b26bc10f13b2041b13d75ad5a4a9ac8e"
    verb = "PUT"
    alias = "shortName"
    return_fields = frozenset({"code","branchId","name","type","shortName"})
    limit = 20

    @classmethod
    def route(cls, profile: Profile, customer: str) -> tuple[str, dict[str, str]]:
        profile.fingerprint()
        if profile.key != KEY or profile.module != "CRM":
            raise ReviewRequired("Wrong module or version")

        if (
            not re.fullmatch(r"[A-Z0-9]{6}", customer)
            or not re.fullmatch(r"[0-9]{2}", profile.branch)
            or not re.fullmatch(r"12[.]1[.]2510[.][0-9]+", profile.build)
        ):
            raise ReviewRequired("Expected pinned Protheus build and code/store")
        return (
            f"https://{profile.hostname}/rest/api/crm/v1/customerVendor/1/{customer}{profile.branch}",
            {},
        )

    @classmethod
    def customer(cls, row: dict[str, Any], proof: Proof) -> str:
        if (
            row.get("code") != proof.customer
            or row.get("branchId") != proof.profile.branch
            or type(row.get("type")) is not int
            or row["type"] != 1
            or not isinstance(row.get("name"), str)
        ):
            raise ReviewRequired("Customer/store mismatch")
        return str(row["name"])
