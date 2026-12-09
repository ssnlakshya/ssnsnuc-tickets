from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.dependencies.auth import get_current_user, require_permission
from app.models.identity import User
from app.models.operations import Notification, NotificationDelivery
from app.schemas.common import MessageResponse
from app.services.notification_service import process_email_outbox_batch

router = APIRouter(prefix="/notifications", tags=["Notifications & Email Outbox"])


@router.get("/my")
async def list_my_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Notification)
            .where(Notification.user_id == current_user.id)
            .order_by(Notification.created_at.desc())
            .limit(50)
        )
    ).scalars().all()
    return [
        {
            "id": str(n.id),
            "event_type": n.event_type,
            "title": n.title,
            "body": n.body,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/{notification_id}/read", response_model=MessageResponse)
async def mark_notification_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    n = (await db.execute(select(Notification).where(Notification.id == notification_id))).scalar_one_or_none()
    if not n:
        raise NotFoundError("Notification not found.")
    if n.user_id != current_user.id:
        raise ForbiddenError("Access denied.")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    await db.commit()
    return MessageResponse(message="Notification marked as read.")


@router.post("/outbox/process")
async def trigger_outbox_processing(
    _: User = Depends(require_permission("system:health")),
    db: AsyncSession = Depends(get_db),
):
    return await process_email_outbox_batch(db)


@router.get("/outbox/failed")
async def list_failed_deliveries(
    _: User = Depends(require_permission("system:health")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(NotificationDelivery)
            .where(NotificationDelivery.status.in_(["FAILED_PERMANENT", "RETRYING"]))
            .order_by(NotificationDelivery.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    return [
        {
            "id": str(d.id),
            "recipient_email": d.recipient_email,
            "template_id": d.template_id,
            "status": d.status,
            "attempts": d.attempts,
            "last_error": d.last_error,
            "created_at": d.created_at.isoformat(),
        }
        for d in rows
    ]
