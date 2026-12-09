from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.operations import Notification, NotificationDelivery
from app.services.email_service import send_email_sync
from app.services.email_templates import render_branded_email

logger = get_logger(__name__)


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


async def enqueue_notification(
    db: AsyncSession,
    *,
    user_id: UUID,
    recipient_email: Optional[str],
    event_type: str,
    template_id: str,
    title: str,
    subject: str,
    body_paragraphs: List[str],
    meta_rows: Optional[List[Tuple[str, str]]] = None,
    cta_label: Optional[str] = None,
    cta_url: Optional[str] = None,
    payload_json: Optional[dict] = None,
    dedup_key: Optional[str] = None,
    send_email: bool = True,
) -> Optional[Notification]:
    """
    Transactionally persist in-app notification + email outbox delivery.
    Idempotent when dedup_key is provided; SMTP failures never fail the caller's transaction.
    """
    if dedup_key:
        existing = (
            await db.execute(select(Notification).where(Notification.dedup_key == dedup_key))
        ).scalar_one_or_none()
        if existing:
            return existing

    plain_text, body_html = render_branded_email(
        subject=subject,
        headline=title,
        body_paragraphs=body_paragraphs,
        cta_label=cta_label,
        cta_url=cta_url,
        meta_rows=meta_rows,
    )

    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        title=title,
        body=body_paragraphs[0] if body_paragraphs else title,
        payload_json=payload_json,
        dedup_key=dedup_key,
    )
    db.add(notif)
    await db.flush()

    if send_email and recipient_email:
        db.add(
            NotificationDelivery(
                notification_id=notif.id,
                recipient_email=recipient_email,
                channel="EMAIL",
                template_id=template_id,
                subject=subject,
                body_text=plain_text,
                body_html=body_html,
                status="PENDING",
            )
        )
        await db.flush()

    return notif


async def process_email_outbox_batch(db: AsyncSession, limit: int = 50) -> dict:
    now = datetime.now(timezone.utc)
    due = list(
        (
            await db.execute(
                select(NotificationDelivery)
                .where(
                    NotificationDelivery.channel == "EMAIL",
                    NotificationDelivery.status.in_(["PENDING", "RETRYING"]),
                    NotificationDelivery.next_retry_at <= now,
                )
                .order_by(NotificationDelivery.created_at.asc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    sent = 0
    retrying = 0
    failed = 0
    for delivery in due:
        ok, err = send_email_sync(
            delivery.recipient_email or "",
            delivery.subject,
            delivery.body_text,
            delivery.body_html,
        )
        delivery.attempts += 1
        if ok:
            delivery.status = "SENT"
            delivery.sent_at = now
            delivery.last_error = None
            sent += 1
        else:
            delivery.last_error = (err or "SMTP error")[:500]
            if delivery.attempts >= delivery.max_attempts:
                delivery.status = "FAILED_PERMANENT"
                failed += 1
            else:
                backoff_secs = 60 * (2 ** (delivery.attempts - 1))
                delivery.status = "RETRYING"
                delivery.next_retry_at = now + timedelta(seconds=backoff_secs)
                retrying += 1

    if due:
        await db.commit()
    return {"processed": len(due), "sent": sent, "retrying": retrying, "failed_permanent": failed}
