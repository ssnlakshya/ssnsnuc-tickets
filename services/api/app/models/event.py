from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EventCategory(Base):
    __tablename__ = "event_categories"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    icon: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Venue(Base):
    __tablename__ = "venues"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    institution: Mapped[str] = mapped_column(String(32), default="SSN", nullable=False)
    building: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    map_hint: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True)
    festival_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="SET NULL"), nullable=True, index=True)
    festival_day_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("festival_days.id", ondelete="SET NULL"), nullable=True)
    category_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("event_categories.id", ondelete="SET NULL"), nullable=True, index=True)
    venue_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("venues.id", ondelete="SET NULL"), nullable=True, index=True)
    custom_venue_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    short_description: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    highlights: Mapped[Optional[list[str]]] = mapped_column(JSONType, nullable=True)
    rules: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eligibility_policy: Mapped[str] = mapped_column(String(32), default="SSN_SNUC", nullable=False)
    eligibility_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    refund_policy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    poster_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    banner_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    payment_qr_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    payment_upi_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    payment_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reg_open_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reg_close_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    max_capacity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    is_team_event: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_team_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_team_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_waitlist_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    visibility: Mapped[str] = mapped_column(String(24), default="PUBLIC", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organization = relationship("Organization")
    festival = relationship("Festival")
    category = relationship("EventCategory")
    venue = relationship("Venue")
    faqs: Mapped[list["EventFaq"]] = relationship(back_populates="event", cascade="all, delete-orphan", order_by="EventFaq.sort_order")
    ticket_types: Mapped[list["TicketType"]] = relationship(back_populates="event", cascade="all, delete-orphan", order_by="TicketType.sort_order")
    registration_forms: Mapped[list["EventRegistrationForm"]] = relationship(back_populates="event", cascade="all, delete-orphan")


class EventMedia(Base):
    __tablename__ = "event_media"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    media_url: Mapped[str] = mapped_column(String(500), nullable=False)
    media_type: Mapped[str] = mapped_column(String(24), default="IMAGE", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class EventFaq(Base):
    __tablename__ = "event_faqs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    question: Mapped[str] = mapped_column(String(400), nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    event: Mapped["Event"] = relationship(back_populates="faqs")


class EventCoordinator(Base):
    __tablename__ = "event_coordinators"
    __table_args__ = (UniqueConstraint("event_id", "user_id", name="uq_event_coordinator"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EventCheckpoint(Base):
    __tablename__ = "event_checkpoints"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=True, index=True)
    festival_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class EventApprovalHistory(Base):
    __tablename__ = "event_approval_history"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    from_status: Mapped[str] = mapped_column(String(32), nullable=False)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    acted_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EventRegistrationForm(Base):
    __tablename__ = "event_registration_forms"
    __table_args__ = (UniqueConstraint("event_id", "version", name="uq_event_form_version"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    event: Mapped["Event"] = relationship(back_populates="registration_forms")
    fields: Mapped[list["RegistrationFormField"]] = relationship(back_populates="form", cascade="all, delete-orphan", order_by="RegistrationFormField.sort_order")


class RegistrationFormField(Base):
    __tablename__ = "registration_form_fields"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    form_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("event_registration_forms.id", ondelete="CASCADE"), nullable=False, index=True)
    field_key: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    field_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    options_json: Mapped[Optional[list[str]]] = mapped_column(JSONType, nullable=True)
    validation_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    form: Mapped["EventRegistrationForm"] = relationship(back_populates="fields")


class SavedEvent(Base):
    __tablename__ = "saved_events"

    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    event_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TicketType(Base):
    __tablename__ = "ticket_types"
    __table_args__ = (
        CheckConstraint("price_paise >= 0", name="ck_ticket_price_nonneg"),
        CheckConstraint("total_capacity > 0", name="ck_ticket_cap_pos"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=True, index=True)
    festival_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    price_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    sales_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sales_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    min_per_booking: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_per_booking: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    is_team_ticket: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pricing_mode: Mapped[str] = mapped_column(String(24), default="PER_TICKET", nullable=False)
    eligibility_override: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    event: Mapped[Optional["Event"]] = relationship(back_populates="ticket_types")
    inventory: Mapped[Optional["TicketInventory"]] = relationship(back_populates="ticket_type", uselist=False, cascade="all, delete-orphan")
    entitlements: Mapped[list["TicketEntitlement"]] = relationship(back_populates="ticket_type", cascade="all, delete-orphan")


class TicketInventory(Base):
    __tablename__ = "ticket_inventory"
    __table_args__ = (
        CheckConstraint("available_count >= 0", name="ck_inv_avail_nonneg"),
        CheckConstraint("reserved_count >= 0", name="ck_inv_res_nonneg"),
        CheckConstraint("pending_verification_count >= 0", name="ck_inv_pend_nonneg"),
        CheckConstraint("confirmed_count >= 0", name="ck_inv_conf_nonneg"),
        CheckConstraint("cancelled_held_count >= 0", name="ck_inv_canc_nonneg"),
        CheckConstraint(
            "(available_count + reserved_count + pending_verification_count + confirmed_count + cancelled_held_count) = total_capacity",
            name="ck_inv_sum_total",
        ),
    )

    ticket_type_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ticket_types.id", ondelete="CASCADE"), primary_key=True)
    total_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    available_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pending_verification_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confirmed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancelled_held_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    ticket_type: Mapped["TicketType"] = relationship(back_populates="inventory")


class TicketEntitlement(Base):
    __tablename__ = "ticket_entitlements"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    ticket_type_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ticket_types.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="CASCADE"), nullable=True, index=True)
    checkpoint_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("event_checkpoints.id", ondelete="CASCADE"), nullable=True)
    max_checkins: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    allow_reentry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    ticket_type: Mapped["TicketType"] = relationship(back_populates="entitlements")

