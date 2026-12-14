"""Collect bounded ERP quota signals without tenant or document identifiers."""
from kordena_fiscal.runtime.observability import MetricsRegistry
from kordena_fiscal.security.s2s import FixedWindowRateLimiter


def register_erp_admission(registry: MetricsRegistry, limiter: FixedWindowRateLimiter) -> None:
    """Register once for the limiter shared across ingress adapters in this process."""
    def collect() -> None:
        counts = limiter.counters()
        for outcome in ("accepted", "denied"):
            registry.set_gauge("nfcore_erp_admission_total", counts[outcome], outcome=outcome)
        registry.set_gauge("nfcore_erp_quota_buckets", counts["active_buckets"])

    registry.register_collector(collect)
