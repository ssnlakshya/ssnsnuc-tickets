from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.dependencies.auth import get_current_user
from app.models.identity import User
from app.models.ticketing import Booking
from app.schemas.bookings import (
    BookingSummaryResponse,
    CancelBookingRequest,
    FreeBookingCreateRequest,
    WaitlistJoinRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.payments import BookingPaymentStatusResponse, SubmitUtrRequest, SubmitUtrResponse
from app.services import booking_service, payment_service

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("/free", response_model=BookingSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_free_booking(
    payload: FreeBookingCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await booking_service.create_free_booking(db, current_user, payload, idempotency_key=idempotency_key)
    return booking_service.to_booking_summary(booking)


@router.get("/my", response_model=List[BookingSummaryResponse])
async def list_my_bookings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    bookings = await booking_service.list_my_bookings(db, current_user)
    return await booking_service.enrich_bookings_with_attempts(db, bookings)


@router.get("/{booking_id}", response_model=BookingSummaryResponse)
async def get_booking(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = (
        await db.execute(
            select(Booking).options(*booking_service._booking_load_options()).where(Booking.id == booking_id)
        )
    ).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != current_user.id:
        raise ForbiddenError("Access denied.")
    return (await booking_service.enrich_bookings_with_attempts(db, [booking]))[0]


@router.post("/{booking_id}/cancel", response_model=BookingSummaryResponse)
async def cancel_booking(
    booking_id: UUID,
    payload: CancelBookingRequest = CancelBookingRequest(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking = await booking_service.cancel_own_booking(db, booking_id, current_user, payload.reason)
    return booking_service.to_booking_summary(booking)


@router.post("/waitlist", response_model=MessageResponse)
async def join_waitlist(
    payload: WaitlistJoinRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await booking_service.join_waitlist(db, current_user, payload)
    return MessageResponse(message="Added to event waitlist.")


@router.post("/{booking_id}/payments/submit-utr", response_model=SubmitUtrResponse)
async def submit_booking_utr(
    booking_id: UUID,
    payload: SubmitUtrRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await payment_service.submit_booking_utr(db, booking_id, payload, current_user)


@router.get("/{booking_id}/payments/status", response_model=BookingPaymentStatusResponse)
async def get_booking_payment_status(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await payment_service.get_booking_payment_status(db, booking_id, current_user)


@router.get("/{booking_id}/payments/history")
async def get_booking_payment_history(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await payment_service.list_booking_payment_history(db, booking_id, current_user)
