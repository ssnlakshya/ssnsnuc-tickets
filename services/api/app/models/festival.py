from datetime import date, datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Festival(Base):
    __tablename__ = "festivals"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    edition: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tagline: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    banner_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)  # DRAFT, PUBLISHED, COMPLETED, ARCHIVED
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    theme_config: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    created_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    days: Mapped[list["FestivalDay"]] = relationship(back_populates="festival", cascade="all, delete-orphan", order_by="FestivalDay.day_number")


class FestivalDay(Base):
    __tablename__ = "festival_days"
    __table_args__ = (UniqueConstraint("festival_id", "day_number", name="uq_festival_day_num"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    festival_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="CASCADE"), nullable=False, index=True)
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    festival: Mapped["Festival"] = relationship(back_populates="days")


class FestivalAnnouncement(Base):
    __tablename__ = "festival_announcements"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    festival_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("festivals.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
