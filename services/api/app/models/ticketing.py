from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("total_amount_paise >= 0", name="ck_booking_amount_nonneg"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_booking_user_idempotency"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="RESTRICT"), nullable=True, index=True)
    festival_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="RESTRICT"), nullable=True, index=True)
    booking_type: Mapped[str] = mapped_column(String(16), nullable=False)  # FREE, PAID
    total_amount_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reservation_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    form_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("event_registration_forms.id", ondelete="SET NULL"), nullable=True)
    form_responses_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    is_team_booking: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    team_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    items: Mapped[list["BookingItem"]] = relationship(back_populates="booking", cascade="all, delete-orphan")
    attendees: Mapped[list["BookingAttendee"]] = relationship(back_populates="booking", cascade="all, delete-orphan")
    tickets: Mapped[list["Ticket"]] = relationship(back_populates="booking", cascade="all, delete-orphan")
    event = relationship("Event")
    festival = relationship("Festival")


class BookingItem(Base):
    __tablename__ = "booking_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_booking_item_qty_pos"),
        CheckConstraint("unit_price_paise >= 0", name="ck_booking_item_price_nonneg"),
        CheckConstraint("subtotal_paise >= 0", name="ck_booking_item_sub_nonneg"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    ticket_type_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ticket_types.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    subtotal_paise: Mapped[int] = mapped_column(Integer, nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="items")
    ticket_type = relationship("TicketType")


class BookingAttendee(Base):
    __tablename__ = "booking_attendees"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    booking_item_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("booking_items.id", ondelete="CASCADE"), nullable=True)
    user_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    institution: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    roll_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_team_leader: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="attendees")


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    booking_item_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("booking_items.id", ondelete="CASCADE"), nullable=False)
    attendee_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("booking_attendees.id", ondelete="SET NULL"), nullable=True)
    ticket_type_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ticket_types.id", ondelete="RESTRICT"), nullable=False, index=True)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="RESTRICT"), nullable=True, index=True)
    festival_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="RESTRICT"), nullable=True, index=True)
    ticket_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    qr_token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    qr_token_sealed: Mapped[str] = mapped_column(Text, nullable=False)
    qr_payload_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False, index=True)  # ACTIVE, USED, CANCELLED, REVOKED, EXPIRED
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    booking: Mapped["Booking"] = relationship(back_populates="tickets")
    attendee = relationship("BookingAttendee")
    ticket_type = relationship("TicketType")
    event = relationship("Event")
    festival = relationship("Festival")
    check_ins: Mapped[list["TicketCheckIn"]] = relationship(back_populates="ticket", cascade="all, delete-orphan")


class TicketCheckIn(Base):
    __tablename__ = "ticket_check_ins"
    __table_args__ = (
        Index(
            "uq_active_checkin_slot",
            "ticket_id",
            "event_id",
            "entry_slot",
            unique=True,
            postgresql_where=text("is_reversed = false"),
            sqlite_where=text("is_reversed = 0"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    ticket_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    checkpoint_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("event_checkpoints.id", ondelete="SET NULL"), nullable=True, index=True)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="SET NULL"), nullable=True, index=True)
    entry_slot: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    checked_in_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    scan_method: Mapped[str] = mapped_column(String(24), default="QR", nullable=False)  # QR, MANUAL_REF
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_reversed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reversed_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reversed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reversal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)

    ticket: Mapped["Ticket"] = relationship(back_populates="check_ins")


class CheckInAttemptLog(Base):
    __tablename__ = "check_in_attempt_logs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    ticket_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True)
    scanned_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    scan_method: Mapped[str] = mapped_column(String(24), default="QR", nullable=False)
    outcome: Mapped[str] = mapped_column(String(48), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"
    __table_args__ = (UniqueConstraint("ticket_type_id", "user_id", name="uq_waitlist_ticket_user"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    ticket_type_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ticket_types.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="WAITING", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
