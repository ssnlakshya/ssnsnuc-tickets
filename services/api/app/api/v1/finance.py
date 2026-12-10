import json
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import require_permission
from app.models.identity import User
from app.models.payment import BankImportBatch, MerchantTransaction, Refund
from app.models.ticketing import Booking
from app.schemas.payments import (
    BatchApproveRequest,
    CsvBatchPreviewResponse,
    CsvColumnMapping,
    FinanceApproveRequest,
    FinanceHoldRequest,
    FinanceQueueItemResponse,
    FinanceRejectRequest,
    ManualMatchRequest,
    MerchantTransactionResponse,
    RefundProcessRequest,
)
from app.services import payment_service, reconciliation, verification_service

router = APIRouter(prefix="/finance", tags=["Finance & Bank CSV Reconciliation"])


@router.get("/summary")
async def finance_summary(
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.get_finance_summary(db)


@router.get("/queue", response_model=List[FinanceQueueItemResponse])
async def verification_queue(
    status: Optional[str] = Query(default=None),
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.list_verification_queue(db, status)


@router.post("/csv-imports/preview", response_model=CsvBatchPreviewResponse)
async def preview_csv(
    file: UploadFile = File(...),
    bank_profile: Optional[str] = Form(default="GENERIC"),
    column_mapping_json: Optional[str] = Form(default=None),
    actor: User = Depends(require_permission("payment:csv_import")),
    db: AsyncSession = Depends(get_db),
):
    mapping = CsvColumnMapping(**json.loads(column_mapping_json)) if column_mapping_json else None
    raw_bytes = await file.read()
    batch = await reconciliation.preview_csv_import(
        db,
        file_bytes=raw_bytes,
        filename=file.filename or "statement.csv",
        mapping=mapping,
        bank_profile=bank_profile,
        actor=actor,
    )
    from sqlalchemy.orm import selectinload

    loaded = (
        await db.execute(
            select(BankImportBatch).options(selectinload(BankImportBatch.rows)).where(BankImportBatch.id == batch.id)
        )
    ).scalar_one()
    detected_cols = list(loaded.rows[0].raw_row_json.keys()) if loaded.rows else []
    return CsvBatchPreviewResponse(
        batch_id=loaded.id,
        filename=loaded.filename,
        status=loaded.status,
        total_rows=loaded.total_rows,
        valid_rows=loaded.valid_rows,
        invalid_rows=loaded.invalid_rows,
        duplicate_rows=loaded.duplicate_rows,
        detected_columns=detected_cols,
        preview_rows=[
            {
                "row_number": r.row_number,
                "validation_status": r.validation_status,
                "validation_error": r.validation_error,
                "normalized": r.normalized_json,
                "raw": r.raw_row_json,
            }
            for r in loaded.rows[:50]
        ],
    )


@router.post("/csv-imports/{batch_id}/confirm")
async def confirm_csv(
    batch_id: UUID,
    actor: User = Depends(require_permission("payment:csv_import")),
    db: AsyncSession = Depends(get_db),
):
    return await reconciliation.confirm_csv_import(db, batch_id, actor)


@router.get("/csv-imports/batches")
async def list_batches(
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    batches = (await db.execute(select(BankImportBatch).order_by(BankImportBatch.created_at.desc()).limit(50))).scalars().all()
    return [
        {
            "id": str(b.id),
            "filename": b.filename,
            "bank_profile": b.bank_profile,
            "total_rows": b.total_rows,
            "valid_rows": b.valid_rows,
            "invalid_rows": b.invalid_rows,
            "duplicate_rows": b.duplicate_rows,
            "status": b.status,
            "confirmed_at": b.confirmed_at.isoformat() if b.confirmed_at else None,
            "created_at": b.created_at.isoformat(),
        }
        for b in batches
    ]


@router.get("/transactions", response_model=List[MerchantTransactionResponse])
async def list_merchant_transactions(
    status: Optional[str] = Query(default=None),
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(MerchantTransaction).order_by(MerchantTransaction.transaction_date.desc(), MerchantTransaction.created_at.desc())
    if status:
        stmt = stmt.where(MerchantTransaction.reconciliation_status == status)
    return list((await db.execute(stmt.limit(100))).scalars().all())


@router.post("/verifications/{attempt_id}/lock")
async def lock_for_review(
    attempt_id: UUID,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    att = await verification_service.acquire_review_lock(db, attempt_id, reviewer)
    return {"attempt_id": str(att.id), "locked_by": str(att.review_locked_by), "status": att.status}


@router.post("/verifications/{attempt_id}/manual-match")
async def manual_match(
    attempt_id: UUID,
    payload: ManualMatchRequest,
    reviewer: User = Depends(require_permission("payment:reconcile")),
    db: AsyncSession = Depends(get_db),
):
    rec = await verification_service.manual_match_transaction(db, attempt_id, payload.merchant_transaction_id, reviewer)
    return {"reconciliation_id": str(rec.id), "match_tier": rec.match_tier}


@router.post("/verifications/{attempt_id}/approve")
async def approve_payment(
    attempt_id: UUID,
    payload: FinanceApproveRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.approve_payment(
        db,
        attempt_id,
        payload.merchant_transaction_id,
        payload.internal_notes,
        reviewer,
        confirmed_bank_utr=payload.confirmed_bank_utr,
        confirmed_amount_paise=payload.confirmed_amount_paise,
        transaction_date=payload.transaction_date,
        transaction_timestamp=payload.transaction_timestamp,
        verification_evidence_ref=payload.verification_evidence_ref,
        confirm_bank_record_checked=payload.confirm_bank_record_checked,
    )


@router.post("/verifications/{attempt_id}/reject")
async def reject_payment(
    attempt_id: UUID,
    payload: FinanceRejectRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.reject_payment(
        db, attempt_id, payload.reason, payload.allow_resubmission, payload.internal_notes, reviewer
    )


@router.post("/verifications/{attempt_id}/hold")
async def hold_payment(
    attempt_id: UUID,
    payload: FinanceHoldRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.hold_payment(
        db, attempt_id, payload.reason, payload.allow_utr_correction, payload.internal_notes, reviewer
    )


@router.post("/verifications/batch-approve")
async def batch_approve_payments(
    payload: BatchApproveRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.batch_approve_payments(
        db, payload.items, payload.internal_notes, reviewer
    )


@router.post("/reconciliation/run")
async def rerun_reconciliation(
    _: User = Depends(require_permission("payment:reconcile")),
    db: AsyncSession = Depends(get_db),
):
    matches = await reconciliation.run_matching_pass(db)
    await db.commit()
    return {"matches_created": matches}


@router.post("/reservations/expire-overdue")
async def run_reservation_expiry(
    _: User = Depends(require_permission("payment:reconcile")),
    db: AsyncSession = Depends(get_db),
):
    expired = await payment_service.expire_unpaid_reservations(db)
    return {"expired_bookings": expired}


@router.get("/refunds")
async def list_refunds(
    _: User = Depends(require_permission("refund:process")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Refund, Booking)
            .join(Booking, Refund.booking_id == Booking.id)
            .order_by(Refund.created_at.desc())
        )
    ).all()
    return [
        {
            "id": str(r.id),
            "booking_id": str(r.booking_id),
            "booking_reference": b.booking_reference,
            "refund_amount_paise": r.refund_amount_paise,
            "reason": r.reason,
            "status": r.status,
            "refund_utr": r.refund_utr,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
            "processed_at": r.processed_at.isoformat() if r.processed_at else None,
        }
        for r, b in rows
    ]


@router.post("/refunds/{refund_id}/process")
async def process_refund(
    refund_id: UUID,
    payload: RefundProcessRequest,
    reviewer: User = Depends(require_permission("refund:process")),
    db: AsyncSession = Depends(get_db),
):
    r = await verification_service.process_refund(
        db, refund_id, payload.status, payload.refund_utr, payload.notes, reviewer
    )
    return {"id": str(r.id), "status": r.status, "refund_utr": r.refund_utr}
