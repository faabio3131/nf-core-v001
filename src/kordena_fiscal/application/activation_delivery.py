"""Provider-neutral secure activation delivery for FM NFCORE.

This module adapts the canonical PasswordRecoveryService reset grant to an outbound
message transport. It does not issue/reset credentials, persist raw tokens or select a
concrete email provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from typing import Protocol
from urllib.parse import quote, urlparse

from kordena_fiscal.security.human_recovery import IssuedPasswordReset


class ActivationDeliveryError(RuntimeError):
    """Activation delivery failed without exposing provider or token details."""


@dataclass(frozen=True, slots=True, repr=False)
class ActivationEmailMessage:
    """Ephemeral outbound activation message.

    The body necessarily contains the one-time reset grant, therefore repr is always
    metadata-only and the object has no persistence/serialization boundary.
    """

    to_email: str
    from_email: str
    subject: str
    text_body: str
    html_body: str | None = None

    def __repr__(self) -> str:
        return (
            "ActivationEmailMessage("
            f"to_email=<redacted>, from_email={self.from_email!r}, "
            f"subject={self.subject!r}, text_body=<redacted>)"
        )


class ActivationMessageTransport(Protocol):
    """Provider-specific outbound transport implemented outside the Core."""

    def send(self, message: ActivationEmailMessage) -> None: ...


_PURPOSES = frozenset({"activation", "password_recovery"})


def _html_card(
    *, product: str, kicker: str, title: str, intro: str,
    button_label: str | None, button_url: str | None, notes: tuple[str, ...],
) -> str:
    """Shared, escaped HTML layout of every NFCore transactional e-mail."""
    rows = [
        f'<tr><td style="font-size:13px;letter-spacing:1.4px;color:#88a8c8;'
        f'font-weight:700;">{escape(product)} · {escape(kicker)}</td></tr>',
        f'<tr><td style="padding-top:12px;font-size:24px;line-height:1.25;'
        f'font-weight:700;color:#ffffff;">{escape(title)}</td></tr>',
        f'<tr><td style="padding-top:14px;font-size:15px;line-height:1.55;'
        f'color:#c7d8ea;">{escape(intro)}</td></tr>',
    ]
    if button_label is not None and button_url is not None:
        rows.append(
            '<tr><td align="center" style="padding:22px 0;">'
            f'<a href="{escape(button_url, quote=True)}" '
            'style="display:inline-block;background:#2f6dff;color:#ffffff;'
            'text-decoration:none;font-weight:700;font-size:15px;'
            f'padding:13px 22px;border-radius:9px;">{escape(button_label)}</a>'
            '</td></tr>'
        )
    for note in notes:
        rows.append(
            f'<tr><td style="padding-top:12px;font-size:13px;line-height:1.6;'
            f'color:#9fb6cc;">{escape(note)}</td></tr>'
        )
    return (
        '<!doctype html><html lang="pt-BR"><body '
        'style="margin:0;padding:0;background:#07111f;font-family:Arial,sans-serif;'
        'color:#eaf4ff;">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="background:#07111f;padding:20px 12px;"><tr><td align="center">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="max-width:520px;background:#0b1b30;border:1px solid #173a63;'
        'border-radius:18px;padding:32px;">'
        + "".join(rows)
        + '</table></td></tr></table></body></html>'
    )


class SecureActivationEmailDelivery:
    """Deliver canonical activation grants without becoming credential authority.

    The same one-time grant serves two purposes with their own wording: the first
    access of a new account (``activation``) and a password recovery the user asked
    for (``password_recovery``). Welcome e-mails carry no grant at all.
    """

    def __init__(
        self,
        *,
        transport: ActivationMessageTransport,
        activation_base_url: str,
        sender_email: str,
        product_name: str = "FM NFCORE",
        reset_ttl_minutes: int = 10,
        purpose: str = "activation",
    ) -> None:
        self._transport = transport
        self._activation_base_url = self._validate_base_url(activation_base_url)
        self._sender_email = self._validate_email(sender_email, "sender_email")
        normalized_product = product_name.strip()
        if not normalized_product or len(normalized_product) > 80:
            raise ValueError("product_name must be non-blank and <= 80 chars")
        if (
            not isinstance(reset_ttl_minutes, int)
            or isinstance(reset_ttl_minutes, bool)
            or reset_ttl_minutes < 5
            or reset_ttl_minutes > 30
        ):
            raise ValueError("reset_ttl_minutes must be between 5 and 30")
        if purpose not in _PURPOSES:
            raise ValueError("purpose must be activation or password_recovery")
        self._product_name = normalized_product
        self._reset_ttl_minutes = reset_ttl_minutes
        self._purpose = purpose

    @property
    def purpose(self) -> str:
        return self._purpose

    def for_password_recovery(self) -> SecureActivationEmailDelivery:
        """Same transport and sender, with the password-recovery wording."""
        return SecureActivationEmailDelivery(
            transport=self._transport,
            activation_base_url=self._activation_base_url,
            sender_email=self._sender_email,
            product_name=self._product_name,
            reset_ttl_minutes=self._reset_ttl_minutes,
            purpose="password_recovery",
        )

    def deliver(self, *, email: str, reset: IssuedPasswordReset) -> None:
        recipient = self._validate_email(email, "email")
        if not isinstance(reset, IssuedPasswordReset):
            raise ActivationDeliveryError("activation grant is invalid")

        # The fragment is deliberately used instead of a query parameter so the raw
        # token is not sent to the web server in the initial GET request/access log.
        activation_url = (
            f"{self._activation_base_url}#token={quote(reset.reset_token, safe='')}"
        )
        product = self._product_name
        ttl = (
            f"Por segurança, o link é válido por {self._reset_ttl_minutes} minutos "
            "e só pode ser usado uma vez."
        )
        if self._purpose == "activation":
            subject = f"Ative seu acesso ao {product}"
            kicker, title, button = "ACESSO SEGURO", "Ative seu acesso", "Ativar meu acesso"
            intro = (
                f"Seu acesso ao {product} está pronto. Use o botão abaixo para criar "
                "a sua senha e entrar no portal."
            )
            ignore = "Se você não pediu este acesso, ignore esta mensagem."
        else:
            subject = f"Redefina sua senha do {product}"
            kicker, title, button = "RECUPERAÇÃO DE SENHA", "Redefina sua senha", (
                "Redefinir minha senha"
            )
            intro = (
                f"Recebemos um pedido para redefinir a senha da sua conta no {product}. "
                "Use o botão abaixo para criar uma nova senha."
            )
            ignore = (
                "Se você não pediu a redefinição, ignore esta mensagem: "
                "a sua senha atual continua valendo."
            )
        message = ActivationEmailMessage(
            to_email=recipient,
            from_email=self._sender_email,
            subject=subject,
            text_body=(
                f"{intro}\n\n"
                f"Abra este e-mail em um cliente com suporte a HTML e use o botão {button}.\n\n"
                f"{ttl}\n\n{ignore}"
            ),
            html_body=_html_card(
                product=product, kicker=kicker, title=title, intro=intro,
                button_label=button, button_url=activation_url, notes=(ttl, ignore),
            ),
        )
        try:
            self._transport.send(message)
        except Exception:
            # Provider details can contain endpoint/header/credential information.
            raise ActivationDeliveryError("activation delivery failed") from None

    def send_welcome(self, *, email: str, legal_name: str | None = None) -> None:
        """Welcome e-mail after the first access is activated; carries no grant."""
        recipient = self._validate_email(email, "email")
        parsed = urlparse(self._activation_base_url)
        portal_url = f"{parsed.scheme}://{parsed.netloc}/"
        product = self._product_name
        company = (legal_name or "").strip()
        greeting = f"Boas-vindas, {company}!" if 0 < len(company) <= 120 else "Boas-vindas!"
        intro = (
            f"Sua conta no {product} está ativa. Comece pelo portal: cadastre a empresa, "
            "envie o certificado A1 e faça as primeiras notas em homologação."
        )
        steps = (
            "1. Complete o perfil fiscal da empresa e das unidades.",
            "2. Envie o certificado digital A1 e configure os provedores.",
            "3. Emita em homologação; a produção fiscal é liberada por aprovação humana "
            "depois da homologação.",
        )
        safety = "Nunca pedimos a sua senha por e-mail, telefone ou mensagem."
        message = ActivationEmailMessage(
            to_email=recipient,
            from_email=self._sender_email,
            subject=f"Boas-vindas ao {product}",
            text_body="\n\n".join((greeting, intro, *steps, portal_url, safety)),
            html_body=_html_card(
                product=product, kicker="CONTA ATIVA", title=greeting, intro=intro,
                button_label="Abrir o portal", button_url=portal_url,
                notes=(*steps, safety),
            ),
        )
        try:
            self._transport.send(message)
        except Exception:
            raise ActivationDeliveryError("welcome delivery failed") from None

    @staticmethod
    def _validate_base_url(value: str) -> str:
        normalized = value.strip().rstrip("/")
        parsed = urlparse(normalized)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "activation_base_url must be an absolute HTTPS URL without credentials, "
                "query or fragment"
            )
        return normalized

    @staticmethod
    def _validate_email(value: str, field_name: str) -> str:
        normalized = value.strip().casefold()
        if (
            not normalized
            or len(normalized) > 320
            or normalized.count("@") != 1
            or normalized.startswith("@")
            or normalized.endswith("@")
            or "\r" in normalized
            or "\n" in normalized
        ):
            raise ValueError(f"{field_name} is invalid")
        return normalized


__all__ = [
    "ActivationDeliveryError",
    "ActivationEmailMessage",
    "ActivationMessageTransport",
    "SecureActivationEmailDelivery",
]
