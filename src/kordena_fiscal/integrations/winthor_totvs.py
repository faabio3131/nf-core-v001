"""ERP-12B. TOTVS WinThor 31. Internal customer contract only."""

from __future__ import annotations

import re
from typing import Any

from kordena_fiscal.integrations.erp_registry import ErpConnectorKey
from kordena_fiscal.integrations.totvs_sandbox import Installation, Profile, Proof, ReviewRequired

KEY = ErpConnectorKey("winthor", "TOTVS WinThor", "31")


class Adapter(Installation):
    _provider_key = KEY
    _namespace = "winthor"
    _schema = "nfcore.winthor-installation/v1"
    resource = "winthor"
    manifest = "0a5d2e813c563fbda10e52c5a5c437d2da008ee14bda14cfbd9297b41924ff33"
    source = "b0a6439268c307a0e407bb2dbd9925f3cdb36f28a91f3e983863411d6b07fa95"
    verb = "POST"
    alias = "tradeName"
    return_fields = frozenset(
        {"id", "name", "corporate", "personIdentificationNumber", "tradeName"}
    )
    limit = 40

    @classmethod
    def route(cls, profile: Profile, customer: str) -> tuple[str, dict[str, str]]:
        profile.fingerprint()
        if profile.key != KEY or profile.module != "25":
            raise ReviewRequired("Wrong module or version")

        if (
            not re.fullmatch(r"[1-9][0-9]{0,8}", customer)
            or not re.fullmatch(r"[1-9][0-9]{0,3}", profile.branch)
            or not re.fullmatch(r"31[.][0-9]+[.][0-9]+", profile.build)
        ):
            raise ReviewRequired("Expected pinned WinThor build, branch and customer")
        return f"https://{profile.hostname}/api/wholesale/v1/customer/", {"customerId": customer}

    @classmethod
    def customer(cls, row: dict[str, Any], proof: Proof) -> str:
        if (
            type(row.get("id")) not in {str, int}
            or str(row["id"]) != proof.customer
            or not isinstance(row.get("name"), str)
            or row.get("corporate") is not (len(proof.document) == 14)
            or not isinstance(row.get("personIdentificationNumber"), str)
            or re.sub(r"[./-]", "", row["personIdentificationNumber"]) != proof.document
        ):
            raise ReviewRequired("WinThor customer proof mismatch")
        return str(row["name"])
