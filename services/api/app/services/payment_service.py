from datetime import datetime, timedelta, timezone
import re
import secrets
from typing import Optional
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import sha256_hex
from app.models.event import Event, TicketInventory, TicketType
from app.models.identity import User
from app.models.operations import SystemPolicy
from app.models.payment import (
    MerchantTransaction,
    PaymentAttempt,
    PaymentCallbackEvent,
    PaymentVerification,
)
from app.models.ticketing import Booking, BookingAttendee, BookingItem
from app.schemas.bookings import BookingItemSummary
from app.schemas.payments import (
    BookingPaymentStatusResponse,
    PaidBookingCreateRequest,
    PaymentAttemptResponse,
    SubmitUtrRequest,
    SubmitUtrResponse,
    UpiCallbackRequest,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import enqueue_notification
from app.services.booking_service import (
    _booking_load_options,
    _generate_booking_reference,
    _utc,
    _validate_eligibility,
    _validate_event_registration_window_and_form,
)


def normalize_utr(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = re.sub(r"[^A-Z0-9]", "", raw.strip().upper())
    return cleaned or None


_VALID_RAW_UTR_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/]{4,62}[A-Za-z0-9]$")


def validate_and_normalize_utr(raw: Optional[str]) -> tuple[str, str]:
    """
    Validate and normalize a student-submitted or bank UTR / UPI Reference ID as string.
    Preserves leading zeroes and never casts to float/int.
    """
    if not raw or not isinstance(raw, str):
        raise AppError("INVALID_UTR", "Enter a valid UPI Reference / UTR number.")
    trimmed = raw.strip()
    if len(trimmed) < 6 or len(trimmed) > 64 or not _VALID_RAW_UTR_PATTERN.match(trimmed):
        raise AppError(
            "INVALID_UTR",
            "UTR / UPI Reference ID must be 6–64 alphanumeric characters (no spaces or special symbols).",
        )
    normalized = re.sub(r"[^A-Z0-9]", "", trimmed.upper())
    if len(normalized) < 6 or len(normalized) > 48:
        raise AppError(
            "INVALID_UTR",
            "Normalized UTR must contain between 6 and 48 alphanumeric characters.",
        )
    return trimmed, normalized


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


def to_payment_attempt_response(attempt: PaymentAttempt, event: Optional[Event] = None) -> PaymentAttemptResponse:
    snap = attempt.merchant_snapshot_json or {}
    qr_url = (event.payment_qr_url if event and event.payment_qr_url else None) or snap.get("merchant_qr_url")
    upi_id = (event.payment_upi_id if event and event.payment_upi_id else None) or snap.get("merchant_upi_id", "")
    instructions = (
        (event.payment_instructions if event and event.payment_instructions else None)
        or snap.get("payment_instructions")
    )
    display_name = (
        event.organization.name
        if event and getattr(event, "organization", None) is not None
        else snap.get("merchant_display_name", "Event Organizer")
    )
    return PaymentAttemptResponse(
        id=attempt.id,
        booking_id=attempt.booking_id,
        attempt_reference=attempt.attempt_reference,
        status=attempt.status,
        expected_amount_paise=attempt.expected_amount_paise,
        upi_intent_uri=attempt.upi_intent_uri,
        merchant_display_name=display_name,
        merchant_upi_id=upi_id,
        merchant_qr_url=qr_url,
        payment_instructions=instructions,
        callback_received=attempt.callback_received,
        callback_status=attempt.callback_status,
        returned_utr_normalized=attempt.returned_utr_normalized,
        submitted_utr_raw=attempt.submitted_utr_raw,
        submitted_utr_normalized=attempt.submitted_utr_normalized,
        acknowledged_by_student=attempt.acknowledged_by_student,
        verification_deadline_at=attempt.verification_deadline_at,
        hold_reason=attempt.hold_reason,
        is_late_payment=attempt.is_late_payment,
        utr_submission_count=attempt.utr_submission_count,
        duplicate_utr_flagged=attempt.duplicate_utr_flagged,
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

    event = (
        await db.execute(
            select(Event)
            .options(selectinload(Event.ticket_types), selectinload(Event.organization))
            .where(Event.id == payload.event_id)
        )
    ).scalar_one_or_none()
    if not event:
        raise NotFoundError("Event not found.")
    if not event.payment_qr_url or not event.payment_qr_url.strip():
        raise AppError(
            "EVENT_PAYMENT_QR_MISSING",
            "This event does not have a Payment QR Code uploaded by its event admin yet.",
            status_code=400,
        )

    user_loaded = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == user.id))
    ).scalar_one()
    _validate_eligibility(event, user_loaded)
    form_id = await _validate_event_registration_window_and_form(db, event, payload.form_responses)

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

    # Lock inventory rows to validate current availability without deducting seats before payment confirms
    inv_rows = list(
        (
            await db.execute(
                select(TicketInventory)
                .where(TicketInventory.ticket_type_id.in_(requested_ids))
                .order_by(TicketInventory.ticket_type_id.asc())
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    inv_map = {inv.ticket_type_id: inv for inv in inv_rows}

    total_amount_paise = 0
    for item in payload.items:
        tt = tt_map[item.ticket_type_id]
        if item.quantity < tt.min_per_booking or item.quantity > tt.max_per_booking:
            raise AppError("INVALID_TICKET_QUANTITY", f"Invalid quantity for '{tt.name}'.")
        inv = inv_map.get(tt.id)
        if not inv or inv.available_count < item.quantity:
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

    attempt = await _create_attempt_for_booking(db, booking, event=event)
    event_org_name = event.organization.name if getattr(event, "organization", None) else event.title
    pay_dest_label = (
        f"{event_org_name} ({event.payment_upi_id.strip()})"
        if event.payment_upi_id and event.payment_upi_id.strip()
        else f"{event_org_name} (Event Payment QR)"
    )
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
            f"Scan the event's uploaded Payment QR and pay {paise_to_upi_amount(total_amount_paise)} INR to {pay_dest_label}.",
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
    *,
    event: Optional[Event] = None,
) -> PaymentAttempt:
    if event is None and booking.event_id:
        event = (
            await db.execute(
                select(Event).options(selectinload(Event.organization)).where(Event.id == booking.event_id)
            )
        ).scalar_one_or_none()

    if not event or not event.payment_qr_url or not event.payment_qr_url.strip():
        raise AppError(
            "EVENT_PAYMENT_QR_MISSING",
            "This event does not have a Payment QR Code uploaded by its event admin yet.",
            status_code=400,
        )

    effective_upi_id = event.payment_upi_id.strip() if (event.payment_upi_id and event.payment_upi_id.strip()) else ""
    effective_qr_url = event.payment_qr_url.strip()
    effective_instructions = (
        event.payment_instructions
        if event.payment_instructions
        else "Scan the event's UPI QR code using any UPI app, pay the exact amount, and submit your 12-digit UTR."
    )
    effective_display_name = event.organization.name if getattr(event, "organization", None) else event.title

    att_ref = _generate_attempt_reference()
    while (await db.execute(select(PaymentAttempt).where(PaymentAttempt.attempt_reference == att_ref))).scalar_one_or_none():
        att_ref = _generate_attempt_reference()

    upi_uri = (
        build_upi_intent_uri(
            merchant_upi_id=effective_upi_id,
            merchant_display_name=effective_display_name,
            attempt_reference=att_ref,
            booking_reference=booking.booking_reference,
            amount_paise=booking.total_amount_paise,
        )
        if effective_upi_id
        else ""
    )
    snap = {
        "version": 1,
        "merchant_display_name": effective_display_name,
        "merchant_upi_id": effective_upi_id,
        "merchant_qr_url": effective_qr_url,
        "payment_instructions": effective_instructions,
        "event_specific_qr": True,
    }
    attempt = PaymentAttempt(
        booking_id=booking.id,
        attempt_reference=att_ref,
        merchant_config_id=None,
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

    attempt = await _create_attempt_for_booking(db, booking)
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

    # Queue for verification without deducting seat counts until payment is confirmed
    if booking.status == "PENDING_PAYMENT":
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


async def submit_booking_utr(
    db: AsyncSession,
    booking_id: UUID,
    payload: SubmitUtrRequest,
    actor: User,
) -> SubmitUtrResponse:
    """
    Explicit student UTR submission and correction workflow.
    CRITICAL INVARIANT: Storing a UTR NEVER confirms a booking or mints admission tickets.
    """
    if not payload.acknowledged:
        raise AppError(
            "PAYMENT_ACKNOWLEDGEMENT_REQUIRED",
            "Please confirm that you have completed the UPI transfer and entered the correct UTR.",
        )

    raw_utr, norm_utr = validate_and_normalize_utr(payload.utr)
    now = datetime.now(timezone.utc)
    settings = get_settings()

    booking = (
        await db.execute(
            select(Booking)
            .options(selectinload(Booking.items), selectinload(Booking.event))
            .where(Booking.id == booking_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != actor.id:
        raise ForbiddenError("You can only submit payment references for your own bookings.")
    if booking.booking_type != "PAID":
        raise AppError("FREE_BOOKING_NO_PAYMENT", "Free registrations do not require UPI payment.")
    if booking.status in {"CONFIRMED", "CANCELLED", "REFUNDED", "REFUND_PENDING", "REJECTED"}:
        raise ConflictError(
            f"Cannot submit UTR for a booking in '{booking.status}' state.",
            code="BOOKING_NOT_PAYABLE",
        )

    attempt = (
        await db.execute(
            select(PaymentAttempt)
            .where(PaymentAttempt.booking_id == booking.id)
            .order_by(PaymentAttempt.created_at.desc())
            .with_for_update()
        )
    ).scalars().first()
    if not attempt:
        attempt = await _create_attempt_for_booking(db, booking, event=booking.event)

    is_correction = attempt.status in {"ON_HOLD", "RESUBMISSION_REQUIRED", "INFO_REQUESTED"}

    # Idempotent replay if same UTR already submitted and booking is awaiting verification (and not flagged for correction)
    if (
        booking.status == "PENDING_VERIFICATION"
        and not is_correction
        and (attempt.submitted_utr_normalized == norm_utr)
    ):
        return SubmitUtrResponse(
            attempt_id=attempt.id,
            booking_id=booking.id,
            booking_reference=booking.booking_reference,
            booking_status=booking.status,
            payment_status=attempt.status,
            submitted_utr_normalized=norm_utr,
            expected_amount_paise=attempt.expected_amount_paise,
            submitted_at=attempt.submitted_at or now,
            verification_deadline_at=attempt.verification_deadline_at,
            is_late_payment=attempt.is_late_payment,
            duplicate_utr_flagged=attempt.duplicate_utr_flagged,
            message="Payment reference already submitted and queued for verification.",
        )

    if booking.status == "PENDING_VERIFICATION" and not is_correction:
        raise ConflictError(
            "A UTR has already been submitted for this booking and is pending Finance verification.",
            code="UTR_ALREADY_SUBMITTED",
        )

    # Detect duplicate normalized UTR on any OTHER booking or already consumed MerchantTransaction
    other_attempts = list(
        (
            await db.execute(
                select(PaymentAttempt).where(
                    PaymentAttempt.booking_id != booking.id,
                    or_(
                        PaymentAttempt.submitted_utr_normalized == norm_utr,
                        PaymentAttempt.returned_utr_normalized == norm_utr,
                    ),
                )
            )
        )
        .scalars()
        .all()
    )
    consumed_txn = (
        await db.execute(
            select(PaymentVerification)
            .join(MerchantTransaction, PaymentVerification.merchant_transaction_id == MerchantTransaction.id)
            .where(
                PaymentVerification.decision == "APPROVED",
                MerchantTransaction.normalized_utr == norm_utr,
                PaymentVerification.booking_id != booking.id,
            )
        )
    ).scalar_one_or_none()
    has_duplicate = bool(other_attempts or consumed_txn)

    if other_attempts:
        for oa in other_attempts:
            if not oa.duplicate_utr_flagged:
                oa.duplicate_utr_flagged = True

    is_late = booking.status == "EXPIRED" or (
        booking.status == "PENDING_PAYMENT"
        and booking.reservation_expires_at is not None
        and _utc(booking.reservation_expires_at) < now
    )

    # Always append immutable submission/correction event into payment_callback_events
    ev_seq = attempt.utr_submission_count + 1
    idem_hash = sha256_hex(f"utr-submit|{attempt.id}|{norm_utr}|{ev_seq}|{now.isoformat()}")
    db.add(
        PaymentCallbackEvent(
            payment_attempt_id=attempt.id,
            attempt_reference_raw=attempt.attempt_reference,
            idempotency_hash=idem_hash,
            source_app=payload.source_app or "STUDENT_WEB_UTR",
            client_status="LATE_UTR_SUBMITTED" if is_late else ("UTR_CORRECTED" if is_correction else "UTR_SUBMITTED"),
            returned_txn_ref=raw_utr,
            returned_txn_id=None,
            raw_payload_json={
                "utr_raw": raw_utr,
                "utr_normalized": norm_utr,
                "acknowledged": True,
                "previous_utr": attempt.submitted_utr_normalized,
                "submission_seq": ev_seq,
                "is_late_payment": is_late,
            },
            processing_status="LATE_AFTER_EXPIRY" if is_late else ("UTR_CORRECTED" if is_correction else "PROCESSED"),
        )
    )

    attempt.submitted_utr_raw = raw_utr
    attempt.submitted_utr_normalized = norm_utr
    attempt.returned_utr_raw = raw_utr
    attempt.returned_utr_normalized = norm_utr
    attempt.acknowledged_by_student = True
    attempt.utr_submission_count = ev_seq
    attempt.duplicate_utr_flagged = has_duplicate
    attempt.submitted_at = attempt.submitted_at or now
    attempt.callback_status = attempt.callback_status or "UTR_SUBMITTED"
    attempt.hold_reason = None

    event_title = booking.event.title if booking.event else "Event Pass"

    if is_late:
        attempt.is_late_payment = True
        attempt.status = "UNMATCHED"
        booking.status = "EXPIRED"
        msg = (
            "Your reservation window had expired before UTR submission. "
            "Your reference has been recorded as a late-payment exception for Finance review."
        )
    else:
        if booking.status == "PENDING_PAYMENT":
            booking.status = "PENDING_VERIFICATION"

        attempt.status = "UNDER_REVIEW" if has_duplicate else "AWAITING_RECONCILIATION"
        attempt.verification_deadline_at = now + timedelta(hours=settings.VERIFICATION_OVERDUE_HOURS)
        msg = (
            "Payment submitted successfully. Our technical team will verify your payment against official bank records."
        )

    student = (await db.execute(select(User).where(User.id == actor.id))).scalar_one()
    amount_display = f"₹{paise_to_upi_amount(booking.total_amount_paise)}"
    await enqueue_notification(
        db,
        user_id=actor.id,
        recipient_email=student.email,
        event_type="PAYMENT_SUBMITTED",
        template_id="PAYMENT_SUBMITTED",
        title="Payment Submitted for Verification",
        subject=f"Payment submitted — {event_title}",
        body_paragraphs=[
            "Your UPI transaction reference has been received and queued for verification by SSN Lakshya Finance.",
            "Your admission ticket and QR pass will be activated as soon as our team verifies the credit in official bank records.",
        ],
        meta_rows=[
            ("Event", event_title),
            ("Booking Reference", booking.booking_reference),
            ("Amount", amount_display),
            ("Submitted UTR", norm_utr),
            ("Status", "Late Payment Review" if is_late else "Pending Manual Verification"),
        ],
        cta_label="Check Booking Status",
        cta_url=f"{settings.WEB_URL.rstrip('/')}/bookings/{booking.id}/pay",
        dedup_key=f"payment_submitted:{attempt.id}:{ev_seq}",
    )

    await record_audit_log(
        db,
        action="PAYMENT_UTR_CORRECTED" if is_correction else "PAYMENT_UTR_SUBMITTED",
        entity_type="payment_attempt",
        entity_id=str(attempt.id),
        actor_user_id=actor.id,
        event_id=booking.event_id,
        after_json={
            "booking_reference": booking.booking_reference,
            "submitted_utr_normalized": norm_utr,
            "duplicate_utr_flagged": has_duplicate,
            "is_late_payment": is_late,
            "booking_status": booking.status,
        },
    )
    await db.commit()
    return SubmitUtrResponse(
        attempt_id=attempt.id,
        booking_id=booking.id,
        booking_reference=booking.booking_reference,
        booking_status=booking.status,
        payment_status=attempt.status,
        submitted_utr_normalized=norm_utr,
        expected_amount_paise=attempt.expected_amount_paise,
        submitted_at=attempt.submitted_at or now,
        verification_deadline_at=attempt.verification_deadline_at,
        is_late_payment=attempt.is_late_payment,
        duplicate_utr_flagged=attempt.duplicate_utr_flagged,
        message=msg,
    )


async def get_booking_payment_status(
    db: AsyncSession,
    booking_id: UUID,
    actor: User,
) -> BookingPaymentStatusResponse:
    booking = (
        await db.execute(
            select(Booking)
            .options(*_booking_load_options())
            .where(Booking.id == booking_id)
        )
    ).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != actor.id:
        raise ForbiddenError("Access denied.")

    buyer = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == booking.user_id))
    ).scalar_one_or_none()

    attempt = (
        await db.execute(
            select(PaymentAttempt)
            .where(PaymentAttempt.booking_id == booking.id)
            .order_by(PaymentAttempt.created_at.desc())
        )
    ).scalars().first()

    latest_verif = (
        await db.execute(
            select(PaymentVerification)
            .where(PaymentVerification.booking_id == booking.id)
            .order_by(PaymentVerification.decided_at.desc())
        )
    ).scalars().first()

    is_on_hold_or_resubmit = bool(attempt and attempt.status in {"ON_HOLD", "RESUBMISSION_REQUIRED", "INFO_REQUESTED"})
    can_submit = booking.status == "PENDING_PAYMENT" and booking.booking_type == "PAID"
    can_correct = booking.status in {"PENDING_PAYMENT", "PENDING_VERIFICATION"} and is_on_hold_or_resubmit
    terminal = booking.status in {"CONFIRMED", "CANCELLED", "REJECTED", "REFUNDED"}

    ev = booking.event
    buyer_profile = buyer.profile if buyer else None
    lead_att = next((a for a in booking.attendees if a.is_team_leader), None) or (booking.attendees[0] if booking.attendees else None)

    return BookingPaymentStatusResponse(
        booking_id=booking.id,
        booking_reference=booking.booking_reference,
        booking_status=booking.status,
        event_id=booking.event_id,
        event_slug=ev.slug if ev else None,
        event_title=ev.title if ev else "Campus Pass",
        event_poster_url=ev.poster_url if ev else None,
        event_venue_name=(ev.venue.name if ev and ev.venue else (ev.custom_venue_name if ev else None)),
        event_start_at=ev.start_at if ev else None,
        organization_name=(ev.organization.name if ev and ev.organization else None),
        buyer_name=(lead_att.full_name if lead_att else None) or (buyer_profile.full_name if buyer_profile else None) or (buyer.email if buyer else None),
        buyer_email=(lead_att.email if lead_att else None) or (buyer.email if buyer else None),
        buyer_phone=(lead_att.phone if lead_att else None) or (buyer_profile.phone if buyer_profile else None),
        buyer_institution=(lead_att.institution if lead_att else None) or (buyer_profile.institution if buyer_profile else None),
        items=[
            BookingItemSummary(
                ticket_type_id=it.ticket_type_id,
                ticket_type_name=it.ticket_type.name if it.ticket_type else "Ticket",
                quantity=it.quantity,
                unit_price_paise=it.unit_price_paise,
                subtotal_paise=it.subtotal_paise,
            )
            for it in booking.items
        ],
        expected_amount_paise=booking.total_amount_paise,
        reservation_expires_at=booking.reservation_expires_at,
        active_attempt=to_payment_attempt_response(attempt, event=booking.event) if attempt else None,
        latest_decision=latest_verif.decision if latest_verif else None,
        latest_rejection_reason=latest_verif.rejection_reason if latest_verif else None,
        latest_hold_reason=attempt.hold_reason if attempt else None,
        tickets_available=(booking.status == "CONFIRMED"),
        can_submit_utr=can_submit,
        can_correct_utr=can_correct,
        terminal=terminal,
    )


async def list_booking_payment_history(
    db: AsyncSession,
    booking_id: UUID,
    actor: User,
) -> dict:
    booking = (
        await db.execute(select(Booking).where(Booking.id == booking_id))
    ).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != actor.id:
        raise ForbiddenError("Access denied.")

    attempts = list(
        (
            await db.execute(
                select(PaymentAttempt)
                .where(PaymentAttempt.booking_id == booking.id)
                .order_by(PaymentAttempt.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    verifs = list(
        (
            await db.execute(
                select(PaymentVerification)
                .where(PaymentVerification.booking_id == booking.id)
                .order_by(PaymentVerification.decided_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "booking_id": str(booking.id),
        "booking_reference": booking.booking_reference,
        "booking_status": booking.status,
        "attempts": [to_payment_attempt_response(a).model_dump() for a in attempts],
        "decisions": [
            {
                "id": str(v.id),
                "decision": v.decision,
                "reason": v.rejection_reason,
                "verification_source": v.verification_source,
                "decided_at": v.decided_at.isoformat(),
            }
            for v in verifs
        ],
    }
