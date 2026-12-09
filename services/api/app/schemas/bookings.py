from datetime import datetime
from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class BookingLineItemInput(BaseModel):
    ticket_type_id: UUID
    quantity: int = Field(ge=1, le=20)


class AttendeeInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
    institution: Optional[str] = Field(default=None, max_length=32)
    roll_number: Optional[str] = Field(default=None, max_length=64)
    is_team_leader: bool = False


class FreeBookingCreateRequest(BaseModel):
    event_id: UUID
    items: List[BookingLineItemInput] = Field(min_length=1)
    attendees: List[AttendeeInput] = []
    is_team_booking: bool = False
    team_name: Optional[str] = Field(default=None, max_length=160)
    form_responses: Optional[dict[str, Any]] = None


class CancelBookingRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class WaitlistJoinRequest(BaseModel):
    event_id: UUID
    ticket_type_id: UUID


class TicketPassResponse(BaseModel):
    id: UUID
    ticket_reference: str
    qr_token: Optional[str] = None
    status: str
    attendee_name: str
    attendee_email: Optional[str] = None
    event_id: Optional[UUID] = None
    event_title: Optional[str] = None
    festival_id: Optional[UUID] = None
    festival_name: Optional[str] = None
    organization_name: Optional[str] = None
    venue_name: Optional[str] = None
    event_start_at: Optional[datetime] = None
    ticket_type_name: str
    booking_reference: str
    issued_at: datetime


class BookingItemSummary(BaseModel):
    ticket_type_id: UUID
    ticket_type_name: str
    quantity: int
    unit_price_paise: int
    subtotal_paise: int


class BookingSummaryResponse(BaseModel):
    id: UUID
    booking_reference: str
    event_id: Optional[UUID] = None
    event_title: Optional[str] = None
    festival_id: Optional[UUID] = None
    festival_name: Optional[str] = None
    booking_type: str
    total_amount_paise: int
    status: str
    reservation_expires_at: Optional[datetime] = None
    is_team_booking: bool
    team_name: Optional[str] = None
    created_at: datetime
    confirmed_at: Optional[datetime] = None
    items: List[BookingItemSummary] = []
    payment_attempt: Optional[dict[str, Any]] = None
    tickets: List[TicketPassResponse] = []
