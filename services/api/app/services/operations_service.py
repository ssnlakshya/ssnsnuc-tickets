import csv
from datetime import datetime, timedelta, timezone
from io import StringIO
from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.rbac_constants import ROLE_ADMIN, ROLE_SUPER_ADMIN
from app.core.security import sha256_hex
from app.models.event import Event, EventCheckpoint, TicketEntitlement, TicketType
from app.models.identity import User
from app.models.organization import EventStaffAssignment
from app.models.ticketing import Booking, CheckInAttemptLog, Ticket, TicketCheckIn
from app.services.audit_service import record_audit_log
from app.services.rbac_service import get_user_role_assignments, require_scoped_permission, user_can_scan_event


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def sanitize_csv_cell(val: object) -> str:
    s = str(val if val is not None else "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


async def list_assigned_events_for_operations(db: AsyncSession, user: User) -> List[dict]:
    assignments = await get_user_role_assignments(db, user.id)
    is_sa = any(a.role and a.role.name == ROLE_SUPER_ADMIN for a in assignments)
    admin_org_ids = {a.organization_id for a in assignments if a.role and a.role.name == ROLE_ADMIN and a.organization_id}

    staff_event_ids = set(
        (
            await db.execute(
                select(EventStaffAssignment.event_id).where(
                    EventStaffAssignment.user_id == user.id,
                    EventStaffAssignment.is_active.is_(True),
                    EventStaffAssignment.can_scan.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )

    stmt = (
        select(Event)
        .options(selectinload(Event.organization), selectinload(Event.venue))
        .where(Event.status.in_(["PUBLISHED", "REGISTRATION_CLOSED", "COMPLETED"]))
        .order_by(Event.start_at.asc())
    )
    events = list((await db.execute(stmt)).scalars().all())

    visible = []
    for ev in events:
        if is_sa or (ev.organization_id in admin_org_ids) or (ev.id in staff_event_ids):
            checkpoints = list(
                (
                    await db.execute(
                        select(EventCheckpoint).where(EventCheckpoint.event_id == ev.id, EventCheckpoint.is_active.is_(True))
                    )
                )
                .scalars()
                .all()
            )
            visible.append(
                {
                    "event_id": str(ev.id),
                    "title": ev.title,
                    "slug": ev.slug,
                    "organization_name": ev.organization.name if ev.organization else "SSN Lakshya",
                    "venue_name": ev.venue.name if ev.venue else ev.custom_venue_name,
                    "start_at": ev.start_at.isoformat(),
                    "end_at": ev.end_at.isoformat(),
                    "status": ev.status,
                    "checkpoints": [{"id": str(c.id), "name": c.name} for c in checkpoints],
                }
            )
    return visible


async def get_event_operations_summary(db: AsyncSession, event_id: UUID, actor: User) -> dict:
    if not await user_can_scan_event(db, actor.id, event_id):
        raise ForbiddenError("You are not authorized to access operations for this event.", code="UNAUTHORIZED_SCANNER")

    ev = (
        await db.execute(
            select(Event).options(selectinload(Event.organization), selectinload(Event.venue)).where(Event.id == event_id)
        )
    ).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")

    assignments = await get_user_role_assignments(db, actor.id)
    is_admin_or_sa = any(
        a.role and (a.role.name == ROLE_SUPER_ADMIN or (a.role.name == ROLE_ADMIN and a.organization_id == ev.organization_id))
        for a in assignments
    )

    confirmed_tickets = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Ticket)
                .join(Booking, Ticket.booking_id == Booking.id)
                .where(
                    Ticket.event_id == event_id,
                    Booking.status == "CONFIRMED",
                    Ticket.status.in_(["ACTIVE", "USED"]),
                )
            )
        ).scalar_one()
        or 0
    )

    checked_in_count = int(
        (
            await db.execute(
                select(func.count(func.distinct(TicketCheckIn.ticket_id)))
                .where(TicketCheckIn.event_id == event_id, TicketCheckIn.is_reversed.is_(False))
            )
        ).scalar_one()
        or 0
    )

    remaining = max(0, confirmed_tickets - checked_in_count)
    attendance_pct = round((checked_in_count * 100) / confirmed_tickets, 1) if confirmed_tickets > 0 else 0.0

    recent_rows = (
        await db.execute(
            select(TicketCheckIn, Ticket)
            .join(Ticket, TicketCheckIn.ticket_id == Ticket.id)
            .options(selectinload(Ticket.attendee), selectinload(Ticket.ticket_type))
            .where(TicketCheckIn.event_id == event_id, TicketCheckIn.is_reversed.is_(False))
            .order_by(TicketCheckIn.checked_in_at.desc())
            .limit(20)
        )
    ).all()

    recent_scans = [
        {
            "check_in_id": str(ci.id),
            "ticket_reference": tk.ticket_reference,
            "attendee_name": tk.attendee.full_name if tk.attendee else "Attendee",
            "ticket_tier": tk.ticket_type.name if tk.ticket_type else "Pass",
            "scan_method": ci.scan_method,
            "checked_in_at": ci.checked_in_at.isoformat(),
        }
        for ci, tk in recent_rows
    ]

    out: dict = {
        "event_id": str(ev.id),
        "title": ev.title,
        "venue_name": ev.venue.name if ev.venue else ev.custom_venue_name,
        "start_at": ev.start_at.isoformat(),
        "end_at": ev.end_at.isoformat(),
        "total_confirmed_tickets": confirmed_tickets,
        "checked_in_count": checked_in_count,
        "remaining_count": remaining,
        "attendance_percentage": attendance_pct,
        "recent_scans": recent_scans,
    }

    if is_admin_or_sa:
        invalid_attempts = int(
            (
                await db.execute(
                    select(func.count()).select_from(CheckInAttemptLog).where(CheckInAttemptLog.event_id == event_id)
                )
            ).scalar_one()
            or 0
        )
        member_rows = (
            await db.execute(
                select(User.email, func.count(TicketCheckIn.id))
                .join(User, TicketCheckIn.checked_in_by == User.id)
                .where(TicketCheckIn.event_id == event_id, TicketCheckIn.is_reversed.is_(False))
                .group_by(User.email)
            )
        ).all()
        tier_rows = (
            await db.execute(
                select(TicketType.name, func.count(Ticket.id))
                .join(Ticket, Ticket.ticket_type_id == TicketType.id)
                .where(Ticket.event_id == event_id, Ticket.status.in_(["ACTIVE", "USED"]))
                .group_by(TicketType.name)
            )
        ).all()
        out["invalid_scan_attempts"] = invalid_attempts
        out["checkins_by_member"] = [{"email": email, "count": int(cnt)} for email, cnt in member_rows]
        out["tier_breakdown"] = [{"tier_name": name, "issued": int(cnt)} for name, cnt in tier_rows]

    return out


async def _log_invalid_scan(
    db: AsyncSession,
    *,
    event_id: UUID,
    actor: User,
    scan_method: str,
    outcome: str,
    reason: str,
    ticket_id: Optional[UUID] = None,
) -> None:
    db.add(
        CheckInAttemptLog(
            event_id=event_id,
            ticket_id=ticket_id,
            scanned_by=actor.id,
            scan_method=scan_method,
            outcome=outcome,
            reason=reason,
        )
    )
    await db.commit()


async def perform_check_in(
    db: AsyncSession,
    *,
    event_id: UUID,
    actor: User,
    qr_token: Optional[str] = None,
    ticket_reference: Optional[str] = None,
    checkpoint_id: Optional[UUID] = None,
    idempotency_key: Optional[str] = None,
    bypass_window_check: bool = False,
) -> dict:
    """
    Authoritative, atomic ticket validation and check-in.
    - Enforces scanner authorization (deny-by-default).
    - Validates QR/ref authenticity, booking confirmation, payment, cancellation, refund, window, and duplicate admission.
    - Uses SELECT ... FOR UPDATE on Ticket + partial unique index uq_active_checkin_slot.
    """
    if not await user_can_scan_event(db, actor.id, event_id):
        raise ForbiddenError("You are not authorized to scan tickets for this event.", code="UNAUTHORIZED_SCANNER")

    if not qr_token and not ticket_reference:
        raise AppError("MISSING_TICKET_IDENTIFIER", "Provide either a scanned QR token or a manual ticket code.")

    scan_method = "QR" if qr_token else "MANUAL_REF"

    if idempotency_key:
        existing_idem = (
            await db.execute(select(TicketCheckIn).where(TicketCheckIn.idempotency_key == idempotency_key))
        ).scalar_one_or_none()
        if existing_idem:
            tk = (
                await db.execute(
                    select(Ticket)
                    .options(selectinload(Ticket.attendee), selectinload(Ticket.ticket_type), selectinload(Ticket.event))
                    .where(Ticket.id == existing_idem.ticket_id)
                )
            ).scalar_one()
            return {
                "outcome": "ADMITTED",
                "message": "Entry Approved",
                "check_in_id": str(existing_idem.id),
                "attendee_name": tk.attendee.full_name if tk.attendee else "Attendee",
                "event_name": tk.event.title if tk.event else "Event",
                "ticket_tier": tk.ticket_type.name if tk.ticket_type else "Pass",
                "ticket_reference": tk.ticket_reference,
                "checked_in_at": existing_idem.checked_in_at.isoformat(),
                "idempotent": True,
            }

    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")

    # Lookup ticket with row lock
    stmt = (
        select(Ticket)
        .options(
            selectinload(Ticket.booking),
            selectinload(Ticket.attendee),
            selectinload(Ticket.ticket_type),
            selectinload(Ticket.event),
        )
        .with_for_update()
    )
    if qr_token:
        stmt = stmt.where(Ticket.qr_token_hash == sha256_hex(qr_token.strip()))
    else:
        stmt = stmt.where(Ticket.ticket_reference == ticket_reference.strip().upper())

    ticket = (await db.execute(stmt)).scalar_one_or_none()
    if not ticket:
        await _log_invalid_scan(
            db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="INVALID_TICKET", reason="Invalid ticket"
        )
        return {"outcome": "INVALID_TICKET", "message": "Invalid ticket"}

    # Check cancellation / refund / payment status
    booking = ticket.booking
    if booking.status in {"REFUND_PENDING", "REFUNDED"}:
        await _log_invalid_scan(
            db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="REFUNDED_TICKET", reason="Refunded ticket", ticket_id=ticket.id
        )
        return {"outcome": "REFUNDED_TICKET", "message": "Refunded ticket"}

    if ticket.status == "CANCELLED" or booking.status == "CANCELLED":
        await _log_invalid_scan(
            db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="CANCELLED_TICKET", reason="Cancelled ticket", ticket_id=ticket.id
        )
        return {"outcome": "CANCELLED_TICKET", "message": "Cancelled ticket"}

    if ticket.status in {"REVOKED", "EXPIRED"}:
        await _log_invalid_scan(
            db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="INVALID_TICKET", reason=f"Ticket is {ticket.status.lower()}", ticket_id=ticket.id
        )
        return {"outcome": "INVALID_TICKET", "message": f"Ticket {ticket.status.lower()}"}

    if booking.status != "CONFIRMED":
        await _log_invalid_scan(
            db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="PAYMENT_NOT_VERIFIED", reason="Payment not verified", ticket_id=ticket.id
        )
        return {"outcome": "PAYMENT_NOT_VERIFIED", "message": "Payment not verified"}

    # Check event entitlement (direct event match OR festival/ticket entitlement)
    entitlement = (
        await db.execute(
            select(TicketEntitlement).where(
                TicketEntitlement.ticket_type_id == ticket.ticket_type_id,
                TicketEntitlement.event_id == event_id,
            )
        )
    ).scalar_one_or_none()
    if ticket.event_id != event_id and entitlement is None:
        await _log_invalid_scan(
            db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="WRONG_EVENT", reason="Wrong event", ticket_id=ticket.id
        )
        return {"outcome": "WRONG_EVENT", "message": "Wrong event"}

    # Check event check-in window (4h before start through 4h after end)
    now = datetime.now(timezone.utc)
    if not bypass_window_check:
        win_open = _utc(ev.start_at) - timedelta(hours=4)
        win_close = _utc(ev.end_at) + timedelta(hours=4)
        if now < win_open or now > win_close:
            await _log_invalid_scan(
                db, event_id=event_id, actor=actor, scan_method=scan_method, outcome="CHECKIN_WINDOW_CLOSED", reason="Check-in window closed", ticket_id=ticket.id
            )
            return {"outcome": "CHECKIN_WINDOW_CLOSED", "message": "Check-in window closed"}

    max_checkins = entitlement.max_checkins if entitlement else 1
    existing_checkins = list(
        (
            await db.execute(
                select(TicketCheckIn)
                .where(
                    TicketCheckIn.ticket_id == ticket.id,
                    TicketCheckIn.event_id == event_id,
                    TicketCheckIn.is_reversed.is_(False),
                )
                .order_by(TicketCheckIn.checked_in_at.asc())
            )
        )
        .scalars()
        .all()
    )
    if len(existing_checkins) >= max_checkins:
        first_ts = existing_checkins[0].checked_in_at
        await _log_invalid_scan(
            db,
            event_id=event_id,
            actor=actor,
            scan_method=scan_method,
            outcome="ALREADY_CHECKED_IN",
            reason=f"Already checked in at {first_ts.isoformat()}",
            ticket_id=ticket.id,
        )
        return {
            "outcome": "ALREADY_CHECKED_IN",
            "message": "Already Checked In",
            "original_checked_in_at": first_ts.isoformat(),
            "attendee_name": ticket.attendee.full_name if ticket.attendee else "Attendee",
            "ticket_reference": ticket.ticket_reference,
        }

    ticket_id = ticket.id
    attendee_name = ticket.attendee.full_name if ticket.attendee else "Attendee"
    ticket_ref = ticket.ticket_reference
    event_title = ev.title
    tier_name = ticket.ticket_type.name if ticket.ticket_type else "Pass"

    next_slot = len(existing_checkins) + 1
    ci = TicketCheckIn(
        ticket_id=ticket_id,
        checkpoint_id=checkpoint_id,
        event_id=event_id,
        entry_slot=next_slot,
        checked_in_by=actor.id,
        scan_method=scan_method,
        checked_in_at=now,
        idempotency_key=idempotency_key,
    )
    db.add(ci)
    if next_slot >= max_checkins and ticket.event_id == event_id:
        ticket.status = "USED"

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = (
            await db.execute(
                select(TicketCheckIn)
                .where(TicketCheckIn.ticket_id == ticket_id, TicketCheckIn.event_id == event_id, TicketCheckIn.is_reversed.is_(False))
                .order_by(TicketCheckIn.checked_in_at.asc())
            )
        ).scalars().first()
        return {
            "outcome": "ALREADY_CHECKED_IN",
            "message": "Already Checked In",
            "original_checked_in_at": existing.checked_in_at.isoformat() if existing else now.isoformat(),
            "attendee_name": attendee_name,
            "ticket_reference": ticket_ref,
        }

    return {
        "outcome": "ADMITTED",
        "message": "Entry Approved",
        "check_in_id": str(ci.id),
        "attendee_name": attendee_name,
        "event_name": event_title,
        "ticket_tier": tier_name,
        "ticket_reference": ticket_ref,
        "checked_in_at": now.isoformat(),
        "idempotent": False,
    }


async def reverse_check_in(db: AsyncSession, check_in_id: UUID, reason: str, actor: User) -> dict:
    ci = (await db.execute(select(TicketCheckIn).where(TicketCheckIn.id == check_in_id).with_for_update())).scalar_one_or_none()
    if not ci:
        raise NotFoundError("Check-in record not found.")

    ev = (await db.execute(select(Event).where(Event.id == ci.event_id))).scalar_one_or_none()
    await require_scoped_permission(
        db, actor.id, "checkin:correct", organization_id=ev.organization_id if ev else None, event_id=ci.event_id
    )

    if ci.is_reversed:
        raise ConflictError("Check-in has already been reversed.")

    now = datetime.now(timezone.utc)
    ci.is_reversed = True
    ci.reversed_by = actor.id
    ci.reversed_at = now
    ci.reversal_reason = reason

    ticket = (await db.execute(select(Ticket).where(Ticket.id == ci.ticket_id).with_for_update())).scalar_one()
    if ticket.status == "USED":
        ticket.status = "ACTIVE"

    await record_audit_log(
        db,
        action="CHECKIN_REVERSED",
        entity_type="ticket_check_in",
        entity_id=str(ci.id),
        actor_user_id=actor.id,
        organization_id=ev.organization_id if ev else None,
        event_id=ci.event_id,
        after_json={"ticket_id": str(ci.ticket_id), "reason": reason},
    )
    await db.commit()
    return {"status": "REVERSED", "check_in_id": str(ci.id), "ticket_status": ticket.status}


async def list_event_check_ins(db: AsyncSession, event_id: UUID, actor: User) -> List[dict]:
    if not await user_can_scan_event(db, actor.id, event_id):
        raise ForbiddenError("Unauthorized.")
    rows = (
        await db.execute(
            select(TicketCheckIn, Ticket, User)
            .join(Ticket, TicketCheckIn.ticket_id == Ticket.id)
            .outerjoin(User, TicketCheckIn.checked_in_by == User.id)
            .options(selectinload(Ticket.attendee), selectinload(Ticket.ticket_type))
            .where(TicketCheckIn.event_id == event_id)
            .order_by(TicketCheckIn.checked_in_at.desc())
            .limit(200)
        )
    ).all()
    return [
        {
            "id": str(ci.id),
            "ticket_reference": tk.ticket_reference,
            "attendee_name": tk.attendee.full_name if tk.attendee else "Attendee",
            "ticket_tier": tk.ticket_type.name if tk.ticket_type else "Pass",
            "scan_method": ci.scan_method,
            "scanned_by_email": scanner.email if scanner else None,
            "checked_in_at": ci.checked_in_at.isoformat(),
            "is_reversed": ci.is_reversed,
            "reversal_reason": ci.reversal_reason,
        }
        for ci, tk, scanner in rows
    ]


async def list_my_scan_activity(db: AsyncSession, actor: User) -> List[dict]:
    rows = (
        await db.execute(
            select(TicketCheckIn, Ticket, Event)
            .join(Ticket, TicketCheckIn.ticket_id == Ticket.id)
            .join(Event, TicketCheckIn.event_id == Event.id)
            .options(selectinload(Ticket.attendee), selectinload(Ticket.ticket_type))
            .where(TicketCheckIn.checked_in_by == actor.id)
            .order_by(TicketCheckIn.checked_in_at.desc())
            .limit(100)
        )
    ).all()
    return [
        {
            "id": str(ci.id),
            "event_id": str(ev.id),
            "event_title": ev.title,
            "ticket_reference": tk.ticket_reference,
            "attendee_name": tk.attendee.full_name if tk.attendee else "Attendee",
            "ticket_tier": tk.ticket_type.name if tk.ticket_type else "Pass",
            "scan_method": ci.scan_method,
            "checked_in_at": ci.checked_in_at.isoformat(),
            "is_reversed": ci.is_reversed,
        }
        for ci, tk, ev in rows
    ]


async def export_event_attendees_csv(db: AsyncSession, event_id: UUID, actor: User) -> str:
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")
    await require_scoped_permission(db, actor.id, "export:attendees", organization_id=ev.organization_id, event_id=ev.id)

    tickets = list(
        (
            await db.execute(
                select(Ticket)
                .join(Booking, Ticket.booking_id == Booking.id)
                .options(selectinload(Ticket.attendee), selectinload(Ticket.ticket_type), selectinload(Ticket.booking))
                .where(Ticket.event_id == event_id)
                .order_by(Ticket.issued_at.asc())
            )
        )
        .scalars()
        .all()
    )

    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Ticket Ref", "Booking Ref", "Attendee Name", "Email", "Institution", "Tier", "Ticket Status", "Booking Status"])
    for tk in tickets:
        writer.writerow(
            [
                sanitize_csv_cell(tk.ticket_reference),
                sanitize_csv_cell(tk.booking.booking_reference if tk.booking else ""),
                sanitize_csv_cell(tk.attendee.full_name if tk.attendee else ""),
                sanitize_csv_cell(tk.attendee.email if tk.attendee else ""),
                sanitize_csv_cell(tk.attendee.institution if tk.attendee else ""),
                sanitize_csv_cell(tk.ticket_type.name if tk.ticket_type else ""),
                sanitize_csv_cell(tk.status),
                sanitize_csv_cell(tk.booking.status if tk.booking else ""),
            ]
        )
    return buf.getvalue()
