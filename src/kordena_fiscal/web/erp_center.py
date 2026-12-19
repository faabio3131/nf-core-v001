"""Public contract projection. No installation claims or raw ERP responses."""

from __future__ import annotations

from kordena_fiscal.integrations import (
    contaazul_v1,
    odoo19,
    olist_v3,
    omie_v1,
    protheus_totvs,
    sapb1,
    saps4,
    winthor_totvs,
)
from kordena_fiscal.integrations.accounting_export import FORMATS

LABELS = {
    "read-company": "Empresas",
    "read-partner": "Parceiros",
    "read-payment": "Pagamentos",
    "read-product": "Produtos",
    "read-sale": "Pedidos",
    "mirror-nfe-sandbox": "Espelho NF-e simulado",
}


def contracts() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for name, load in (
        ("Olist / Tiny", olist_v3.olist_sandbox_registry),
        ("Omie", omie_v1.omie_sandbox_registry),
        ("Conta Azul", contaazul_v1.sandbox_registry),
        ("Odoo", odoo19.sandbox_registry),
        ("TOTVS Protheus", protheus_totvs.Adapter.registry),
        ("TOTVS WinThor", winthor_totvs.Adapter.registry),
        ("SAP Business One", sapb1.Adapter.registry),
        ("SAP S/4HANA", saps4.Adapter.registry),
    ):
        registry = load()
        for key in registry.keys:
            descriptor = registry.require(key)
            rows.append(
                dict(
                    name=name,
                    version=key.product_version,
                    kind="sandbox",
                    capabilities=sorted(LABELS[o.operation_id] for o in descriptor.operations),
                )
            )
    for product, label in (
        ("dominio-pro", "Domínio Pro"),
        ("alterdata-prosoft", "Alterdata Prosoft"),
        ("questor", "Questor"),
        ("fortes", "Fortes"),
    ):
        rows.append(
            dict(
                name=label,
                version="v1",
                kind="file",
                capabilities=sorted(x.upper() for x in FORMATS[product]),
            )
        )
    return rows
