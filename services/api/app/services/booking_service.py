from datetime import datetime, timezone
import secrets
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.models.event import Event, EventRegistrationForm, TicketInventory, TicketType
from app.models.identity import User
from app.models.ticketing import (
    Booking,
    BookingAttendee,
    BookingItem,
    Ticket,
    WaitlistEntry,
)
from app.schemas.bookings import (
    BookingItemSummary,
    BookingSummaryResponse,
    FreeBookingCreateRequest,
    WaitlistJoinRequest,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import enqueue_notification
from app.services.ticket_service import mint_tickets_for_confirmed_booking, to_ticket_pass_response


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _generate_booking_reference() -> str:
    year = datetime.now(timezone.utc).year
    return f"SSNSNUC-{year}-{secrets.token_hex(3).upper()}"


def _booking_load_options():
    return [
        selectinload(Booking.event).selectinload(Event.organization),
        selectinload(Booking.event).selectinload(Event.venue),
        selectinload(Booking.festival),
        selectinload(Booking.items).selectinload(BookingItem.ticket_type),
        selectinload(Booking.attendees),
        selectinload(Booking.tickets).selectinload(Ticket.attendee),
        selectinload(Booking.tickets).selectinload(Ticket.ticket_type),
        selectinload(Booking.tickets).selectinload(Ticket.event).selectinload(Event.organization),
        selectinload(Booking.tickets).selectinload(Ticket.event).selectinload(Event.venue),
        selectinload(Booking.tickets).selectinload(Ticket.festival),
    ]


def to_booking_summary(booking: Booking) -> BookingSummaryResponse:
    return BookingSummaryResponse(
        id=booking.id,
        booking_reference=booking.booking_reference,
        event_id=booking.event_id,
        event_title=booking.event.title if booking.event else None,
        festival_id=booking.festival_id,
        festival_name=booking.festival.name if booking.festival else None,
        booking_type=booking.booking_type,
        total_amount_paise=booking.total_amount_paise,
        status=booking.status,
        reservation_expires_at=booking.reservation_expires_at,
        is_team_booking=booking.is_team_booking,
        team_name=booking.team_name,
        created_at=booking.created_at,
        confirmed_at=booking.confirmed_at,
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
        tickets=[to_ticket_pass_response(t, include_qr=(booking.status == "CONFIRMED")) for t in booking.tickets],
    )


def _validate_eligibility(event: Event, user: User) -> None:
    inst = user.profile.institution if user.profile else "EXTERNAL"
    policy = event.eligibility_policy
    if policy == "SSN_ONLY" and inst != "SSN":
        raise ForbiddenError("This event is restricted to SSN students only.", code="ELIGIBILITY_RESTRICTED")
    if policy == "SNUC_ONLY" and inst != "SNUC":
        raise ForbiddenError("This event is restricted to SNUC students only.", code="ELIGIBILITY_RESTRICTED")
    if policy == "SSN_SNUC" and inst not in {"SSN", "SNUC"}:
        raise ForbiddenError("This event is restricted to SSN & SNUC students.", code="ELIGIBILITY_RESTRICTED")


async def _validate_event_registration_window_and_form(
    db: AsyncSession,
    event: Event,
    form_responses: Optional[dict],
) -> Optional[UUID]:
    now = datetime.now(timezone.utc)
    if event.status != "PUBLISHED":
        raise ConflictError("Event is not open for registration.", code="EVENT_NOT_PUBLISHED")
    if event.reg_open_at and now < _utc(event.reg_open_at):
        raise ConflictError("Registration has not opened yet.", code="REGISTRATION_NOT_OPEN")
    if event.reg_close_at and now > _utc(event.reg_close_at):
        raise ConflictError("Registration window has closed.", code="REGISTRATION_CLOSED")

    active_form = (
        await db.execute(
            select(EventRegistrationForm)
            .options(selectinload(EventRegistrationForm.fields))
            .where(EventRegistrationForm.event_id == event.id, EventRegistrationForm.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if active_form:
        responses = form_responses or {}
        for fld in active_form.fields:
            if fld.is_required:
                val = responses.get(fld.field_key)
                if val is None or (isinstance(val, str) and not val.strip()):
                    raise AppError("MISSING_FORM_FIELD", f"Registration field '{fld.label}' is required.")
        return active_form.id
    return None


async def create_free_booking(
    db: AsyncSession,
    user: User,
    payload: FreeBookingCreateRequest,
    *,
    idempotency_key: Optional[str] = None,
) -> Booking:
    # 1. Idempotency check
    if idempotency_key:
        existing = (
            await db.execute(
                select(Booking)
                .options(*_booking_load_options())
                .where(Booking.user_id == user.id, Booking.idempotency_key == idempotency_key)
            )
        ).scalar_one_or_none()
        if existing:
            return existing

    # 2. Load event & validate eligibility / registration window / custom form
    event = (
        await db.execute(
            select(Event)
            .options(selectinload(Event.ticket_types))
            .where(Event.id == payload.event_id)
        )
    ).scalar_one_or_none()
    if not event:
        raise NotFoundError("Event not found.")

    # Ensure user profile is loaded
    user_loaded = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == user.id))
    ).scalar_one()
    _validate_eligibility(event, user_loaded)
    form_id = await _validate_event_registration_window_and_form(db, event, payload.form_responses)

    # 3. Duplicate active registration prevention on same event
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
            "You already have an active booking or registration for this event.",
            code="DUPLICATE_REGISTRATION",
        )

    # 4. Validate team size if team event
    if event.is_team_event:
        if not payload.team_name or not payload.team_name.strip():
            raise AppError("TEAM_NAME_REQUIRED", "Team name is required for team events.")
        att_count = len(payload.attendees)
        if att_count < event.min_team_size or att_count > event.max_team_size:
            raise AppError(
                "INVALID_TEAM_SIZE",
                f"Team must have between {event.min_team_size} and {event.max_team_size} members.",
            )
        emails = [a.email.strip().lower() for a in payload.attendees if a.email]
        if len(emails) != len(set(emails)):
            raise AppError("DUPLICATE_TEAM_MEMBER", "Duplicate team member emails are not permitted.")

    # 5. Lock ticket_inventory rows in deterministic ID order to prevent deadlocks & overselling
    requested_ids = sorted({item.ticket_type_id for item in payload.items})
    tt_rows = list(
        (
            await db.execute(
                select(TicketType)
                .where(TicketType.id.in_(requested_ids), TicketType.event_id == event.id, TicketType.is_active.is_(True))
            )
        )
        .scalars()
        .all()
    )
    tt_map = {t.id: t for t in tt_rows}
    if len(tt_map) != len(requested_ids):
        raise NotFoundError("One or more selected ticket categories are invalid or inactive.")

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

    total_qty = 0
    for item in payload.items:
        tt = tt_map[item.ticket_type_id]
        if tt.price_paise != 0:
            raise AppError(
                "PAID_TICKET_REQUIRES_PAYMENT_FLOW",
                f"Ticket '{tt.name}' is paid and must use the centralized UPI checkout flow.",
            )
        if item.quantity < tt.min_per_booking or item.quantity > tt.max_per_booking:
            raise AppError(
                "INVALID_TICKET_QUANTITY",
                f"Quantity for '{tt.name}' must be between {tt.min_per_booking} and {tt.max_per_booking}.",
            )
        inv = inv_map[tt.id]
        if inv.available_count < item.quantity:
            raise ConflictError(
                f"Only {inv.available_count} seats left for '{tt.name}'.",
                code="INVENTORY_EXHAUSTED",
            )
        upd_res = await db.execute(
            update(TicketInventory)
            .where(
                TicketInventory.ticket_type_id == tt.id,
                TicketInventory.available_count >= item.quantity,
            )
            .values(
                available_count=TicketInventory.available_count - item.quantity,
                confirmed_count=TicketInventory.confirmed_count + item.quantity,
            )
        )
        if upd_res.rowcount != 1:
            raise ConflictError(
                f"Inventory exhausted for '{tt.name}'.",
                code="INVENTORY_EXHAUSTED",
            )
        total_qty += item.quantity

    # 6. Create CONFIRMED booking atomically
    ref = _generate_booking_reference()
    while (await db.execute(select(Booking).where(Booking.booking_reference == ref))).scalar_one_or_none():
        ref = _generate_booking_reference()

    now = datetime.now(timezone.utc)
    booking = Booking(
        booking_reference=ref,
        user_id=user.id,
        event_id=event.id,
        festival_id=event.festival_id,
        booking_type="FREE",
        total_amount_paise=0,
        status="CONFIRMED",
        idempotency_key=idempotency_key,
        form_id=form_id,
        form_responses_json=payload.form_responses,
        is_team_booking=event.is_team_event or payload.is_team_booking,
        team_name=payload.team_name.strip() if payload.team_name else None,
        confirmed_at=now,
    )
    db.add(booking)
    await db.flush()

    created_items: list[BookingItem] = []
    for item in payload.items:
        bi = BookingItem(
            booking_id=booking.id,
            ticket_type_id=item.ticket_type_id,
            quantity=item.quantity,
            unit_price_paise=0,
            subtotal_paise=0,
        )
        db.add(bi)
        created_items.append(bi)
    await db.flush()

    # Attendees (default to registering student if none explicitly provided)
    attendee_inputs = payload.attendees
    if not attendee_inputs:
        default_name = user_loaded.profile.full_name if user_loaded.profile else user_loaded.email
        db.add(
            BookingAttendee(
                booking_id=booking.id,
                booking_item_id=created_items[0].id,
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
        for idx, att in enumerate(attendee_inputs):
            db.add(
                BookingAttendee(
                    booking_id=booking.id,
                    booking_item_id=created_items[0].id,
                    user_id=user.id if idx == 0 else None,
                    full_name=att.full_name.strip(),
                    email=att.email,
                    phone=att.phone,
                    institution=att.institution,
                    roll_number=att.roll_number,
                    is_team_leader=att.is_team_leader or (idx == 0),
                )
            )
    await db.flush()

    # Reload items & mint QR tickets immediately
    booking_loaded = (
        await db.execute(select(Booking).options(selectinload(Booking.items)).where(Booking.id == booking.id))
    ).scalar_one()
    await mint_tickets_for_confirmed_booking(db, booking_loaded)

    await enqueue_notification(
        db,
        user_id=user.id,
        recipient_email=user_loaded.email,
        event_type="FREE_BOOKING_CONFIRMED",
        template_id="FREE_BOOKING_CONFIRMED",
        title=f"Booking Confirmed — {event.title}",
        subject=f"Your Ticket for {event.title} ({booking.booking_reference})",
        body_paragraphs=[
            f"Your free registration for {event.title} is confirmed.",
            "Your digital QR pass is attached in My Tickets on SSN SNUC Tickets.",
        ],
        meta_rows=[
            ("Booking Reference", booking.booking_reference),
            ("Event", event.title),
            ("Tickets Issued", str(total_qty)),
        ],
        dedup_key=f"free_confirm:{booking.id}",
    )
    await record_audit_log(
        db,
        action="FREE_BOOKING_CONFIRMED",
        entity_type="booking",
        entity_id=str(booking.id),
        actor_user_id=user.id,
        event_id=event.id,
        after_json={"booking_reference": booking.booking_reference, "quantity": total_qty},
    )
    await db.commit()

    return (
        await db.execute(select(Booking).options(*_booking_load_options()).where(Booking.id == booking.id))
    ).scalar_one()


async def cancel_own_booking(db: AsyncSession, booking_id: UUID, user: User, reason: Optional[str] = None) -> Booking:
    booking = (
        await db.execute(select(Booking).options(*_booking_load_options()).where(Booking.id == booking_id).with_for_update())
    ).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != user.id:
        raise ForbiddenError("You can only cancel your own booking.")
    if booking.status in {"CANCELLED", "EXPIRED", "REJECTED", "REFUNDED"}:
        raise ConflictError(f"Booking is already '{booking.status}'.")
    if booking.booking_type == "PAID" and booking.status in {"CONFIRMED", "PENDING_VERIFICATION"}:
        raise AppError(
            "PAID_REFUND_REQUIRED",
            "Confirmed or pending-verification paid bookings must go through the Finance refund request flow.",
        )

    # Lock inventory and release slots
    tt_ids = sorted({it.ticket_type_id for it in booking.items})
    inv_rows = list(
        (
            await db.execute(
                select(TicketInventory)
                .where(TicketInventory.ticket_type_id.in_(tt_ids))
                .order_by(TicketInventory.ticket_type_id.asc())
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    inv_map = {inv.ticket_type_id: inv for inv in inv_rows}

    for item in booking.items:
        inv = inv_map[item.ticket_type_id]
        if booking.status == "CONFIRMED":
            inv.confirmed_count -= item.quantity
            inv.available_count += item.quantity
        elif booking.status == "PENDING_PAYMENT" and inv.reserved_count >= item.quantity:
            inv.reserved_count -= item.quantity
            inv.available_count += item.quantity

    now = datetime.now(timezone.utc)
    booking.status = "CANCELLED"
    booking.cancelled_at = now
    booking.cancellation_reason = reason
    for t in booking.tickets:
        t.status = "CANCELLED"
        t.revoked_at = now
        t.revocation_reason = reason or "Booking cancelled by attendee"

    await enqueue_notification(
        db,
        user_id=user.id,
        recipient_email=user.email,
        event_type="BOOKING_CANCELLED",
        template_id="BOOKING_CANCELLED",
        title="Booking Cancelled",
        subject=f"Booking Cancelled ({booking.booking_reference})",
        body_paragraphs=[
            f"Your booking {booking.booking_reference} has been cancelled and associated passes were revoked.",
        ],
        dedup_key=f"booking_cancel:{booking.id}",
    )
    await record_audit_log(
        db,
        action="BOOKING_CANCELLED",
        entity_type="booking",
        entity_id=str(booking.id),
        actor_user_id=user.id,
        event_id=booking.event_id,
        after_json={"booking_reference": booking.booking_reference, "reason": reason},
    )
    await db.commit()
    return (
        await db.execute(select(Booking).options(*_booking_load_options()).where(Booking.id == booking.id))
    ).scalar_one()


async def join_waitlist(db: AsyncSession, user: User, payload: WaitlistJoinRequest) -> WaitlistEntry:
    event = (await db.execute(select(Event).where(Event.id == payload.event_id))).scalar_one_or_none()
    if not event or not event.is_waitlist_enabled:
        raise AppError("WAITLIST_DISABLED", "Waitlist is not enabled for this event.")

    existing = (
        await db.execute(
            select(WaitlistEntry).where(
                WaitlistEntry.ticket_type_id == payload.ticket_type_id,
                WaitlistEntry.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing

    entry = WaitlistEntry(
        event_id=payload.event_id,
        ticket_type_id=payload.ticket_type_id,
        user_id=user.id,
        status="WAITING",
    )
    db.add(entry)
    await db.commit()
    return entry


async def list_my_bookings(db: AsyncSession, user: User) -> List[Booking]:
    stmt = (
        select(Booking)
        .options(*_booking_load_options())
        .where(Booking.user_id == user.id)
        .order_by(Booking.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def enrich_bookings_with_attempts(db: AsyncSession, bookings: List[Booking]) -> List[dict]:
    from app.models.payment import PaymentAttempt
    from app.services.payment_service import to_payment_attempt_response

    out = []
    for b in bookings:
        d = to_booking_summary(b).model_dump()
        if b.booking_type == "PAID":
            att = (
                await db.execute(
                    select(PaymentAttempt)
                    .where(PaymentAttempt.booking_id == b.id)
                    .order_by(PaymentAttempt.created_at.desc())
                )
            ).scalars().first()
            if att:
                d["payment_attempt"] = to_payment_attempt_response(att).model_dump()
        out.append(d)
    return out
