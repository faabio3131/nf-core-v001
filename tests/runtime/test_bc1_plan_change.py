"""Bloco Comercial 1: plan change from FM Command through real PostgreSQL in CI."""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from test_p03_t03_command import ACTOR, post, setup
from test_p03_t03_command import begin as begin_command
from test_p03_t05_lifecycle import activate, event, snapshot
from test_p03_t05_lifecycle import settings as lifecycle_settings

from kordena_fiscal.product.billing import SubscriptionStatus, UsageQuota
from kordena_fiscal.product.pricing import BillingCadence, PlanDefinition, PriceDefinition

settings = lifecycle_settings


def _publish_scale(app):
    services = app.state.nfcore_runtime_composition
    configuration = services.pricing_administration.history()[-1].configuration
    price = PriceDefinition("scale-monthly", "BRL", BillingCadence.MONTHLY, Decimal("399.00"))
    services.pricing_administration.publish(
        actor=ACTOR,
        configuration=replace(
            configuration,
            version=configuration.version + 1,
            prices=(*configuration.prices, price),
            plans=(
                *configuration.plans,
                PlanDefinition(
                    plan_id="scale",
                    display_name="Scale",
                    edition_id="enterprise",
                    price_ids=(price.price_id,),
                    periodic_quotas=(UsageQuota("fiscal.cnpjs", 5),),
                ),
            ),
        ),
        expected_version=configuration.version,
        correlation_id="synthetic-bc1-plan-change",
        published_at=datetime.now(UTC),
    )


def _changed(payload, index, plan_id="scale", price_id="scale-monthly"):
    return {**event(payload, "subscription_plan_changed", index),
            "plan_id": plan_id, "price_id": price_id}


def test_plan_change_rewrites_plan_quotas_and_keeps_paid_periods(settings):
    app, _, _, _ = setup(settings)
    with TestClient(app, base_url="https://testserver") as client:
        payload = begin_command(client)
        purchase_id = activate(client, app, payload)
        before, durable, contract = snapshot(app, purchase_id)
        _publish_scale(app)

        assert post(client, _changed(payload, 2)).status_code == 202
        assert post(client, _changed(payload, 2)).status_code == 200  # replay

        purchase, subscription, changed = snapshot(app, purchase_id)
        assert (purchase.plan_id, purchase.price_id) == ("scale", "scale-monthly")
        assert purchase.tenant_id == before.tenant_id
        assert changed.plan.plan_id == "scale"
        assert changed.plan.quota_for("fiscal.cnpjs") == UsageQuota("fiscal.cnpjs", 5)
        assert changed.periods == contract.periods
        assert subscription.subscription_id == durable.subscription_id
        assert subscription.checkpoint.plan == changed.plan
        assert subscription.checkpoint.status is SubscriptionStatus.ACTIVE
        with app.state.nfcore_runtime.database.connection() as connection:
            row = connection.execute(
                "SELECT plan_id, quotas_json FROM fm_commercial_subscriptions "
                "WHERE subscription_id = %s",
                (durable.subscription_id,),
            ).fetchone()
        assert row[0] == "scale" and "fiscal.cnpjs" in row[1]

        # Later lifecycle events follow the new plan; the old one is refused.
        assert post(client, {**event(payload, "subscription_payment_late", 3),
                             "plan_id": "growth"}).status_code == 409
        late = {**event(payload, "subscription_payment_late", 4),
                "plan_id": "scale", "price_id": "scale-monthly"}
        assert post(client, late).status_code == 202


def test_plan_change_refuses_unknown_plan_same_plan_and_canceled(settings):
    app, _, _, _ = setup(settings)
    with TestClient(app, base_url="https://testserver") as client:
        payload = begin_command(client)
        purchase_id = activate(client, app, payload)
        _publish_scale(app)
        original = snapshot(app, purchase_id)
        assert post(client, _changed(payload, 2, "ghost", "ghost-monthly")).status_code == 409
        assert post(client, _changed(payload, 3, payload["plan_id"],
                                     payload["price_id"])).status_code == 409
        assert snapshot(app, purchase_id) == original
        assert post(client, event(payload, "subscription_canceled", 4)).status_code == 202
        assert post(client, _changed(payload, 5)).status_code == 409
        purchase, subscription, _ = snapshot(app, purchase_id)
        assert purchase.plan_id == payload["plan_id"]
        assert subscription.checkpoint.status is SubscriptionStatus.CANCELED


def _fiscal_usage(app, subscription_id):
    import json

    with app.state.nfcore_runtime.database.connection() as connection:
        row = connection.execute(
            "SELECT usage_json FROM fm_commercial_subscriptions WHERE subscription_id = %s",
            (subscription_id,),
        ).fetchone()
    return {k: v for k, v in json.loads(row[0]).items() if k.startswith("fiscal.documents@")}


def test_lifecycle_events_never_reset_the_fiscal_document_counter(settings):
    """Codex P1 on #759: late/recovered/plan-change keep the documents already counted."""
    app, _, _, _ = setup(settings)
    with TestClient(app, base_url="https://testserver") as client:
        payload = begin_command(client)
        purchase_id = activate(client, app, payload)
        _, durable, _ = snapshot(app, purchase_id)
        key = "fiscal.documents@" + durable.checkpoint.period_start.date().isoformat()
        # The fiscal guard counts emissions straight into usage_json.
        with app.state.nfcore_runtime.database.connection() as connection:
            connection.execute(
                "UPDATE fm_commercial_subscriptions SET usage_json = %s "
                "WHERE subscription_id = %s",
                ('{"' + key + '":7}', durable.subscription_id),
            )
            connection.commit()
        assert _fiscal_usage(app, durable.subscription_id) == {key: 7}

        _publish_scale(app)
        for index, kind in enumerate(
            ("subscription_payment_late", "subscription_recovered"), start=2,
        ):
            assert post(client, event(payload, kind, index)).status_code == 202
            assert _fiscal_usage(app, durable.subscription_id) == {key: 7}, kind
        assert post(client, _changed(payload, 4)).status_code == 202
        assert _fiscal_usage(app, durable.subscription_id) == {key: 7}
        # The canonical contract caught up with the counter too.
        _, subscription, contract = snapshot(app, purchase_id)
        assert dict(contract.periods[-1].usage).get(key) == 7
        assert dict(subscription.checkpoint.usage).get(key) == 7
