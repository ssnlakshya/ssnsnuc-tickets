from datetime import datetime, timedelta, timezone
import re
import secrets
from typing import Optional
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import sha256_hex
from app.models.event import Event, TicketInventory, TicketType
from app.models.identity import User
from app.models.operations import SystemPolicy
from app.models.payment import MerchantConfiguration, PaymentAttempt, PaymentCallbackEvent
from app.models.ticketing import Booking, BookingAttendee, BookingItem
from app.schemas.payments import PaidBookingCreateRequest, PaymentAttemptResponse, UpiCallbackRequest
from app.services.audit_service import record_audit_log
from app.services.notification_service import enqueue_notification
from app.services.booking_service import (
    _booking_load_options,
    _generate_booking_reference,
    _utc,
    _validate_eligibility,
    _validate_event_registration_window_and_form,
)
from app.services.merchant_service import get_active_merchant_config


def normalize_utr(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = re.sub(r"[^A-Z0-9]", "", raw.strip().upper())
    return cleaned or None


def paise_to_upi_amount(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02d}"


def build_upi_intent_uri(
    *,
    merchant_upi_id: str,
    merchant_display_name: str,
    attempt_reference: str,
    booking_reference: str,
    amount_paise: int,
) -> str:
    pa = quote(merchant_upi_id, safe="@.")
    pn = quote(merchant_display_name, safe="")
    tr = quote(attempt_reference, safe="-_")
    tn = quote(f"SSN SNUC {booking_reference}", safe="")
    am = paise_to_upi_amount(amount_paise)
    return f"upi://pay?pa={pa}&pn={pn}&tr={tr}&tn={tn}&am={am}&cu=INR"


def _generate_attempt_reference() -> str:
    return f"ATT-{secrets.token_hex(4).upper()}"


def to_payment_attempt_response(attempt: PaymentAttempt) -> PaymentAttemptResponse:
    snap = attempt.merchant_snapshot_json or {}
    return PaymentAttemptResponse(
        id=attempt.id,
        booking_id=attempt.booking_id,
        attempt_reference=attempt.attempt_reference,
        status=attempt.status,
        expected_amount_paise=attempt.expected_amount_paise,
        upi_intent_uri=attempt.upi_intent_uri,
        merchant_display_name=snap.get("merchant_display_name", "SSN Lakshya"),
        merchant_upi_id=snap.get("merchant_upi_id", ""),
        merchant_qr_url=snap.get("merchant_qr_url"),
        payment_instructions=snap.get("payment_instructions"),
        callback_received=attempt.callback_received,
        callback_status=attempt.callback_status,
        returned_utr_normalized=attempt.returned_utr_normalized,
        submitted_at=attempt.submitted_at,
        created_at=attempt.created_at,
    )


async def _get_reservation_minutes(db: AsyncSession) -> int:
    pol = (
        await db.execute(select(SystemPolicy).where(SystemPolicy.key == "unpaid_reservation_minutes"))
    ).scalar_one_or_none()
    if pol and isinstance(pol.value_json, dict) and pol.value_json.get("minutes"):
        return int(pol.value_json["minutes"])
    return get_settings().UNPAID_RESERVATION_MINUTES


async def create_paid_booking_and_attempt(
    db: AsyncSession,
    user: User,
    payload: PaidBookingCreateRequest,
    *,
    idempotency_key: Optional[str] = None,
) -> tuple[Booking, PaymentAttempt]:
    if idempotency_key:
        existing = (
            await db.execute(
                select(Booking)
                .options(*_booking_load_options())
                .where(Booking.user_id == user.id, Booking.idempotency_key == idempotency_key)
            )
        ).scalar_one_or_none()
        if existing:
            att = (
                await db.execute(
                    select(PaymentAttempt)
                    .where(PaymentAttempt.booking_id == existing.id)
                    .order_by(PaymentAttempt.created_at.desc())
                )
            ).scalars().first()
            if att:
                return existing, att

    merchant = await get_active_merchant_config(db)

    event = (
        await db.execute(select(Event).options(selectinload(Event.ticket_types)).where(Event.id == payload.event_id))
    ).scalar_one_or_none()
    if not event:
        raise NotFoundError("Event not found.")

    user_loaded = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == user.id))
    ).scalar_one()
    _validate_eligibility(event, user_loaded)
    form_id = await _validate_event_registration_window_and_form(db, event, payload.form_responses)

    existing_active = (
        await db.execute(
            select(Booking).where(
                Booking.user_id == user.id,
                Booking.event_id == event.id,
                Booking.status.in_(["PENDING_PAYMENT", "PENDING_VERIFICATION", "CONFIRMED"]),
            )
        )
    ).scalar_one_or_none()
    if existing_active:
        raise ConflictError(
            "You already have an active booking for this event.",
            code="DUPLICATE_REGISTRATION",
        )

    if event.is_team_event:
        if not payload.team_name or not payload.team_name.strip():
            raise AppError("TEAM_NAME_REQUIRED", "Team name is required for team events.")
        att_count = len(payload.attendees)
        if att_count < event.min_team_size or att_count > event.max_team_size:
            raise AppError(
                "INVALID_TEAM_SIZE",
                f"Team must have between {event.min_team_size} and {event.max_team_size} members.",
            )

    requested_ids = sorted({it.ticket_type_id for it in payload.items})
    tt_rows = list(
        (
            await db.execute(
                select(TicketType).where(
                    TicketType.id.in_(requested_ids),
                    TicketType.event_id == event.id,
                    TicketType.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    tt_map = {t.id: t for t in tt_rows}
    if len(tt_map) != len(requested_ids):
        raise NotFoundError("One or more selected ticket categories are invalid.")

    # Lock inventory rows
    await db.execute(
        select(TicketInventory)
        .where(TicketInventory.ticket_type_id.in_(requested_ids))
        .order_by(TicketInventory.ticket_type_id.asc())
        .with_for_update()
    )

    total_amount_paise = 0
    for item in payload.items:
        tt = tt_map[item.ticket_type_id]
        if item.quantity < tt.min_per_booking or item.quantity > tt.max_per_booking:
            raise AppError("INVALID_TICKET_QUANTITY", f"Invalid quantity for '{tt.name}'.")
        upd = await db.execute(
            update(TicketInventory)
            .where(TicketInventory.ticket_type_id == tt.id, TicketInventory.available_count >= item.quantity)
            .values(
                available_count=TicketInventory.available_count - item.quantity,
                reserved_count=TicketInventory.reserved_count + item.quantity,
            )
        )
        if upd.rowcount != 1:
            raise ConflictError(f"Inventory exhausted for '{tt.name}'.", code="INVENTORY_EXHAUSTED")
        total_amount_paise += tt.price_paise * item.quantity

    if total_amount_paise <= 0:
        raise AppError("ZERO_AMOUNT_USE_FREE_BOOKING", "Free tickets must use the free booking endpoint.")

    ttl_minutes = await _get_reservation_minutes(db)
    now = datetime.now(timezone.utc)
    booking_ref = _generate_booking_reference()
    while (await db.execute(select(Booking).where(Booking.booking_reference == booking_ref))).scalar_one_or_none():
        booking_ref = _generate_booking_reference()

    booking = Booking(
        booking_reference=booking_ref,
        user_id=user.id,
        event_id=event.id,
        festival_id=event.festival_id,
        booking_type="PAID",
        total_amount_paise=total_amount_paise,
        status="PENDING_PAYMENT",
        idempotency_key=idempotency_key,
        reservation_expires_at=now + timedelta(minutes=ttl_minutes),
        form_id=form_id,
        form_responses_json=payload.form_responses,
        is_team_booking=event.is_team_event or payload.is_team_booking,
        team_name=payload.team_name.strip() if payload.team_name else None,
    )
    db.add(booking)
    await db.flush()

    first_item_id = None
    for item in payload.items:
        tt = tt_map[item.ticket_type_id]
        bi = BookingItem(
            booking_id=booking.id,
            ticket_type_id=tt.id,
            quantity=item.quantity,
            unit_price_paise=tt.price_paise,
            subtotal_paise=tt.price_paise * item.quantity,
        )
        db.add(bi)
        await db.flush()
        if first_item_id is None:
            first_item_id = bi.id

    if not payload.attendees:
        default_name = user_loaded.profile.full_name if user_loaded.profile else user_loaded.email
        db.add(
            BookingAttendee(
                booking_id=booking.id,
                booking_item_id=first_item_id,
                user_id=user.id,
                full_name=default_name,
                email=user_loaded.email,
                phone=user_loaded.profile.phone if user_loaded.profile else None,
                institution=user_loaded.profile.institution if user_loaded.profile else None,
                roll_number=user_loaded.profile.roll_number if user_loaded.profile else None,
                is_team_leader=True,
            )
        )
    else:
        for idx, att in enumerate(payload.attendees):
            db.add(
                BookingAttendee(
                    booking_id=booking.id,
                    booking_item_id=first_item_id,
                    user_id=user.id if idx == 0 else None,
                    full_name=att.full_name.strip(),
                    email=att.email,
                    phone=att.phone,
                    institution=att.institution,
                    roll_number=att.roll_number,
                    is_team_leader=att.is_team_leader or (idx == 0),
                )
            )

    attempt = await _create_attempt_for_booking(db, booking, merchant)
    await enqueue_notification(
        db,
        user_id=user.id,
        recipient_email=user_loaded.email,
        event_type="PAID_BOOKING_CREATED",
        template_id="PAID_BOOKING_CREATED",
        title=f"Complete Payment — {event.title}",
        subject=f"Booking Reserved ({booking.booking_reference})",
        body_paragraphs=[
            f"Your seats for {event.title} are reserved for {ttl_minutes} minutes.",
            f"Pay {paise_to_upi_amount(total_amount_paise)} INR to {merchant.merchant_display_name} ({merchant.merchant_upi_id}).",
        ],
        meta_rows=[
            ("Booking Reference", booking.booking_reference),
            ("Amount", f"INR {paise_to_upi_amount(total_amount_paise)}"),
        ],
        dedup_key=f"paid_created:{booking.id}",
    )
    await record_audit_log(
        db,
        action="PAID_BOOKING_INITIATED",
        entity_type="booking",
        entity_id=str(booking.id),
        actor_user_id=user.id,
        event_id=event.id,
        after_json={
            "booking_reference": booking.booking_reference,
            "attempt_reference": attempt.attempt_reference,
            "expected_amount_paise": total_amount_paise,
        },
    )
    await db.commit()

    booking_loaded = (
        await db.execute(select(Booking).options(*_booking_load_options()).where(Booking.id == booking.id))
    ).scalar_one()
    return booking_loaded, attempt


async def _create_attempt_for_booking(
    db: AsyncSession,
    booking: Booking,
    merchant: MerchantConfiguration,
) -> PaymentAttempt:
    att_ref = _generate_attempt_reference()
    while (await db.execute(select(PaymentAttempt).where(PaymentAttempt.attempt_reference == att_ref))).scalar_one_or_none():
        att_ref = _generate_attempt_reference()

    upi_uri = build_upi_intent_uri(
        merchant_upi_id=merchant.merchant_upi_id,
        merchant_display_name=merchant.merchant_display_name,
        attempt_reference=att_ref,
        booking_reference=booking.booking_reference,
        amount_paise=booking.total_amount_paise,
    )
    snap = {
        "version": merchant.version,
        "merchant_display_name": merchant.merchant_display_name,
        "merchant_upi_id": merchant.merchant_upi_id,
        "merchant_qr_url": merchant.merchant_qr_url,
        "payment_instructions": merchant.payment_instructions,
        "environment": merchant.environment,
    }
    attempt = PaymentAttempt(
        booking_id=booking.id,
        attempt_reference=att_ref,
        merchant_config_id=merchant.id,
        merchant_snapshot_json=snap,
        expected_amount_paise=booking.total_amount_paise,
        upi_intent_uri=upi_uri,
        status="INITIATED",
    )
    db.add(attempt)
    await db.flush()
    return attempt


async def retry_payment_attempt(db: AsyncSession, booking_id: UUID, user: User) -> PaymentAttempt:
    booking = (await db.execute(select(Booking).where(Booking.id == booking_id).with_for_update())).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != user.id:
        raise ForbiddenError("Access denied.")
    if booking.status != "PENDING_PAYMENT":
        raise ConflictError(f"Cannot retry payment for booking in status '{booking.status}'.")
    now = datetime.now(timezone.utc)
    if booking.reservation_expires_at and _utc(booking.reservation_expires_at) < now:
        raise ConflictError("Reservation window has expired.", code="BOOKING_EXPIRED")

    merchant = await get_active_merchant_config(db)
    attempt = await _create_attempt_for_booking(db, booking, merchant)
    await db.commit()
    return attempt


async def process_upi_callback(
    db: AsyncSession,
    attempt_id: Optional[UUID],
    payload: UpiCallbackRequest,
    actor: User,
) -> dict:
    """
    Defensive UPI callback & manual return handler.
    CRITICAL INVARIANT: A callback NEVER confirms a booking or mints tickets.
    """
    raw_dump = payload.model_dump()
    # Deterministic idempotency signature per attempt + payload fields
    sig_source = f"{attempt_id}|{payload.attempt_reference}|{payload.source_app}|{payload.status}|{payload.txn_ref}|{payload.txn_id}|{payload.raw_query}|{payload.submitted_without_callback}"
    idem_hash = sha256_hex(sig_source)

    dup_event = (
        await db.execute(select(PaymentCallbackEvent).where(PaymentCallbackEvent.idempotency_hash == idem_hash))
    ).scalar_one_or_none()
    if dup_event:
        return {
            "processing_status": "IGNORED_DUPLICATE",
            "message": "Duplicate callback ignored idempotently.",
            "payment_status": None,
            "booking_status": None,
        }

    attempt = None
    if attempt_id:
        attempt = (
            await db.execute(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
        ).scalar_one_or_none()
    elif payload.attempt_reference:
        attempt = (
            await db.execute(
                select(PaymentAttempt)
                .where(PaymentAttempt.attempt_reference == payload.attempt_reference.strip())
                .with_for_update()
            )
        ).scalar_one_or_none()

    if not attempt:
        cb = PaymentCallbackEvent(
            payment_attempt_id=None,
            attempt_reference_raw=payload.attempt_reference,
            idempotency_hash=idem_hash,
            source_app=payload.source_app,
            client_status=payload.status,
            returned_txn_ref=payload.txn_ref,
            returned_txn_id=payload.txn_id,
            raw_payload_json=raw_dump,
            processing_status="UNMATCHED_ATTEMPT",
        )
        db.add(cb)
        await db.commit()
        return {
            "processing_status": "UNMATCHED_ATTEMPT",
            "message": "Callback recorded for manual review (no matching attempt).",
            "payment_status": None,
            "booking_status": None,
        }

    booking = (
        await db.execute(
            select(Booking)
            .options(selectinload(Booking.items))
            .where(Booking.id == attempt.booking_id)
            .with_for_update()
        )
    ).scalar_one()

    if booking.user_id != actor.id:
        raise ForbiddenError("Cannot submit payment callback for another user's booking.")

    # Malformed check: raw_query provided with unparseable garbage or missing everything except unknown status
    status_norm = (payload.status or "").strip().upper()
    utr_norm = normalize_utr(payload.txn_ref or payload.txn_id)

    # Handle late callback after expiry
    now = datetime.now(timezone.utc)
    if booking.status == "EXPIRED" or (
        booking.status == "PENDING_PAYMENT" and booking.reservation_expires_at and _utc(booking.reservation_expires_at) < now
    ):
        cb = PaymentCallbackEvent(
            payment_attempt_id=attempt.id,
            attempt_reference_raw=payload.attempt_reference or attempt.attempt_reference,
            idempotency_hash=idem_hash,
            source_app=payload.source_app,
            client_status=status_norm or None,
            returned_txn_ref=payload.txn_ref,
            returned_txn_id=payload.txn_id,
            raw_payload_json=raw_dump,
            processing_status="LATE_AFTER_EXPIRY",
        )
        db.add(cb)
        attempt.callback_received = True
        attempt.callback_status = status_norm or "LATE"
        if payload.txn_ref:
            attempt.returned_utr_raw = payload.txn_ref
            attempt.returned_utr_normalized = utr_norm
        attempt.status = "UNMATCHED"
        attempt.submitted_at = attempt.submitted_at or now
        await db.commit()
        return {
            "processing_status": "LATE_AFTER_EXPIRY",
            "message": "Reservation expired before payment return. Flagged for Finance review.",
            "payment_status": attempt.status,
            "booking_status": booking.status,
        }

    # Failure or explicit user cancellation in UPI app
    if status_norm in {"FAILURE", "FAILED", "DECLINED"}:
        cb = PaymentCallbackEvent(
            payment_attempt_id=attempt.id,
            attempt_reference_raw=attempt.attempt_reference,
            idempotency_hash=idem_hash,
            source_app=payload.source_app,
            client_status=status_norm,
            returned_txn_ref=payload.txn_ref,
            returned_txn_id=payload.txn_id,
            raw_payload_json=raw_dump,
            processing_status="PROCESSED",
        )
        db.add(cb)
        attempt.callback_received = True
        attempt.callback_status = status_norm
        attempt.status = "FAILED"
        await db.commit()
        return {
            "processing_status": "PROCESSED",
            "message": "UPI app reported payment failure. You may retry while your reservation is active.",
            "payment_status": attempt.status,
            "booking_status": booking.status,
        }

    if status_norm in {"CANCELLED", "CANCELED", "ABORTED", "USER_CANCELLED"}:
        cb = PaymentCallbackEvent(
            payment_attempt_id=attempt.id,
            attempt_reference_raw=attempt.attempt_reference,
            idempotency_hash=idem_hash,
            source_app=payload.source_app,
            client_status=status_norm,
            returned_txn_ref=payload.txn_ref,
            returned_txn_id=payload.txn_id,
            raw_payload_json=raw_dump,
            processing_status="PROCESSED",
        )
        db.add(cb)
        attempt.callback_received = True
        attempt.callback_status = status_norm
        attempt.status = "CANCELLED"
        await db.commit()
        return {
            "processing_status": "PROCESSED",
            "message": "UPI payment was cancelled. You may retry payment before reservation expiry.",
            "payment_status": attempt.status,
            "booking_status": booking.status,
        }

    # Valid return / submitted / partial / success-like client payload -> move to AWAITING_RECONCILIATION
    cb = PaymentCallbackEvent(
        payment_attempt_id=attempt.id,
        attempt_reference_raw=attempt.attempt_reference,
        idempotency_hash=idem_hash,
        source_app=payload.source_app,
        client_status=status_norm or ("SUBMITTED" if payload.submitted_without_callback else "NO_STATUS"),
        returned_txn_ref=payload.txn_ref,
        returned_txn_id=payload.txn_id,
        raw_payload_json=raw_dump,
        processing_status="PROCESSED",
    )
    db.add(cb)

    attempt.callback_received = not payload.submitted_without_callback
    attempt.callback_status = status_norm or ("NO_CALLBACK" if payload.submitted_without_callback else "PARTIAL")
    if payload.txn_ref or payload.txn_id:
        attempt.returned_utr_raw = payload.txn_ref or payload.txn_id
        attempt.returned_utr_normalized = utr_norm
    attempt.submitted_at = attempt.submitted_at or now
    if attempt.status in {"INITIATED", "AWAITING_UPI_RESPONSE", "RESUBMISSION_REQUIRED"}:
        attempt.status = "AWAITING_RECONCILIATION"

    # Hold inventory safely in pending_verification_count (never silently release!)
    if booking.status == "PENDING_PAYMENT":
        tt_ids = sorted({it.ticket_type_id for it in booking.items})
        await db.execute(
            select(TicketInventory)
            .where(TicketInventory.ticket_type_id.in_(tt_ids))
            .order_by(TicketInventory.ticket_type_id.asc())
            .with_for_update()
        )
        for item in booking.items:
            await db.execute(
                update(TicketInventory)
                .where(
                    TicketInventory.ticket_type_id == item.ticket_type_id,
                    TicketInventory.reserved_count >= item.quantity,
                )
                .values(
                    reserved_count=TicketInventory.reserved_count - item.quantity,
                    pending_verification_count=TicketInventory.pending_verification_count + item.quantity,
                )
            )
        booking.status = "PENDING_VERIFICATION"

    await record_audit_log(
        db,
        action="PAYMENT_SUBMITTED_FOR_RECONCILIATION",
        entity_type="payment_attempt",
        entity_id=str(attempt.id),
        actor_user_id=actor.id,
        event_id=booking.event_id,
        after_json={
            "callback_status": attempt.callback_status,
            "has_utr": bool(attempt.returned_utr_normalized),
            "booking_status": booking.status,
        },
    )
    await db.commit()
    return {
        "processing_status": "PROCESSED",
        "message": "Payment submitted. Awaiting bank CSV reconciliation and Finance verification.",
        "payment_status": attempt.status,
        "booking_status": booking.status,
    }


async def expire_unpaid_reservations(db: AsyncSession) -> int:
    """Release inventory for unpaid PENDING_PAYMENT bookings past TTL. Never touches PENDING_VERIFICATION."""
    now = datetime.now(timezone.utc)
    expired_bookings = list(
        (
            await db.execute(
                select(Booking)
                .options(selectinload(Booking.items))
                .where(Booking.status == "PENDING_PAYMENT", Booking.reservation_expires_at < now)
                .with_for_update(skip_locked=True)
            )
        )
        .scalars()
        .all()
    )
    count = 0
    for booking in expired_bookings:
        tt_ids = sorted({it.ticket_type_id for it in booking.items})
        await db.execute(
            select(TicketInventory)
            .where(TicketInventory.ticket_type_id.in_(tt_ids))
            .order_by(TicketInventory.ticket_type_id.asc())
            .with_for_update()
        )
        for item in booking.items:
            await db.execute(
                update(TicketInventory)
                .where(
                    TicketInventory.ticket_type_id == item.ticket_type_id,
                    TicketInventory.reserved_count >= item.quantity,
                )
                .values(
                    reserved_count=TicketInventory.reserved_count - item.quantity,
                    available_count=TicketInventory.available_count + item.quantity,
                )
            )
        booking.status = "EXPIRED"
        await db.execute(
            update(PaymentAttempt)
            .where(
                PaymentAttempt.booking_id == booking.id,
                PaymentAttempt.status.in_(["INITIATED", "AWAITING_UPI_RESPONSE", "FAILED", "CANCELLED"]),
            )
            .values(status="EXPIRED")
        )
        count += 1
    if count:
        await db.commit()
    return count
