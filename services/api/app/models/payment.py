from datetime import date, datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MerchantConfiguration(Base):
    __tablename__ = "merchant_configurations"
    __table_args__ = (
        Index(
            "uq_active_merchant_config",
            "is_active",
            unique=True,
            postgresql_where=text("is_active = true"),
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    version: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    merchant_display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    merchant_upi_id: Mapped[str] = mapped_column(String(160), nullable=False)
    merchant_qr_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    payment_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    environment: Mapped[str] = mapped_column(String(24), default="DEVELOPMENT", nullable=False)  # DEVELOPMENT, PRODUCTION
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PaymentAttempt(Base):
    __tablename__ = "payment_attempts"
    __table_args__ = (CheckConstraint("expected_amount_paise > 0", name="ck_attempt_amount_pos"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_reference: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    merchant_config_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("merchant_configurations.id", ondelete="SET NULL"), nullable=True)
    merchant_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    expected_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    upi_intent_uri: Mapped[str] = mapped_column(Text, nullable=False)
    callback_received: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    callback_status: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    returned_utr_raw: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    returned_utr_normalized: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    submitted_utr_raw: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    submitted_utr_normalized: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    acknowledged_by_student: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_deadline_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    hold_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_late_payment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    utr_submission_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_utr_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="INITIATED", nullable=False, index=True)
    review_locked_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_lock_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    booking = relationship("Booking")
    callback_events: Mapped[list["PaymentCallbackEvent"]] = relationship(back_populates="payment_attempt", cascade="all, delete-orphan")


class PaymentCallbackEvent(Base):
    __tablename__ = "payment_callback_events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    payment_attempt_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("payment_attempts.id", ondelete="SET NULL"), nullable=True, index=True)
    attempt_reference_raw: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    idempotency_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    source_app: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    client_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    returned_txn_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    returned_txn_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    raw_payload_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    payment_attempt: Mapped[Optional["PaymentAttempt"]] = relationship(back_populates="callback_events")


class BankImportBatch(Base):
    __tablename__ = "bank_import_batches"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("events.id", ondelete="SET NULL"), nullable=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    bank_profile: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    column_mapping_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PREVIEW", nullable=False)  # PREVIEW, IMPORTED, ROLLED_BACK
    uploaded_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    rows: Mapped[list["BankImportRow"]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class MerchantTransaction(Base):
    __tablename__ = "merchant_transactions"
    __table_args__ = (
        CheckConstraint("amount_paise >= 0", name="ck_mtxn_amount_nonneg"),
        Index(
            "uq_merchant_txn_normalized_utr",
            "normalized_utr",
            unique=True,
            postgresql_where=text("normalized_utr IS NOT NULL AND reconciliation_status != 'DUPLICATE'"),
            sqlite_where=text("normalized_utr IS NOT NULL AND reconciliation_status != 'DUPLICATE'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    import_batch_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("bank_import_batches.id", ondelete="RESTRICT"), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(24), default="CSV", nullable=False)
    verification_evidence_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    transaction_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # CREDIT, DEBIT
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    utr_raw: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    normalized_utr: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    bank_txn_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payer_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    beneficiary_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    account_identifier: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dedup_fingerprint: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    reconciliation_status: Mapped[str] = mapped_column(String(24), default="UNMATCHED", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class BankImportRow(Base):
    __tablename__ = "bank_import_rows"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    batch_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bank_import_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_row_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    normalized_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    row_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False)  # VALID, INVALID, DUPLICATE
    validation_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    merchant_transaction_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("merchant_transactions.id", ondelete="SET NULL"), nullable=True)

    batch: Mapped["BankImportBatch"] = relationship(back_populates="rows")


class PaymentReconciliationRecord(Base):
    __tablename__ = "payment_reconciliation_records"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    payment_attempt_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("payment_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_transaction_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("merchant_transactions.id", ondelete="CASCADE"), nullable=False, index=True)
    match_tier: Mapped[str] = mapped_column(String(24), nullable=False)  # STRONG, POSSIBLE, AMBIGUOUS, MANUAL
    confidence_score: Mapped[int] = mapped_column(Integer, nullable=False)  # 0..100
    match_reasons_json: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(24), default="SUGGESTED", nullable=False)  # SUGGESTED, ACCEPTED, REJECTED, SUPERSEDED
    resolved_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    payment_attempt = relationship("PaymentAttempt")
    merchant_transaction = relationship("MerchantTransaction")


class PaymentVerification(Base):
    __tablename__ = "payment_verifications"
    __table_args__ = (
        Index(
            "uq_pv_approved_merchant_txn",
            "merchant_transaction_id",
            unique=True,
            postgresql_where=text("decision = 'APPROVED'"),
            sqlite_where=text("decision = 'APPROVED'"),
        ),
        Index(
            "uq_pv_approved_booking",
            "booking_id",
            unique=True,
            postgresql_where=text("decision = 'APPROVED'"),
            sqlite_where=text("decision = 'APPROVED'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False, index=True)
    payment_attempt_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("payment_attempts.id", ondelete="RESTRICT"), nullable=False, index=True)
    merchant_transaction_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("merchant_transactions.id", ondelete="RESTRICT"), nullable=True, index=True)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)  # APPROVED, REJECTED, ON_HOLD, INFO_REQUESTED
    verified_amount_paise: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    verification_source: Mapped[str] = mapped_column(String(32), default="CSV", nullable=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewer_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (CheckConstraint("refund_amount_paise > 0", name="ck_refund_amount_pos"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    booking_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False, index=True)
    payment_verification_id: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("payment_verifications.id", ondelete="SET NULL"), nullable=True)
    requested_by: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    refund_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="REQUESTED", nullable=False, index=True)  # REQUESTED, APPROVED, PROCESSING, COMPLETED, REJECTED
    refund_utr: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    processed_by: Mapped[Optional[UUID]] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
