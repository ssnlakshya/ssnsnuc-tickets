from email.message import EmailMessage
import asyncio
import smtplib
import time
from typing import List, Tuple

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_SENT_EMAILS_OUTBOX: List[dict] = []


def get_test_email_outbox() -> List[dict]:
    return _SENT_EMAILS_OUTBOX


def clear_test_email_outbox() -> None:
    _SENT_EMAILS_OUTBOX.clear()


def _sanitize_smtp_error(exc: Exception) -> str:
    msg = str(exc)
    settings = get_settings()
    if settings.SMTP_PASSWORD and settings.SMTP_PASSWORD in msg:
        msg = msg.replace(settings.SMTP_PASSWORD, "[REDACTED]")
    return msg[:400]


def _deliver_once(msg: EmailMessage) -> None:
    settings = get_settings()
    timeout = max(3, settings.SMTP_TIMEOUT_SECONDS)
    is_local_relay = settings.SMTP_HOST.strip().lower() in {"localhost", "127.0.0.1", "mailpit"}
    if settings.SMTP_USE_SSL:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=timeout) as server:
            server.ehlo()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                if server.has_extn("auth") or not is_local_relay:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=timeout) as server:
            server.ehlo()
            if settings.SMTP_USE_TLS:
                server.starttls()
                server.ehlo()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                if server.has_extn("auth") or not is_local_relay:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)


def send_email_sync(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str | None = None,
    *,
    retries: int | None = None,
) -> Tuple[bool, str | None]:
    settings = get_settings()
    _SENT_EMAILS_OUTBOX.append(
        {"to": to_email, "subject": subject, "body_text": body_text, "body_html": body_html}
    )

    if settings.ENVIRONMENT == "testing" or not settings.SMTP_ENABLED:
        return True, None

    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        return False, "SMTP_HOST or SMTP_FROM_EMAIL is not configured."

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    msg["To"] = to_email
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    max_attempts = 1 + max(0, settings.SMTP_MAX_RETRIES if retries is None else retries)
    last_error: str | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            _deliver_once(msg)
            recipient_domain = to_email.split("@")[-1] if "@" in to_email else "unknown"
            logger.info("smtp_delivery_sent", subject=subject, recipient_domain=recipient_domain)
            return True, None
        except smtplib.SMTPAuthenticationError as exc:
            last_error = "SMTP authentication failed. Verify SMTP_USERNAME and Gmail App Password."
            logger.warning("smtp_auth_failed", subject=subject, code=getattr(exc, "smtp_code", None))
            return False, last_error
        except Exception as exc:
            last_error = _sanitize_smtp_error(exc)
            logger.warning("smtp_delivery_attempt_failed", attempt=attempt, subject=subject, error=last_error)
            if attempt < max_attempts:
                time.sleep(0.5 * attempt)

    return False, last_error


async def send_priority_email_async(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str | None = None,
) -> Tuple[bool, str | None]:
    """Send high-priority emails (OTPs, password resets) immediately off the event loop without queuing behind bulk notifications."""
    return await asyncio.to_thread(send_email_sync, to_email, subject, body_text, body_html)
