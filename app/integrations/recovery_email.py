import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings


class EmailDeliveryUnavailable(Exception):
    pass


def send_verification(settings: Settings, recipient: str, code: str) -> None:
    _send(
        settings, recipient, "Lab Tutor recovery email verification",
        f"Paste this code into Lab Tutor to verify your recovery email:\n\n{code}\n\n"
        "This code expires in 15 minutes and can be used once. "
        "If you did not request it, you can ignore this email.",
    )


def send_password_reset(settings: Settings, recipient: str, token: str) -> None:
    link = f"{settings.frontend_origin}/reset-password?token={token}"
    _send(
        settings, recipient, "Lab Tutor password reset",
        f"Open this link to choose a new Lab Tutor password:\n\n{link}\n\n"
        "The link expires in 15 minutes and can be used once. "
        "If you did not request it, you can ignore this email.",
    )


def _send(settings: Settings, recipient: str, subject: str, body: str) -> None:
    if not settings.smtp_host or not settings.smtp_from:
        raise EmailDeliveryUnavailable

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message.set_content(body)
    context = ssl.create_default_context()

    try:
        if settings.smtp_security == "ssl":
            client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=8, context=context)
        else:
            client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8)
        with client:
            if settings.smtp_security == "starttls":
                client.starttls(context=context)
            if settings.smtp_username and settings.smtp_password:
                client.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            client.send_message(message)
    except (OSError, smtplib.SMTPException):
        raise EmailDeliveryUnavailable from None
