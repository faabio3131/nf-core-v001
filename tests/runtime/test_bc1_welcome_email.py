"""Bloco Comercial 1: welcome e-mail goes out once, on the first activation."""
from __future__ import annotations

from dataclasses import dataclass, field

from kordena_fiscal.runtime.api import _send_welcome_once


@dataclass
class _Purchase:
    buyer_email: str | None = "owner@example.com"
    legal_name: str | None = "Empresa Teste Ltda"


@dataclass
class _Sender:
    sent: list[tuple[str, str | None]] = field(default_factory=list)
    fail: bool = False

    def send_welcome(self, *, email: str, legal_name: str | None = None) -> None:
        if self.fail:
            raise RuntimeError("provider api-key=never-leaks")
        self.sent.append((email, legal_name))


@dataclass
class _Metrics:
    calls: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def increment(self, name: str, **labels: str) -> None:
        self.calls.append((name, labels))


def test_welcome_is_sent_only_on_the_first_activation() -> None:
    sender, metrics = _Sender(), _Metrics()
    _send_welcome_once([(_Purchase(), True)], sender, metrics)  # type: ignore[arg-type]
    _send_welcome_once([(_Purchase(), False)], sender, metrics)  # type: ignore[arg-type]
    _send_welcome_once([(None, True)], sender, metrics)  # type: ignore[arg-type]
    _send_welcome_once([], sender, metrics)  # type: ignore[arg-type]
    _send_welcome_once([(_Purchase(buyer_email=None), True)], sender, metrics)  # type: ignore[arg-type]
    assert sender.sent == [("owner@example.com", "Empresa Teste Ltda")]
    assert metrics.calls == [("nfcore_welcome_email_total", {"outcome": "sent"})]


def test_welcome_failure_never_breaks_the_activation() -> None:
    sender, metrics = _Sender(fail=True), _Metrics()
    _send_welcome_once([(_Purchase(), True)], sender, metrics)  # type: ignore[arg-type]
    assert metrics.calls == [("nfcore_welcome_email_total", {"outcome": "failed"})]


def test_delivery_without_welcome_support_is_skipped() -> None:
    metrics = _Metrics()
    _send_welcome_once([(_Purchase(), True)], object(), metrics)  # type: ignore[arg-type]
    assert metrics.calls == []
