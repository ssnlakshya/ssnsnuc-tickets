from datetime import date, datetime
from typing import Any, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.bookings import AttendeeInput, BookingLineItemInput


class MerchantConfigCreate(BaseModel):
    merchant_display_name: str = Field(min_length=2, max_length=160)
    merchant_upi_id: str = Field(min_length=4, max_length=160)
    merchant_qr_url: Optional[str] = Field(default=None, max_length=500)
    payment_instructions: Optional[str] = None
    environment: Literal["DEVELOPMENT", "PRODUCTION"] = "DEVELOPMENT"


class MerchantConfigResponse(BaseModel):
    id: UUID
    version: int
    merchant_display_name: str
    merchant_upi_id: str
    merchant_qr_url: Optional[str] = None
    payment_instructions: Optional[str] = None
    environment: str
    is_active: bool
    created_at: datetime


class PaidBookingCreateRequest(BaseModel):
    event_id: UUID
    items: List[BookingLineItemInput] = Field(min_length=1)
    attendees: List[AttendeeInput] = []
    is_team_booking: bool = False
    team_name: Optional[str] = Field(default=None, max_length=160)
    form_responses: Optional[dict[str, Any]] = None


class PaymentAttemptResponse(BaseModel):
    id: UUID
    booking_id: UUID
    attempt_reference: str
    status: str
    expected_amount_paise: int
    upi_intent_uri: str
    merchant_display_name: str
    merchant_upi_id: str
    merchant_qr_url: Optional[str] = None
    payment_instructions: Optional[str] = None
    callback_received: bool
    callback_status: Optional[str] = None
    returned_utr_normalized: Optional[str] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime


class UpiCallbackRequest(BaseModel):
    attempt_reference: Optional[str] = None
    source_app: Optional[str] = Field(default=None, max_length=80)
    status: Optional[str] = Field(default=None, max_length=64)
    txn_ref: Optional[str] = Field(default=None, max_length=120)
    txn_id: Optional[str] = Field(default=None, max_length=120)
    response_code: Optional[str] = Field(default=None, max_length=64)
    raw_query: Optional[str] = None
    submitted_without_callback: bool = False


class CsvColumnMapping(BaseModel):
    transaction_date: str = "date"
    transaction_timestamp: Optional[str] = None
    direction: Optional[str] = "direction"
    amount: Optional[str] = "amount"
    credit_amount: Optional[str] = None
    debit_amount: Optional[str] = None
    utr: Optional[str] = "utr"
    remarks: Optional[str] = "remarks"
    bank_txn_id: Optional[str] = "bank_txn_id"
    payer_info: Optional[str] = "payer_info"
    beneficiary_info: Optional[str] = "beneficiary_info"
    account_identifier: Optional[str] = "account_identifier"


class CsvBatchPreviewResponse(BaseModel):
    batch_id: UUID
    filename: str
    status: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    detected_columns: List[str]
    preview_rows: List[dict]


class MerchantTransactionResponse(BaseModel):
    id: UUID
    import_batch_id: UUID
    transaction_date: date
    transaction_timestamp: Optional[datetime] = None
    direction: str
    amount_paise: int
    utr_raw: Optional[str] = None
    normalized_utr: Optional[str] = None
    bank_txn_id: Optional[str] = None
    remarks: Optional[str] = None
    payer_info: Optional[str] = None
    reconciliation_status: str


class ReconciliationCandidateResponse(BaseModel):
    id: UUID
    payment_attempt_id: UUID
    merchant_transaction_id: UUID
    match_tier: str
    confidence_score: int
    match_reasons_json: List[str]
    resolution_status: str
    merchant_transaction: MerchantTransactionResponse


class FinanceQueueItemResponse(BaseModel):
    attempt_id: UUID
    attempt_reference: str
    attempt_status: str
    booking_id: UUID
    booking_reference: str
    booking_status: str
    student_name: str
    student_email: str
    event_title: str
    organization_name: str
    expected_amount_paise: int
    callback_received: bool
    callback_status: Optional[str] = None
    returned_utr_normalized: Optional[str] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime
    is_overdue: bool
    review_locked_by: Optional[UUID] = None
    candidates: List[ReconciliationCandidateResponse] = []


class FinanceApproveRequest(BaseModel):
    merchant_transaction_id: UUID
    internal_notes: Optional[str] = Field(default=None, max_length=1000)


class FinanceRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    allow_resubmission: bool = False
    internal_notes: Optional[str] = Field(default=None, max_length=1000)


class ManualMatchRequest(BaseModel):
    merchant_transaction_id: UUID


class RefundCreateRequest(BaseModel):
    booking_id: UUID
    refund_amount_paise: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)


class RefundProcessRequest(BaseModel):
    status: Literal["APPROVED", "PROCESSING", "COMPLETED", "REJECTED"]
    refund_utr: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=500)


class RefundResponse(BaseModel):
    id: UUID
    booking_id: UUID
    booking_reference: str
    refund_amount_paise: int
    reason: str
    status: str
    refund_utr: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    processed_at: Optional[datetime] = None
