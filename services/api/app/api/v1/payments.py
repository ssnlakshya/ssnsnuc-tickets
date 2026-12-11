from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user, require_permission, require_reauth_password
from app.models.identity import User
from app.schemas.bookings import BookingSummaryResponse
from app.schemas.payments import (
    MerchantConfigCreate,
    MerchantConfigResponse,
    PaidBookingCreateRequest,
    PaymentAttemptResponse,
    RefundCreateRequest,
    UpiCallbackRequest,
)
from app.services import booking_service, merchant_service, payment_service, verification_service

router = APIRouter(prefix="/payments", tags=["Centralized UPI Payments"])


@router.get("/merchant", response_model=MerchantConfigResponse)
async def get_active_merchant(db: AsyncSession = Depends(get_db)):
    return await merchant_service.get_active_merchant_config(db)


@router.get("/merchant/history", response_model=List[MerchantConfigResponse])
async def get_merchant_history(
    _: User = Depends(require_permission("merchant:configure")),
    db: AsyncSession = Depends(get_db),
):
    return await merchant_service.list_merchant_history(db)


@router.put("/merchant", response_model=MerchantConfigResponse)
async def update_merchant_configuration(
    payload: MerchantConfigCreate,
    _: User = Depends(require_permission("merchant:configure")),
    actor: User = Depends(require_reauth_password),
    db: AsyncSession = Depends(get_db),
):
    return await merchant_service.update_merchant_config(db, payload, actor)


@router.post("/bookings/paid", response_model=BookingSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_paid_booking(
    payload: PaidBookingCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    booking, attempt = await payment_service.create_paid_booking_and_attempt(
        db, current_user, payload, idempotency_key=idempotency_key
    )
    summary = booking_service.to_booking_summary(booking)
    summary_dict = summary.model_dump()
    summary_dict["payment_attempt"] = payment_service.to_payment_attempt_response(attempt, event=booking.event).model_dump()
    return summary_dict


@router.post("/bookings/{booking_id}/retry", response_model=PaymentAttemptResponse)
async def retry_payment(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    att = await payment_service.retry_payment_attempt(db, booking_id, current_user)
    return payment_service.to_payment_attempt_response(att)


@router.post("/attempts/{attempt_id}/callback")
async def submit_upi_callback(
    attempt_id: UUID,
    payload: UpiCallbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await payment_service.process_upi_callback(db, attempt_id, payload, current_user)


@router.post("/callbacks/unmatched")
async def submit_unmatched_callback(
    payload: UpiCallbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await payment_service.process_upi_callback(db, None, payload, current_user)


@router.post("/refunds/request")
async def request_manual_refund(
    payload: RefundCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    refund = await verification_service.request_refund(
        db, payload.booking_id, payload.refund_amount_paise, payload.reason, current_user
    )
    return {"id": str(refund.id), "status": refund.status, "refund_amount_paise": refund.refund_amount_paise}
