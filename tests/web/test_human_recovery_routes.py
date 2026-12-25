from datetime import UTC, datetime

from fastapi.testclient import TestClient

from kordena_fiscal.security.human_identity import (
    HumanAccount,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.security.human_recovery import (
    InMemoryPasswordResetRepository,
    IssuedPasswordReset,
    PasswordRecoveryService,
)
from kordena_fiscal.web import create_app

NOW = datetime(2026, 9, 28, 5, 30, tzinfo=UTC)


class CaptureDelivery:
    def __init__(self) -> None:
        self.reset: IssuedPasswordReset | None = None

    def deliver(self, *, email: str, reset: IssuedPasswordReset) -> None:
        assert email == "owner@example.com"
        self.reset = reset


def test_password_reset_completion_notifies_commercial_activation_without_exposing_token() -> None:
    hasher = ScryptPasswordHasher()
    accounts = InMemoryHumanAccountRepository(
        (
            HumanAccount(
                account_id="commercial-owner",
                email="owner@example.com",
                password_hash=hasher.hash("temporary-commercial-password-2026"),
                tenant_id="tenant-commercial",
                role=PortalRole.OWNER,
            ),
        )
    )
    recovery = PasswordRecoveryService(
        accounts=accounts,
        sessions=InMemoryWebSessionRepository(),
        resets=InMemoryPasswordResetRepository(),
        password_hasher=hasher,
    )
    delivery = CaptureDelivery()
    callbacks: list[tuple[str, datetime]] = []
    web = TestClient(
        create_app(
            password_recovery=recovery,
            password_reset_delivery=delivery,
            password_reset_completed=lambda account_id, instant: callbacks.append(
                (account_id, instant)
            ),
        ),
        base_url="https://nfcore.test",
    )

    requested = web.post(
        "/v1/auth/password-reset/request",
        json={"email": "owner@example.com"},
    )
    assert requested.status_code == 202
    assert requested.json() == {"status": "accepted"}
    assert delivery.reset is not None
    assert delivery.reset.reset_token not in requested.text

    completed = web.post(
        "/v1/auth/password-reset/complete",
        json={
            "reset_token": delivery.reset.reset_token,
            "new_password": "activated-commercial-password-2026",
        },
    )
    assert completed.status_code == 204
    assert callbacks
    assert callbacks[0][0] == "commercial-owner"
    assert callbacks[0][1].tzinfo is not None


def test_password_reset_remains_successful_when_commercial_callback_is_temporarily_unavailable(
) -> None:
    hasher = ScryptPasswordHasher()
    accounts = InMemoryHumanAccountRepository(
        (
            HumanAccount(
                account_id="commercial-owner",
                email="owner@example.com",
                password_hash=hasher.hash("temporary-commercial-password-2026"),
                tenant_id="tenant-commercial",
                role=PortalRole.OWNER,
            ),
        )
    )
    recovery = PasswordRecoveryService(
        accounts=accounts,
        sessions=InMemoryWebSessionRepository(),
        resets=InMemoryPasswordResetRepository(),
        password_hasher=hasher,
    )
    delivery = CaptureDelivery()

    def fail(_account_id: str, _instant: datetime) -> None:
        raise RuntimeError("synthetic commercial-state outage")

    web = TestClient(
        create_app(
            password_recovery=recovery,
            password_reset_delivery=delivery,
            password_reset_completed=fail,
        ),
        base_url="https://nfcore.test",
    )
    assert web.post(
        "/v1/auth/password-reset/request",
        json={"email": "owner@example.com"},
    ).status_code == 202
    assert delivery.reset is not None

    response = web.post(
        "/v1/auth/password-reset/complete",
        json={
            "reset_token": delivery.reset.reset_token,
            "new_password": "activated-commercial-password-2026",
        },
    )
    assert response.status_code == 204


def test_password_reset_reports_password_policy_without_consuming_valid_token() -> None:
    hasher = ScryptPasswordHasher()
    accounts = InMemoryHumanAccountRepository(
        (
            HumanAccount(
                account_id="commercial-owner",
                email="owner@example.com",
                password_hash=hasher.hash("temporary-commercial-password-2026"),
                tenant_id="tenant-commercial",
                role=PortalRole.OWNER,
            ),
        )
    )
    recovery = PasswordRecoveryService(
        accounts=accounts,
        sessions=InMemoryWebSessionRepository(),
        resets=InMemoryPasswordResetRepository(),
        password_hasher=hasher,
    )
    delivery = CaptureDelivery()
    web = TestClient(
        create_app(
            password_recovery=recovery,
            password_reset_delivery=delivery,
        ),
        base_url="https://nfcore.test",
    )

    assert web.post(
        "/v1/auth/password-reset/request",
        json={"email": "owner@example.com"},
    ).status_code == 202
    assert delivery.reset is not None

    rejected = web.post(
        "/v1/auth/password-reset/complete",
        json={"reset_token": delivery.reset.reset_token, "new_password": "short"},
    )
    assert rejected.status_code == 400
    assert rejected.json()["detail"]["code"] == "PASSWORD_POLICY_INVALID"
    assert "12" in rejected.json()["detail"]["message"]
    assert "1024" in rejected.json()["detail"]["message"]

    accepted = web.post(
        "/v1/auth/password-reset/complete",
        json={
            "reset_token": delivery.reset.reset_token,
            "new_password": "G7!mQ2#vR9$kT4-xP8@cL6",
        },
    )
    assert accepted.status_code == 204


def test_password_reset_reports_unusable_token_separately_from_password_policy() -> None:
    hasher = ScryptPasswordHasher()
    accounts = InMemoryHumanAccountRepository(
        (
            HumanAccount(
                account_id="commercial-owner",
                email="owner@example.com",
                password_hash=hasher.hash("temporary-commercial-password-2026"),
                tenant_id="tenant-commercial",
                role=PortalRole.OWNER,
            ),
        )
    )
    recovery = PasswordRecoveryService(
        accounts=accounts,
        sessions=InMemoryWebSessionRepository(),
        resets=InMemoryPasswordResetRepository(),
        password_hasher=hasher,
    )
    web = TestClient(
        create_app(
            password_recovery=recovery,
            password_reset_delivery=CaptureDelivery(),
        ),
        base_url="https://nfcore.test",
    )

    rejected = web.post(
        "/v1/auth/password-reset/complete",
        json={
            "reset_token": "not-a-valid-reset-token",
            "new_password": "G7!mQ2#vR9$kT4-xP8@cL6",
        },
    )
    assert rejected.status_code == 400
    assert rejected.json()["detail"]["code"] == "PASSWORD_RESET_NOT_USABLE"
    assert "e-mail mais recente" in rejected.json()["detail"]["message"]


def test_password_reset_request_uses_the_recovery_wording_not_activation() -> None:
    from dataclasses import dataclass, field

    from kordena_fiscal.application.activation_delivery import (
        ActivationEmailMessage,
        SecureActivationEmailDelivery,
    )

    @dataclass
    class Transport:
        messages: list[ActivationEmailMessage] = field(default_factory=list)

        def send(self, message: ActivationEmailMessage) -> None:
            self.messages.append(message)

    hasher = ScryptPasswordHasher()
    accounts = InMemoryHumanAccountRepository((HumanAccount(
        account_id="owner-1", email="owner@example.com",
        password_hash=hasher.hash("current-password-2026"),
        tenant_id="tenant-1", role=PortalRole.OWNER,
    ),))
    recovery = PasswordRecoveryService(
        accounts=accounts, sessions=InMemoryWebSessionRepository(),
        resets=InMemoryPasswordResetRepository(), password_hasher=hasher,
    )
    transport = Transport()
    delivery = SecureActivationEmailDelivery(
        transport=transport, activation_base_url="https://nfcore.test/ativar",
        sender_email="acesso@nfcore.test", product_name="NFCore",
    )
    web = TestClient(
        create_app(password_recovery=recovery, password_reset_delivery=delivery),
        base_url="https://nfcore.test",
    )
    assert web.post("/v1/auth/password-reset/request",
                    json={"email": "owner@example.com"}).status_code == 202
    assert len(transport.messages) == 1
    assert transport.messages[0].subject == "Redefina sua senha do NFCore"
    assert "Ative seu acesso" not in transport.messages[0].text_body
