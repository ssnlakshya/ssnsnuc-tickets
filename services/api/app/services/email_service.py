from email.message import EmailMessage
import smtplib
from typing import List, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_SENT_EMAILS_OUTBOX: List[dict] = []


def get_test_email_outbox() -> List[dict]:
    return _SENT_EMAILS_OUTBOX


def clear_test_email_outbox() -> None:
    _SENT_EMAILS_OUTBOX.clear()


def send_email_sync(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str | None = None,
) -> Tuple[bool, str | None]:
    settings = get_settings()
    _SENT_EMAILS_OUTBOX.append(
        {"to": to_email, "subject": subject, "body_text": body_text, "body_html": body_html}
    )

    if settings.ENVIRONMENT == "testing" or not settings.SMTP_ENABLED:
        return True, None

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    msg["To"] = to_email
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    try:
        is_local_relay = settings.SMTP_HOST.strip().lower() in {"localhost", "127.0.0.1", "mailpit"}
        if settings.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
                server.ehlo()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    if server.has_extn("auth") or not is_local_relay:
                        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
                server.ehlo()
                if settings.SMTP_USE_TLS:
                    server.starttls()
                    server.ehlo()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    if server.has_extn("auth") or not is_local_relay:
                        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        return True, None
    except Exception as exc:
        # Never log raw body/OTPs; log only recipient domain and error summary
        logger.warning("smtp_delivery_failed", subject=subject, error=str(exc))
        return False, str(exc)
