from io import BytesIO
import secrets
from typing import List

import qrcode
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_opaque_token, seal_qr_token, sha256_hex, unseal_qr_token
from app.models.ticketing import Booking, BookingAttendee, Ticket
from app.schemas.bookings import TicketPassResponse


def _generate_ticket_reference() -> str:
    return f"TKT-{secrets.token_hex(4).upper()}"


async def mint_tickets_for_confirmed_booking(db: AsyncSession, booking: Booking) -> List[Ticket]:
    """
    Idempotently generate digital QR tickets for a CONFIRMED booking.
    Repeated calls return existing tickets and never mint duplicates.
    """
    if booking.status != "CONFIRMED":
        return []

    existing = list((await db.execute(select(Ticket).where(Ticket.booking_id == booking.id))).scalars().all())
    if existing:
        return existing

    attendees = list(
        (await db.execute(select(BookingAttendee).where(BookingAttendee.booking_id == booking.id))).scalars().all()
    )
    att_idx = 0
    created: List[Ticket] = []

    for item in booking.items:
        for _ in range(item.quantity):
            attendee = attendees[att_idx] if att_idx < len(attendees) else (attendees[0] if attendees else None)
            att_idx += 1

            raw_token = generate_opaque_token(32)
            token_hash = sha256_hex(raw_token)
            sealed = seal_qr_token(raw_token)
            ref = _generate_ticket_reference()
            while (await db.execute(select(Ticket).where(Ticket.ticket_reference == ref))).scalar_one_or_none():
                ref = _generate_ticket_reference()

            ticket = Ticket(
                booking_id=booking.id,
                booking_item_id=item.id,
                attendee_id=attendee.id if attendee else None,
                ticket_type_id=item.ticket_type_id,
                event_id=booking.event_id,
                festival_id=booking.festival_id,
                ticket_reference=ref,
                qr_token_hash=token_hash,
                qr_token_sealed=sealed,
                qr_payload_version=1,
                status="ACTIVE",
            )
            db.add(ticket)
            created.append(ticket)

    await db.flush()
    return created


def to_ticket_pass_response(ticket: Ticket, *, include_qr: bool = True) -> TicketPassResponse:
    qr_token = None
    if include_qr and ticket.status in {"ACTIVE", "USED"}:
        try:
            qr_token = unseal_qr_token(ticket.qr_token_sealed)
        except Exception:
            qr_token = None

    event = ticket.event
    org_name = event.organization.name if event and event.organization else "SSN Lakshya"
    venue_name = (
        event.venue.name
        if event and event.venue
        else (event.custom_venue_name if event else "Campus Venue")
    )
    return TicketPassResponse(
        id=ticket.id,
        ticket_reference=ticket.ticket_reference,
        qr_token=qr_token,
        status=ticket.status,
        attendee_name=ticket.attendee.full_name if ticket.attendee else "Attendee",
        attendee_email=ticket.attendee.email if ticket.attendee else None,
        event_id=ticket.event_id,
        event_title=event.title if event else (ticket.festival.name if ticket.festival else "Campus Pass"),
        festival_id=ticket.festival_id,
        festival_name=ticket.festival.name if ticket.festival else None,
        organization_name=org_name,
        venue_name=venue_name,
        event_start_at=event.start_at if event else None,
        ticket_type_name=ticket.ticket_type.name if ticket.ticket_type else "Pass",
        booking_reference=ticket.booking.booking_reference if ticket.booking else "",
        issued_at=ticket.issued_at,
    )


def render_ticket_pdf(pass_data: TicketPassResponse) -> bytes:
    """Render a clean printable A5 PDF pass containing the opaque QR code."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A5)
    width, height = A5

    # Header band
    c.setFillColorRGB(0.07, 0.07, 0.1)
    c.rect(0, height - 42 * mm, width, 42 * mm, fill=1, stroke=0)

    c.setFillColorRGB(0.5, 0.55, 0.98)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(14 * mm, height - 13 * mm, "SSN SNUC TICKETS  |  MANAGED BY SSN LAKSHYA")

    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 15)
    title = (pass_data.event_title or "Campus Pass")[:44]
    c.drawString(14 * mm, height - 23 * mm, title)

    c.setFont("Helvetica", 9)
    c.drawString(14 * mm, height - 32 * mm, f"{pass_data.organization_name or 'SSN Lakshya'}  •  {pass_data.venue_name or 'Campus'}")

    # Body details
    c.setFillColorRGB(0.1, 0.1, 0.12)
    y = height - 56 * mm
    details = [
        ("Attendee", pass_data.attendee_name),
        ("Ticket Tier", pass_data.ticket_type_name),
        ("Ticket Ref", pass_data.ticket_reference),
        ("Booking Ref", pass_data.booking_reference),
        ("Status", pass_data.status),
    ]
    if pass_data.event_start_at:
        details.insert(2, ("Date", pass_data.event_start_at.strftime("%d %b %Y, %I:%M %p")))

    for label, val in details:
        c.setFont("Helvetica-Bold", 9)
        c.setFillColorRGB(0.4, 0.4, 0.45)
        c.drawString(14 * mm, y, label.upper())
        c.setFont("Helvetica-Bold", 11)
        c.setFillColorRGB(0.08, 0.08, 0.1)
        c.drawString(46 * mm, y, str(val)[:40])
        y -= 8 * mm

    # QR Code
    if pass_data.qr_token:
        qr_img = qrcode.make(pass_data.qr_token)
        qr_buf = BytesIO()
        qr_img.save(qr_buf, format="PNG")
        qr_buf.seek(0)
        c.drawImage(ImageReader(qr_buf), (width - 54 * mm) / 2, 24 * mm, width=54 * mm, height=54 * mm)

    c.setFont("Helvetica", 8)
    c.setFillColorRGB(0.45, 0.45, 0.5)
    c.drawCentredString(width / 2, 15 * mm, "Present this QR pass with your SSN/SNUC ID at the event checkpoint.")

    c.showPage()
    c.save()
    return buf.getvalue()
