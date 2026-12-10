import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings


class EmailDeliveryUnavailable(Exception):
    pass


def send_verification(settings: Settings, recipient: str, code: str) -> None:
    if not settings.smtp_host or not settings.smtp_from:
        raise EmailDeliveryUnavailable

    message = EmailMessage()
    message["Subject"] = "Lab Tutor recovery email verification"
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message.set_content(
        f"Paste this code into Lab Tutor to verify your recovery email:\n\n{code}\n\n"
        "This code expires in 15 minutes and can be used once. "
        "If you did not request it, you can ignore this email."
    )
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
