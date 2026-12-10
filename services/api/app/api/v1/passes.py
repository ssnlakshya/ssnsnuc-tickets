from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.dependencies.auth import get_current_user
from app.models.event import Event
from app.models.identity import User
from app.models.ticketing import Booking, Ticket
from app.schemas.bookings import TicketPassResponse
from app.services.ticket_service import render_ticket_pdf, to_ticket_pass_response

router = APIRouter(prefix="/passes", tags=["Digital QR Passes"])


def _ticket_load_options():
    return [
        selectinload(Ticket.booking),
        selectinload(Ticket.attendee),
        selectinload(Ticket.ticket_type),
        selectinload(Ticket.event).selectinload(Event.organization),
        selectinload(Ticket.event).selectinload(Event.venue),
        selectinload(Ticket.festival),
    ]


@router.get("/my", response_model=List[TicketPassResponse])
async def list_my_passes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Ticket)
        .join(Booking, Ticket.booking_id == Booking.id)
        .options(*_ticket_load_options())
        .where(Booking.user_id == current_user.id)
        .order_by(Ticket.issued_at.desc())
    )
    tickets = list((await db.execute(stmt)).scalars().all())
    return [
        to_ticket_pass_response(
            t,
            include_qr=(bool(t.booking) and t.booking.status == "CONFIRMED" and t.status in {"ACTIVE", "USED"}),
        )
        for t in tickets
    ]


@router.get("/{ticket_id}", response_model=TicketPassResponse)
async def get_pass(
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = (
        await db.execute(select(Ticket).options(*_ticket_load_options()).where(Ticket.id == ticket_id))
    ).scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found.")
    if ticket.booking.user_id != current_user.id:
        raise ForbiddenError("You can only access your own digital passes.")
    include_qr = bool(ticket.booking) and ticket.booking.status == "CONFIRMED" and ticket.status in {"ACTIVE", "USED"}
    return to_ticket_pass_response(ticket, include_qr=include_qr)


@router.get("/{ticket_id}/pdf")
async def download_pass_pdf(
    ticket_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ticket = (
        await db.execute(select(Ticket).options(*_ticket_load_options()).where(Ticket.id == ticket_id))
    ).scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found.")
    if ticket.booking.user_id != current_user.id:
        raise ForbiddenError("You can only download your own ticket PDF.")
    if not ticket.booking or ticket.booking.status != "CONFIRMED" or ticket.status not in {"ACTIVE", "USED"}:
        raise ForbiddenError(
            "Admission ticket PDF is only available after payment verification and confirmation.",
            code="TICKET_NOT_ACTIVATED",
        )

    pass_data = to_ticket_pass_response(ticket, include_qr=True)
    pdf_bytes = render_ticket_pdf(pass_data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{pass_data.ticket_reference}.pdf"'},
    )
