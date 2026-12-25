"""Versioned, unpublished plan candidate using existing pricing and quota authorities.

Never publishes prices, invoices, grants or fiscal production operations.
Actual invoices must use canonical metered usage, subscription and payment ledgers.
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from kordena_fiscal.persistence.commercial_access import (
    FISCAL_CNPJS_METRIC,
    FISCAL_DOCUMENTS_METRIC,
)
from kordena_fiscal.product.billing import UsageQuota
from kordena_fiscal.product.pricing import (
    BillingCadence,
    CommercialPricingConfiguration,
    CommercialPricingError,
    PlanDefinition,
    PriceDefinition,
)

_DEFAULT = Path.cwd() / "config" / "commercial" / "plans.json"
_CENT = Decimal("0.01")


def _money(value: object) -> Decimal:
    if not isinstance(value, str):
        raise CommercialPricingError("monetary amount must be a decimal string")
    try:
        amount = Decimal(value)
    except (ValueError, ArithmeticError) as exc:
        raise CommercialPricingError("monetary amount is invalid") from exc
    exponent = amount.as_tuple().exponent
    if not amount.is_finite() or amount < 0 or not isinstance(exponent, int) or exponent < -2:
        raise CommercialPricingError("monetary amount must be finite and in cents")
    return amount


def _positive_int(value: object, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise CommercialPricingError(f"{label} must be integer >= 1")
    return value


def read_candidate(path: Path = _DEFAULT) -> dict[str, object]:
    """Untrusted configuration load; duplicate keys and invalid status denied."""

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise CommercialPricingError("duplicate commercial configuration key")
            result[key] = value
        return result

    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    except CommercialPricingError:
        raise
    except (OSError, ValueError, UnicodeError) as exc:
        raise CommercialPricingError("commercial candidate file unavailable or invalid") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise CommercialPricingError("unsupported commercial candidate schema")
    if data.get("status") != "APPROVED_PRODUCT_PROPOSAL_NOT_PUBLISHED":
        raise CommercialPricingError("candidate status invalid")
    if data.get("policy") != "consumption_based_total_feature_parity":
        raise CommercialPricingError("candidate policy invalid")
    trial = data.get("trial")
    if not isinstance(trial, dict):
        raise CommercialPricingError("trial settings absent")
    if _positive_int(trial.get("duration_days"), "trial duration") != 14:
        raise CommercialPricingError("trial duration differs from approved proposal")
    if trial.get("requires_credit_card") is not False:
        raise CommercialPricingError("trial requires no credit card")
    if trial.get("production_fiscal_activation_required") is not True:
        raise CommercialPricingError("fiscal activation gate must be preserved")
    if trial.get("external_homologation_required") is not True:
        raise CommercialPricingError("external homologation gate must be preserved")
    if trial.get("homologation_docs_limit") is not None:
        raise CommercialPricingError("homologation limit is not a bypass to provider gates")
    if _positive_int(trial.get("production_docs_limit"), "trial documents") != 50:
        raise CommercialPricingError("trial documents differ from approved proposal")
    return data


def build_canonical_candidate(
    path: Path = _DEFAULT,
) -> CommercialPricingConfiguration:
    """Adapt approved proposal to the EXISTING pricing configuration model."""
    data = read_candidate(path)
    raw_plans = data.get("plans")
    if not isinstance(raw_plans, dict) or set(raw_plans) != {
        "starter",
        "pro",
        "business",
        "enterprise",
    }:
        raise CommercialPricingError("four approved plan IDs required")
    prices: list[PriceDefinition] = []
    plans: list[PlanDefinition] = []
    for key, item in raw_plans.items():
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise CommercialPricingError("plan entry invalid")
        included = _positive_int(item.get("included_documents"), "included documents")
        _money(item.get("overage_unit_price_brl"))
        cnpj_limit = item.get("max_cnpjs")
        if cnpj_limit is not None:
            _positive_int(cnpj_limit, "CNPJ quota")
        rpm = item.get("api_rate_limit_rpm")
        if rpm is not None:
            _positive_int(rpm, "RPM quota")
        features = item.get("features")
        if not isinstance(features, dict) or features.get("all_features_enabled") is not True:
            raise CommercialPricingError("feature parity violation")
        if (cnpj_limit is None or rpm is None) and key != "enterprise":
            raise CommercialPricingError("unbounded quota not allowed outside enterprise")
        monthly = _money(item.get("monthly_price_brl"))
        annual_monthly = _money(item.get("annual_monthly_price_brl"))
        for cadence, base in (
            (BillingCadence.MONTHLY, monthly),
            (BillingCadence.ANNUAL, annual_monthly * 12),
        ):
            prices.append(
                PriceDefinition(
                    price_id=f"nfcore-{key}-{cadence.value}-candidate",
                    currency="BRL",
                    cadence=cadence,
                    base_amount=base,
                    # Hard cap (owner decision, 25/12/2026): no overage is charged.
                    per_document_amount=Decimal("0"),
                )
            )
        # Owner decision (25/12/2026): the monthly document allowance is a hard
        # cap. Included documents become the fiscal.documents quota and the CNPJ
        # ceiling the fiscal.cnpjs quota, both enforced by
        # persistence.commercial_access. RPM is not a monthly quota.
        plans.append(
            PlanDefinition(
                plan_id=key,
                display_name=item["name"],
                edition_id="nfcore-total-feature-parity",
                price_ids=(
                    f"nfcore-{key}-monthly-candidate",
                    f"nfcore-{key}-annual-candidate",
                ),
                trial_days=14,
                tags=("unpublished", "director-proposal-20261103"),
                enabled=False,
                periodic_quotas=(
                    UsageQuota(FISCAL_DOCUMENTS_METRIC, included),
                    *(
                        () if cnpj_limit is None
                        else (UsageQuota(FISCAL_CNPJS_METRIC, int(cnpj_limit)),)
                    ),
                ),
            )
        )
    return CommercialPricingConfiguration(
        configuration_id="nfcore-four-plan-candidate-20261103",
        version=1,
        prices=tuple(prices),
        plans=tuple(plans),
    )


def estimate_monthly_charge(
    plan_key: str,
    docs_emitted: int,
    *,
    annual_contract: bool = False,
    path: Path = _DEFAULT,
) -> dict[str, object]:
    """Non-binding quote; NOT an invoice, charge, quota reservation or payment.

    The monthly allowance is a hard cap (owner decision, 25/12/2026): documents
    beyond it are refused in production, never charged as overage.
    """
    if not isinstance(docs_emitted, int) or isinstance(docs_emitted, bool) or docs_emitted < 0:
        raise CommercialPricingError("document count must be nonnegative integer")
    config = build_canonical_candidate(path)
    plan = next((p for p in config.plans if p.plan_id == plan_key), None)
    if plan is None:
        raise CommercialPricingError("unknown plan")
    cadence = BillingCadence.ANNUAL if annual_contract else BillingCadence.MONTHLY
    price = next(p for p in config.prices if p.price_id in plan.price_ids and p.cadence == cadence)
    raw_plans = read_candidate(path)["plans"]
    assert isinstance(raw_plans, dict)
    raw_plan = raw_plans[plan_key]
    assert isinstance(raw_plan, dict)
    included = _positive_int(raw_plan["included_documents"], "included documents")
    excess = max(0, docs_emitted - included)
    base = price.base_amount / 12 if annual_contract else price.base_amount
    charge = (Decimal(excess) * price.per_document_amount).quantize(_CENT, rounding=ROUND_HALF_UP)
    return {
        "plan": plan.plan_id,
        "status": "ESTIMATE_ONLY_NOT_INVOICE",
        "monthly_equivalent_base": base,
        "documents": docs_emitted,
        "included_documents": included,
        "excess_documents": excess,
        "blocked_documents": excess,
        "hard_cap": True,
        "overage_estimate": charge,
        "monthly_equivalent_total": (base + charge).quantize(_CENT),
    }
