from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.models.identity import User
from app.services import operations_service

router = APIRouter(prefix="/operations", tags=["Event Operations & QR Check-in"])


class CheckInRequest(BaseModel):
    qr_token: Optional[str] = None
    ticket_reference: Optional[str] = None
    checkpoint_id: Optional[UUID] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    bypass_window_check: bool = False


class ReverseCheckInRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.get("/assigned-events")
async def get_assigned_events(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await operations_service.list_assigned_events_for_operations(db, current_user)


@router.get("/events/{event_id}/summary")
async def get_event_summary(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await operations_service.get_event_operations_summary(db, event_id, current_user)


@router.post("/events/{event_id}/check-in")
async def check_in_attendee(
    event_id: UUID,
    payload: CheckInRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await operations_service.perform_check_in(
        db,
        event_id=event_id,
        actor=current_user,
        qr_token=payload.qr_token,
        ticket_reference=payload.ticket_reference,
        checkpoint_id=payload.checkpoint_id,
        idempotency_key=payload.idempotency_key,
        bypass_window_check=payload.bypass_window_check,
    )


@router.get("/events/{event_id}/check-ins")
async def list_event_check_ins(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await operations_service.list_event_check_ins(db, event_id, current_user)


@router.get("/my-activity")
async def my_scan_activity(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await operations_service.list_my_scan_activity(db, current_user)


@router.post("/check-ins/{check_in_id}/reverse")
async def reverse_check_in(
    check_in_id: UUID,
    payload: ReverseCheckInRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await operations_service.reverse_check_in(db, check_in_id, payload.reason, current_user)


@router.get("/events/{event_id}/export.csv")
async def export_attendees_csv(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    csv_text = await operations_service.export_event_attendees_csv(db, event_id, current_user)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="event-{event_id}-attendees.csv"'},
    )
