from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import asc, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import sha256_hex
from app.models.event import Event, TicketInventory
from app.models.identity import User
from app.models.payment import (
    BankImportBatch,
    MerchantTransaction,
    PaymentAttempt,
    PaymentReconciliationRecord,
    PaymentVerification,
    Refund,
)
from app.models.ticketing import Booking, BookingItem, Ticket
from app.services.audit_service import record_audit_log
from app.services.notification_service import enqueue_notification
from app.services.payment_service import (
    _utc,
    normalize_utr,
    paise_to_upi_amount,
    to_payment_attempt_response,
    validate_and_normalize_utr,
)
from app.services.ticket_service import mint_tickets_for_confirmed_booking

IST = ZoneInfo("Asia/Kolkata")


async def get_finance_summary(
    db: AsyncSession,
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> dict:
    start_utc = datetime.combine(date_from, datetime.min.time(), tzinfo=IST).astimezone(timezone.utc) if date_from else None
    end_utc = (datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=IST).astimezone(timezone.utc)) if date_to else None

    att_stmt = select(func.count()).select_from(PaymentAttempt)
    if start_utc:
        att_stmt = att_stmt.where(PaymentAttempt.created_at >= start_utc)
    if end_utc:
        att_stmt = att_stmt.where(PaymentAttempt.created_at < end_utc)
    total_attempts = (await db.execute(att_stmt)).scalar_one()

    pend_stmt = select(func.count(), func.coalesce(func.sum(Booking.total_amount_paise), 0)).select_from(Booking).where(
        Booking.status == "PENDING_VERIFICATION"
    )
    if start_utc:
        pend_stmt = pend_stmt.where(Booking.created_at >= start_utc)
    if end_utc:
        pend_stmt = pend_stmt.where(Booking.created_at < end_utc)
    pend_row = (await db.execute(pend_stmt)).one()
    pending_verif = int(pend_row[0] or 0)
    pending_amount_paise = int(pend_row[1] or 0)

    approved_stmt = select(func.count()).select_from(PaymentVerification).where(PaymentVerification.decision == "APPROVED")
    rejected_stmt = select(func.count()).select_from(PaymentVerification).where(PaymentVerification.decision == "REJECTED")
    if start_utc:
        approved_stmt = approved_stmt.where(PaymentVerification.decided_at >= start_utc)
        rejected_stmt = rejected_stmt.where(PaymentVerification.decided_at >= start_utc)
    if end_utc:
        approved_stmt = approved_stmt.where(PaymentVerification.decided_at < end_utc)
        rejected_stmt = rejected_stmt.where(PaymentVerification.decided_at < end_utc)
    approved_count = (await db.execute(approved_stmt)).scalar_one()
    rejected_count = (await db.execute(rejected_stmt)).scalar_one()

    on_hold_count = (
        await db.execute(
            select(func.count())
            .select_from(PaymentAttempt)
            .join(Booking, PaymentAttempt.booking_id == Booking.id)
            .where(Booking.status == "PENDING_VERIFICATION", PaymentAttempt.status == "ON_HOLD")
        )
    ).scalar_one()

    duplicate_alerts = (
        await db.execute(
            select(func.count())
            .select_from(PaymentAttempt)
            .where(PaymentAttempt.duplicate_utr_flagged.is_(True), PaymentAttempt.status != "REJECTED")
        )
    ).scalar_one()

    overdue_cutoff = datetime.now(timezone.utc) - timedelta(hours=get_settings().VERIFICATION_OVERDUE_HOURS)
    overdue_count = (
        await db.execute(
            select(func.count())
            .select_from(PaymentAttempt)
            .join(Booking, PaymentAttempt.booking_id == Booking.id)
            .where(Booking.status == "PENDING_VERIFICATION", PaymentAttempt.submitted_at < overdue_cutoff)
        )
    ).scalar_one()

    gross_confirmed_paise = (
        await db.execute(
            select(func.coalesce(func.sum(Booking.total_amount_paise), 0)).where(
                Booking.booking_type == "PAID", Booking.status == "CONFIRMED"
            )
        )
    ).scalar_one()
    refunded_paise = (
        await db.execute(
            select(func.coalesce(func.sum(Refund.refund_amount_paise), 0)).where(Refund.status == "COMPLETED")
        )
    ).scalar_one()
    imported_txns = (await db.execute(select(func.count()).select_from(MerchantTransaction))).scalar_one()
    unmatched_txns = (
        await db.execute(
            select(func.count())
            .select_from(MerchantTransaction)
            .where(MerchantTransaction.direction == "CREDIT", MerchantTransaction.reconciliation_status.in_(["UNMATCHED", "SUGGESTED"]))
        )
    ).scalar_one()
    import_batches = (await db.execute(select(func.count()).select_from(BankImportBatch))).scalar_one()

    return {
        "total_payment_attempts": total_attempts,
        "pending_verification": pending_verif,
        "pending_amount_paise": pending_amount_paise,
        "approved_payments": approved_count,
        "rejected_payments": rejected_count,
        "on_hold_payments": int(on_hold_count or 0),
        "duplicate_utr_alerts": int(duplicate_alerts or 0),
        "overdue_verifications": overdue_count,
        "gross_confirmed_paise": int(gross_confirmed_paise or 0),
        "refunded_paise": int(refunded_paise or 0),
        "net_confirmed_paise": int((gross_confirmed_paise or 0) - (refunded_paise or 0)),
        "imported_bank_transactions": imported_txns,
        "unmatched_merchant_transactions": unmatched_txns,
        "csv_import_batches": import_batches,
    }


async def _serialize_queue_rows(db: AsyncSession, rows: list) -> List[dict]:
    overdue_cutoff = datetime.now(timezone.utc) - timedelta(hours=get_settings().VERIFICATION_OVERDUE_HOURS)
    result = []
    for att, bk, user, ev in rows:
        recs = list(
            (
                await db.execute(
                    select(PaymentReconciliationRecord)
                    .options(selectinload(PaymentReconciliationRecord.merchant_transaction))
                    .where(PaymentReconciliationRecord.payment_attempt_id == att.id)
                    .order_by(PaymentReconciliationRecord.confidence_score.desc())
                )
            )
            .scalars()
            .all()
        )
        qty_sum = (
            await db.execute(
                select(func.coalesce(func.sum(BookingItem.quantity), 1)).where(BookingItem.booking_id == bk.id)
            )
        ).scalar_one()
        is_overdue = bool(
            bk.status == "PENDING_VERIFICATION" and att.submitted_at and _utc(att.submitted_at) < overdue_cutoff
        )
        result.append(
            {
                "attempt_id": att.id,
                "attempt_reference": att.attempt_reference,
                "attempt_status": att.status,
                "booking_id": bk.id,
                "booking_reference": bk.booking_reference,
                "booking_status": bk.status,
                "event_id": ev.id if ev else None,
                "student_name": user.profile.full_name if user.profile else user.email,
                "student_email": user.email,
                "event_title": ev.title if ev else "Festival Pass",
                "organization_name": ev.organization.name if ev and ev.organization else "SSN Lakshya",
                "ticket_quantity": int(qty_sum or 1),
                "expected_amount_paise": att.expected_amount_paise,
                "callback_received": att.callback_received,
                "callback_status": att.callback_status,
                "returned_utr_normalized": att.returned_utr_normalized,
                "submitted_utr_raw": att.submitted_utr_raw,
                "submitted_utr_normalized": att.submitted_utr_normalized,
                "acknowledged_by_student": att.acknowledged_by_student,
                "is_late_payment": att.is_late_payment,
                "duplicate_utr_flagged": att.duplicate_utr_flagged,
                "hold_reason": att.hold_reason,
                "utr_submission_count": att.utr_submission_count,
                "verification_deadline_at": att.verification_deadline_at,
                "submitted_at": att.submitted_at,
                "created_at": att.created_at,
                "is_overdue": is_overdue,
                "review_locked_by": att.review_locked_by,
                "candidates": recs,
            }
        )
    return result


async def list_verification_queue(db: AsyncSession, status_filter: Optional[str] = None) -> List[dict]:
    stmt = (
        select(PaymentAttempt, Booking, User, Event)
        .join(Booking, PaymentAttempt.booking_id == Booking.id)
        .join(User, Booking.user_id == User.id)
        .outerjoin(Event, Booking.event_id == Event.id)
        .options(selectinload(User.profile), selectinload(Event.organization))
        .order_by(PaymentAttempt.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(Booking.status == status_filter)
    else:
        stmt = stmt.where(Booking.status.in_(["PENDING_VERIFICATION", "PENDING_PAYMENT", "EXPIRED"]))

    rows = (await db.execute(stmt)).all()
    return await _serialize_queue_rows(db, rows)


async def list_payments_paginated(
    db: AsyncSession,
    *,
    q: Optional[str] = None,
    event_id: Optional[UUID] = None,
    organization_id: Optional[UUID] = None,
    status_filter: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    duplicate_only: bool = False,
    overdue_only: bool = False,
    sort: str = "oldest_pending",
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = (
        select(PaymentAttempt, Booking, User, Event)
        .join(Booking, PaymentAttempt.booking_id == Booking.id)
        .join(User, Booking.user_id == User.id)
        .outerjoin(Event, Booking.event_id == Event.id)
        .options(selectinload(User.profile), selectinload(Event.organization))
    )

    if status_filter:
        upper = status_filter.upper()
        if upper == "ON_HOLD":
            stmt = stmt.where(PaymentAttempt.status == "ON_HOLD")
        elif upper in {"APPROVED", "REJECTED", "CONFIRMED", "PENDING_VERIFICATION", "PENDING_PAYMENT", "EXPIRED"}:
            mapped_bk = "CONFIRMED" if upper == "APPROVED" else upper
            stmt = stmt.where(Booking.status == mapped_bk)
    if event_id:
        stmt = stmt.where(Booking.event_id == event_id)
    if organization_id:
        stmt = stmt.where(Event.organization_id == organization_id)
    if duplicate_only:
        stmt = stmt.where(PaymentAttempt.duplicate_utr_flagged.is_(True))
    if overdue_only:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=get_settings().VERIFICATION_OVERDUE_HOURS)
        stmt = stmt.where(Booking.status == "PENDING_VERIFICATION", PaymentAttempt.submitted_at < cutoff)
    if date_from:
        start_utc = datetime.combine(date_from, datetime.min.time(), tzinfo=IST).astimezone(timezone.utc)
        stmt = stmt.where(func.coalesce(PaymentAttempt.submitted_at, PaymentAttempt.created_at) >= start_utc)
    if date_to:
        end_utc = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=IST).astimezone(timezone.utc)
        stmt = stmt.where(func.coalesce(PaymentAttempt.submitted_at, PaymentAttempt.created_at) < end_utc)
    if q and q.strip():
        needle = f"%{q.strip()}%"
        norm_needle = f"%{normalize_utr(q) or q.strip().upper()}%"
        stmt = stmt.where(
            or_(
                Booking.booking_reference.ilike(needle),
                PaymentAttempt.attempt_reference.ilike(needle),
                PaymentAttempt.submitted_utr_normalized.ilike(norm_needle),
                PaymentAttempt.returned_utr_normalized.ilike(norm_needle),
                User.email.ilike(needle),
            )
        )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int((await db.execute(count_stmt)).scalar_one() or 0)

    if sort == "oldest_pending":
        stmt = stmt.order_by(asc(func.coalesce(PaymentAttempt.submitted_at, PaymentAttempt.created_at)))
    else:
        stmt = stmt.order_by(desc(func.coalesce(PaymentAttempt.submitted_at, PaymentAttempt.created_at)))

    offset = max(0, (page - 1) * page_size)
    rows = (await db.execute(stmt.offset(offset).limit(page_size))).all()
    items = await _serialize_queue_rows(db, rows)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def get_payment_detail(db: AsyncSession, attempt_id: UUID) -> dict:
    row = (
        await db.execute(
            select(PaymentAttempt, Booking, User, Event)
            .join(Booking, PaymentAttempt.booking_id == Booking.id)
            .join(User, Booking.user_id == User.id)
            .outerjoin(Event, Booking.event_id == Event.id)
            .options(
                selectinload(User.profile),
                selectinload(Event.organization),
                selectinload(Booking.items).selectinload(BookingItem.ticket_type),
            )
            .where(PaymentAttempt.id == attempt_id)
        )
    ).one_or_none()
    if not row:
        raise NotFoundError("Payment record not found.")

    att, bk, user, ev = row
    serialized = (await _serialize_queue_rows(db, [row]))[0]

    verifications = list(
        (
            await db.execute(
                select(PaymentVerification)
                .where(PaymentVerification.booking_id == bk.id)
                .order_by(PaymentVerification.decided_at.desc())
            )
        )
        .scalars()
        .all()
    )

    utr_check = att.submitted_utr_normalized or att.returned_utr_normalized
    duplicate_bookings = []
    if utr_check:
        dup_rows = (
            await db.execute(
                select(Booking.booking_reference, Booking.status, PaymentAttempt.id)
                .join(PaymentAttempt, PaymentAttempt.booking_id == Booking.id)
                .where(
                    Booking.id != bk.id,
                    or_(
                        PaymentAttempt.submitted_utr_normalized == utr_check,
                        PaymentAttempt.returned_utr_normalized == utr_check,
                    ),
                )
            )
        ).all()
        duplicate_bookings = [
            {"booking_reference": r[0], "booking_status": r[1], "attempt_id": str(r[2])} for r in dup_rows
        ]

    return {
        **serialized,
        "attempt": to_payment_attempt_response(att).model_dump(),
        "items": [
            {
                "ticket_type_name": it.ticket_type.name if it.ticket_type else "Pass",
                "quantity": it.quantity,
                "unit_price_paise": it.unit_price_paise,
                "subtotal_paise": it.subtotal_paise,
            }
            for it in bk.items
        ],
        "verifications": [
            {
                "id": str(v.id),
                "decision": v.decision,
                "verified_amount_paise": v.verified_amount_paise,
                "verification_source": v.verification_source,
                "rejection_reason": v.rejection_reason,
                "internal_notes": v.internal_notes,
                "decided_at": v.decided_at.isoformat(),
            }
            for v in verifications
        ],
        "duplicate_bookings": duplicate_bookings,
    }


async def acquire_review_lock(db: AsyncSession, attempt_id: UUID, reviewer: User) -> PaymentAttempt:
    now = datetime.now(timezone.utc)
    att = (await db.execute(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())).scalar_one_or_none()
    if not att:
        raise NotFoundError("Payment attempt not found.")
    if (
        att.review_locked_by is not None
        and att.review_locked_by != reviewer.id
        and att.review_lock_expires_at is not None
        and _utc(att.review_lock_expires_at) > now
    ):
        raise ConflictError("Another Finance officer is currently reviewing this payment.", code="REVIEW_LOCKED")

    att.review_locked_by = reviewer.id
    att.review_lock_expires_at = now + timedelta(minutes=10)
    if att.status in {"AWAITING_RECONCILIATION", "MATCH_SUGGESTED"}:
        att.status = "UNDER_REVIEW"
    await db.commit()
    return att


async def manual_match_transaction(
    db: AsyncSession,
    attempt_id: UUID,
    merchant_txn_id: UUID,
    reviewer: User,
) -> PaymentReconciliationRecord:
    att = (await db.execute(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id))).scalar_one_or_none()
    txn = (await db.execute(select(MerchantTransaction).where(MerchantTransaction.id == merchant_txn_id))).scalar_one_or_none()
    if not att or not txn:
        raise NotFoundError("Payment attempt or merchant transaction not found.")
    if txn.direction != "CREDIT":
        raise AppError("INVALID_TXN_DIRECTION", "Only CREDIT merchant transactions can be matched to bookings.")

    rec = (
        await db.execute(
            select(PaymentReconciliationRecord).where(
                PaymentReconciliationRecord.payment_attempt_id == att.id,
                PaymentReconciliationRecord.merchant_transaction_id == txn.id,
            )
        )
    ).scalar_one_or_none()
    if not rec:
        rec = PaymentReconciliationRecord(
            payment_attempt_id=att.id,
            merchant_transaction_id=txn.id,
            match_tier="MANUAL",
            confidence_score=100,
            match_reasons_json=["Manually linked by Finance officer"],
            resolution_status="SUGGESTED",
        )
        db.add(rec)
    else:
        rec.match_tier = "MANUAL"
        rec.match_reasons_json = rec.match_reasons_json + ["Manually confirmed candidate by Finance officer"]

    await record_audit_log(
        db,
        action="PAYMENT_MANUALLY_MATCHED",
        entity_type="payment_attempt",
        entity_id=str(att.id),
        actor_user_id=reviewer.id,
        after_json={"merchant_transaction_id": str(txn.id)},
    )
    await db.commit()
    return rec


async def approve_payment(
    db: AsyncSession,
    attempt_id: UUID,
    merchant_txn_id: Optional[UUID],
    internal_notes: Optional[str],
    reviewer: User,
    *,
    confirmed_bank_utr: Optional[str] = None,
    confirmed_amount_paise: Optional[int] = None,
    transaction_date: Optional[date] = None,
    transaction_timestamp: Optional[datetime] = None,
    verification_evidence_ref: Optional[str] = None,
    confirm_bank_record_checked: bool = False,
    verification_source_override: str = "CSV",
) -> dict:
    now = datetime.now(timezone.utc)
    att = (
        await db.execute(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
    ).scalar_one_or_none()
    if not att:
        raise NotFoundError("Payment attempt not found.")

    if (
        att.review_locked_by is not None
        and att.review_locked_by != reviewer.id
        and att.review_lock_expires_at is not None
        and _utc(att.review_lock_expires_at) > now
    ):
        raise ConflictError("Payment is locked by another Finance officer.", code="REVIEW_LOCKED")

    booking = (
        await db.execute(
            select(Booking)
            .options(
                selectinload(Booking.items),
                selectinload(Booking.event).selectinload(Event.venue),
            )
            .where(Booking.id == att.booking_id)
            .with_for_update()
        )
    ).scalar_one()

    # Resolve authoritative MerchantTransaction: either CSV-imported id or manual bank verification entry
    verification_source = verification_source_override
    txn: Optional[MerchantTransaction] = None

    if merchant_txn_id is not None:
        existing_approved_booking = (
            await db.execute(
                select(PaymentVerification).where(
                    PaymentVerification.booking_id == booking.id,
                    PaymentVerification.decision == "APPROVED",
                )
            )
        ).scalar_one_or_none()
        if existing_approved_booking:
            if existing_approved_booking.merchant_transaction_id == merchant_txn_id:
                tickets = await mint_tickets_for_confirmed_booking(db, booking)
                await db.commit()
                return {
                    "status": "APPROVED",
                    "booking_id": str(booking.id),
                    "booking_reference": booking.booking_reference,
                    "tickets_issued": len(tickets),
                    "ticket_references": [t.ticket_reference for t in tickets],
                    "idempotent": True,
                }
            raise ConflictError("This booking has already been approved.", code="DUPLICATE_BOOKING_APPROVAL")

        txn = (
            await db.execute(select(MerchantTransaction).where(MerchantTransaction.id == merchant_txn_id).with_for_update())
        ).scalar_one_or_none()
        if not txn:
            raise NotFoundError("Merchant transaction not found.")
    else:
        # Manual approval without CSV import: requires explicit bank record confirmation + UTR + amount
        existing_approved_booking = (
            await db.execute(
                select(PaymentVerification).where(
                    PaymentVerification.booking_id == booking.id,
                    PaymentVerification.decision == "APPROVED",
                )
            )
        ).scalar_one_or_none()
        if existing_approved_booking:
            raise ConflictError("This booking has already been approved.", code="DUPLICATE_BOOKING_APPROVAL")

        if not confirm_bank_record_checked:
            raise AppError(
                "BANK_CONFIRMATION_REQUIRED",
                "Manual verification requires confirming the transaction against official bank records.",
            )
        if not confirmed_bank_utr or confirmed_amount_paise is None:
            raise AppError(
                "MANUAL_VERIFICATION_FIELDS_REQUIRED",
                "Confirmed bank UTR and confirmed received amount are required for manual approval.",
            )
        raw_utr, norm_utr = validate_and_normalize_utr(confirmed_bank_utr)
        if confirmed_amount_paise != att.expected_amount_paise:
            raise AppError(
                "AMOUNT_MISMATCH",
                f"Expected {att.expected_amount_paise} paise but entered bank amount is {confirmed_amount_paise} paise.",
            )

        verification_source = "MANUAL_BANK_CHECK"
        # Reuse existing non-duplicate MerchantTransaction if bank CSV already imported this UTR, else insert MANUAL txn
        existing_txn = (
            await db.execute(
                select(MerchantTransaction)
                .where(
                    MerchantTransaction.normalized_utr == norm_utr,
                    MerchantTransaction.reconciliation_status != "DUPLICATE",
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if existing_txn:
            txn = existing_txn
        else:
            txn_date = transaction_date or (transaction_timestamp.date() if transaction_timestamp else now.astimezone(IST).date())
            fp = sha256_hex(f"MANUAL|{norm_utr}|{confirmed_amount_paise}|CREDIT")
            dup_fp = (
                await db.execute(select(MerchantTransaction).where(MerchantTransaction.dedup_fingerprint == fp))
            ).scalar_one_or_none()
            if dup_fp:
                txn = dup_fp
            else:
                txn = MerchantTransaction(
                    import_batch_id=None,
                    source="MANUAL",
                    verification_evidence_ref=verification_evidence_ref.strip() if verification_evidence_ref else None,
                    created_by=reviewer.id,
                    transaction_date=txn_date,
                    transaction_timestamp=transaction_timestamp or now,
                    direction="CREDIT",
                    amount_paise=confirmed_amount_paise,
                    utr_raw=raw_utr,
                    normalized_utr=norm_utr,
                    bank_txn_id=raw_utr,
                    remarks=f"Manual verification for {booking.booking_reference}",
                    payer_info=None,
                    beneficiary_info=(att.merchant_snapshot_json or {}).get("merchant_upi_id"),
                    dedup_fingerprint=fp,
                    reconciliation_status="UNMATCHED",
                )
                db.add(txn)
                try:
                    await db.flush()
                except IntegrityError:
                    await db.rollback()
                    raise ConflictError(
                        "Bank transaction with this UTR already exists or has already been allocated.",
                        code="MERCHANT_TRANSACTION_ALREADY_USED",
                    )

    if txn.direction != "CREDIT":
        raise AppError("INVALID_TXN_DIRECTION", "Cannot approve a DEBIT transaction.")
    if txn.amount_paise != att.expected_amount_paise:
        raise AppError(
            "AMOUNT_MISMATCH",
            f"Expected {att.expected_amount_paise} paise but bank transaction is {txn.amount_paise} paise.",
        )

    existing_txn_used = (
        await db.execute(
            select(PaymentVerification).where(
                PaymentVerification.merchant_transaction_id == txn.id,
                PaymentVerification.decision == "APPROVED",
            )
        )
    ).scalar_one_or_none()
    if existing_txn_used:
        raise ConflictError(
            "This merchant bank transaction has already been used to approve another booking.",
            code="MERCHANT_TRANSACTION_ALREADY_USED",
        )

    # Lock inventory rows and decrease available_count / increase confirmed_count upon confirmed payment
    tt_ids = sorted({it.ticket_type_id for it in booking.items})
    inv_rows = list(
        (
            await db.execute(
                select(TicketInventory)
                .where(TicketInventory.ticket_type_id.in_(tt_ids))
                .order_by(TicketInventory.ticket_type_id.asc())
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    inv_map = {inv.ticket_type_id: inv for inv in inv_rows}

    for item in booking.items:
        inv = inv_map.get(item.ticket_type_id)
        if not inv:
            raise ConflictError("Inventory record not found for ticket category.")
        if booking.status == "PENDING_VERIFICATION" and inv.pending_verification_count >= item.quantity:
            upd = await db.execute(
                update(TicketInventory)
                .where(
                    TicketInventory.ticket_type_id == item.ticket_type_id,
                    TicketInventory.pending_verification_count >= item.quantity,
                )
                .values(
                    pending_verification_count=TicketInventory.pending_verification_count - item.quantity,
                    confirmed_count=TicketInventory.confirmed_count + item.quantity,
                )
            )
        elif booking.status == "PENDING_PAYMENT" and inv.reserved_count >= item.quantity:
            upd = await db.execute(
                update(TicketInventory)
                .where(
                    TicketInventory.ticket_type_id == item.ticket_type_id,
                    TicketInventory.reserved_count >= item.quantity,
                )
                .values(
                    reserved_count=TicketInventory.reserved_count - item.quantity,
                    confirmed_count=TicketInventory.confirmed_count + item.quantity,
                )
            )
        elif booking.status in {"PENDING_VERIFICATION", "PENDING_PAYMENT", "EXPIRED"}:
            upd = await db.execute(
                update(TicketInventory)
                .where(
                    TicketInventory.ticket_type_id == item.ticket_type_id,
                    TicketInventory.available_count >= item.quantity,
                )
                .values(
                    available_count=TicketInventory.available_count - item.quantity,
                    confirmed_count=TicketInventory.confirmed_count + item.quantity,
                )
            )
            if upd.rowcount != 1:
                if booking.status == "EXPIRED":
                    raise ConflictError(
                        "Booking expired and inventory is no longer available. Issue a manual refund instead.",
                        code="LATE_PAYMENT_NO_INVENTORY_REFUND_REQUIRED",
                    )
                raise ConflictError(
                    "Ticket capacity has been filled before this payment could be verified; manual refund required.",
                    code="INVENTORY_EXHAUSTED_REFUND_REQUIRED",
                )
        else:
            raise ConflictError(f"Cannot approve booking in status '{booking.status}'.")

        if upd.rowcount != 1:
            raise ConflictError("Inventory transition mismatch during payment approval.")

    pv = PaymentVerification(
        booking_id=booking.id,
        payment_attempt_id=att.id,
        merchant_transaction_id=txn.id,
        decision="APPROVED",
        verified_amount_paise=txn.amount_paise,
        verification_source=verification_source,
        internal_notes=internal_notes,
        reviewer_id=reviewer.id,
        decided_at=now,
    )
    db.add(pv)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("Duplicate approval or merchant transaction already consumed.", code="DUPLICATE_APPROVAL")

    txn.reconciliation_status = "APPROVED"
    att.status = "APPROVED"
    att.hold_reason = None
    att.review_locked_by = None
    att.review_lock_expires_at = None
    booking.status = "CONFIRMED"
    booking.confirmed_at = now

    await db.execute(
        update(PaymentReconciliationRecord)
        .where(
            PaymentReconciliationRecord.payment_attempt_id == att.id,
            PaymentReconciliationRecord.merchant_transaction_id == txn.id,
        )
        .values(resolution_status="ACCEPTED", resolved_by=reviewer.id, resolved_at=now)
    )

    tickets = await mint_tickets_for_confirmed_booking(db, booking)
    student = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == booking.user_id))
    ).scalar_one()
    student_name = student.profile.full_name if student.profile else student.email
    ev_title = booking.event.title if booking.event else "Campus Pass"
    ev_date = booking.event.start_at.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST") if booking.event else "Campus Schedule"
    venue_name = (
        booking.event.venue.name
        if booking.event and booking.event.venue
        else (booking.event.custom_venue_name if booking.event else "Campus Venue")
    )
    verified_inr = f"₹{paise_to_upi_amount(txn.amount_paise)}"

    await enqueue_notification(
        db,
        user_id=booking.user_id,
        recipient_email=student.email,
        event_type="PAYMENT_VERIFIED",
        template_id="PAYMENT_VERIFIED",
        title="Payment verified — Your ticket is ready!",
        subject="Payment verified — Your ticket is ready!",
        body_paragraphs=[
            f"Hi {student_name},",
            f"Your UPI payment for {ev_title} ({booking.booking_reference}) has been verified against official bank records.",
            "Your digital QR admission pass is now active in My Tickets.",
        ],
        meta_rows=[
            ("Event", ev_title),
            ("Date", ev_date),
            ("Venue", venue_name or "Campus Venue"),
            ("Booking Reference", booking.booking_reference),
            ("Verified Amount", verified_inr),
            ("Tickets Issued", str(len(tickets))),
        ],
        cta_label="View My Ticket",
        cta_url=f"{get_settings().WEB_URL.rstrip('/')}/tickets",
        dedup_key=f"payment_approved:{booking.id}",
    )
    await record_audit_log(
        db,
        action="PAYMENT_FINANCE_APPROVED",
        entity_type="payment_verification",
        entity_id=str(pv.id),
        actor_user_id=reviewer.id,
        event_id=booking.event_id,
        after_json={
            "booking_reference": booking.booking_reference,
            "merchant_transaction_id": str(txn.id),
            "verification_source": verification_source,
            "verified_amount_paise": txn.amount_paise,
            "tickets_issued": len(tickets),
        },
    )
    await db.commit()
    return {
        "status": "APPROVED",
        "booking_id": str(booking.id),
        "booking_reference": booking.booking_reference,
        "tickets_issued": len(tickets),
        "ticket_references": [t.ticket_reference for t in tickets],
        "verification_source": verification_source,
        "idempotent": False,
    }


async def hold_payment(
    db: AsyncSession,
    attempt_id: UUID,
    reason: str,
    allow_utr_correction: bool,
    internal_notes: Optional[str],
    reviewer: User,
) -> dict:
    now = datetime.now(timezone.utc)
    att = (
        await db.execute(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
    ).scalar_one_or_none()
    if not att:
        raise NotFoundError("Payment attempt not found.")

    booking = (
        await db.execute(select(Booking).options(selectinload(Booking.event)).where(Booking.id == att.booking_id).with_for_update())
    ).scalar_one()
    if booking.status == "CONFIRMED":
        raise ConflictError("Cannot place an already confirmed booking on hold.")
    if booking.status in {"CANCELLED", "REFUNDED", "REJECTED"}:
        raise ConflictError(f"Cannot place booking in '{booking.status}' status on hold.")

    pv = PaymentVerification(
        booking_id=booking.id,
        payment_attempt_id=att.id,
        merchant_transaction_id=None,
        decision="ON_HOLD" if not allow_utr_correction else "INFO_REQUESTED",
        rejection_reason=reason,
        internal_notes=internal_notes,
        reviewer_id=reviewer.id,
        decided_at=now,
    )
    db.add(pv)

    att.status = "RESUBMISSION_REQUIRED" if allow_utr_correction else "ON_HOLD"
    att.hold_reason = reason
    att.review_locked_by = None
    att.review_lock_expires_at = None

    student = (await db.execute(select(User).where(User.id == booking.user_id))).scalar_one()
    ev_title = booking.event.title if booking.event else "Campus Pass"
    await enqueue_notification(
        db,
        user_id=booking.user_id,
        recipient_email=student.email,
        event_type="PAYMENT_ON_HOLD",
        template_id="PAYMENT_ON_HOLD",
        title="Action Needed on Payment Verification",
        subject=f"Payment Under Review — {ev_title}",
        body_paragraphs=[
            f"Your payment verification for booking {booking.booking_reference} has been placed on hold for review.",
            f"Note from Finance team: {reason}",
            "Your seats remain protected during review. You can check status or submit a corrected UTR if requested.",
        ],
        cta_label="View Booking Payment Status",
        cta_url=f"{get_settings().WEB_URL.rstrip('/')}/bookings/{booking.id}/pay",
        dedup_key=f"payment_hold:{pv.id}",
    )
    await record_audit_log(
        db,
        action="PAYMENT_PLACED_ON_HOLD",
        entity_type="payment_verification",
        entity_id=str(pv.id),
        actor_user_id=reviewer.id,
        event_id=booking.event_id,
        after_json={
            "booking_reference": booking.booking_reference,
            "reason": reason,
            "allow_utr_correction": allow_utr_correction,
            "attempt_status": att.status,
        },
    )
    await db.commit()
    return {
        "status": att.status,
        "booking_status": booking.status,
        "hold_reason": reason,
    }


async def batch_approve_payments(
    db: AsyncSession,
    items: list,
    internal_notes: Optional[str],
    reviewer: User,
) -> dict:
    approved: List[dict] = []
    failed: List[dict] = []
    for item in items:
        try:
            res = await approve_payment(
                db,
                item.attempt_id,
                item.merchant_transaction_id,
                internal_notes,
                reviewer,
            )
            approved.append(res)
        except Exception as exc:
            await db.rollback()
            failed.append(
                {
                    "attempt_id": str(item.attempt_id),
                    "merchant_transaction_id": str(item.merchant_transaction_id),
                    "error": getattr(exc, "message", str(exc)),
                    "code": getattr(exc, "code", "BATCH_ITEM_FAILED"),
                }
            )
    return {
        "approved_count": len(approved),
        "failed_count": len(failed),
        "approved": approved,
        "failed": failed,
    }


async def reject_payment(
    db: AsyncSession,
    attempt_id: UUID,
    reason: str,
    allow_resubmission: bool,
    internal_notes: Optional[str],
    reviewer: User,
) -> dict:
    now = datetime.now(timezone.utc)
    att = (
        await db.execute(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id).with_for_update())
    ).scalar_one_or_none()
    if not att:
        raise NotFoundError("Payment attempt not found.")

    booking = (
        await db.execute(select(Booking).options(selectinload(Booking.items)).where(Booking.id == att.booking_id).with_for_update())
    ).scalar_one()
    if booking.status == "CONFIRMED":
        raise ConflictError("Cannot reject an already confirmed booking.")

    pv = PaymentVerification(
        booking_id=booking.id,
        payment_attempt_id=att.id,
        merchant_transaction_id=None,
        decision="REJECTED",
        rejection_reason=reason,
        internal_notes=internal_notes,
        reviewer_id=reviewer.id,
        decided_at=now,
    )
    db.add(pv)

    tt_ids = sorted({it.ticket_type_id for it in booking.items})
    inv_rows = list(
        (
            await db.execute(
                select(TicketInventory)
                .where(TicketInventory.ticket_type_id.in_(tt_ids))
                .order_by(TicketInventory.ticket_type_id.asc())
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    inv_map = {inv.ticket_type_id: inv for inv in inv_rows}

    if allow_resubmission:
        att.status = "RESUBMISSION_REQUIRED"
        if booking.status == "PENDING_VERIFICATION":
            for item in booking.items:
                inv = inv_map.get(item.ticket_type_id)
                if inv and inv.pending_verification_count >= item.quantity:
                    await db.execute(
                        update(TicketInventory)
                        .where(
                            TicketInventory.ticket_type_id == item.ticket_type_id,
                            TicketInventory.pending_verification_count >= item.quantity,
                        )
                        .values(
                            pending_verification_count=TicketInventory.pending_verification_count - item.quantity,
                            reserved_count=TicketInventory.reserved_count + item.quantity,
                        )
                    )
            booking.status = "PENDING_PAYMENT"
            min_expiry = now + timedelta(minutes=get_settings().UNPAID_RESERVATION_MINUTES)
            if not booking.reservation_expires_at or _utc(booking.reservation_expires_at) < min_expiry:
                booking.reservation_expires_at = min_expiry
    else:
        att.status = "REJECTED"
        for item in booking.items:
            inv = inv_map.get(item.ticket_type_id)
            if booking.status == "PENDING_VERIFICATION" and inv and inv.pending_verification_count >= item.quantity:
                await db.execute(
                    update(TicketInventory)
                    .where(
                        TicketInventory.ticket_type_id == item.ticket_type_id,
                        TicketInventory.pending_verification_count >= item.quantity,
                    )
                    .values(
                        pending_verification_count=TicketInventory.pending_verification_count - item.quantity,
                        available_count=TicketInventory.available_count + item.quantity,
                    )
                )
            elif booking.status == "PENDING_PAYMENT" and inv and inv.reserved_count >= item.quantity:
                await db.execute(
                    update(TicketInventory)
                    .where(
                        TicketInventory.ticket_type_id == item.ticket_type_id,
                        TicketInventory.reserved_count >= item.quantity,
                    )
                    .values(
                        reserved_count=TicketInventory.reserved_count - item.quantity,
                        available_count=TicketInventory.available_count + item.quantity,
                    )
                )
        booking.status = "REJECTED"

    att.review_locked_by = None
    att.review_lock_expires_at = None
    student = (await db.execute(select(User).where(User.id == booking.user_id))).scalar_one()
    await enqueue_notification(
        db,
        user_id=booking.user_id,
        recipient_email=student.email,
        event_type="PAYMENT_REJECTED",
        template_id="PAYMENT_REJECTED",
        title="Payment Verification Update",
        subject=f"Payment Rejected — {booking.booking_reference}",
        body_paragraphs=[
            f"Your payment attempt for booking {booking.booking_reference} could not be verified.",
            f"Reason: {reason}",
        ],
        dedup_key=f"payment_rejected:{pv.id}",
    )
    await record_audit_log(
        db,
        action="PAYMENT_FINANCE_REJECTED",
        entity_type="payment_verification",
        entity_id=str(pv.id),
        actor_user_id=reviewer.id,
        event_id=booking.event_id,
        after_json={"reason": reason, "allow_resubmission": allow_resubmission, "booking_status": booking.status},
    )
    await db.commit()
    return {"status": att.status, "booking_status": booking.status}


async def request_refund(db: AsyncSession, booking_id: UUID, amount_paise: int, reason: str, actor: User) -> Refund:
    booking = (
        await db.execute(select(Booking).where(Booking.id == booking_id).with_for_update())
    ).scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found.")
    if booking.user_id != actor.id:
        raise ForbiddenError("You can only request a refund for your own booking.")
    if booking.booking_type != "PAID" or booking.status not in {"CONFIRMED", "EXPIRED"}:
        raise AppError("REFUND_NOT_ELIGIBLE", "Only paid confirmed or late-expired bookings can request a manual refund.")
    if amount_paise > booking.total_amount_paise:
        raise AppError("INVALID_REFUND_AMOUNT", "Refund amount cannot exceed total booking amount.")

    refund = Refund(
        booking_id=booking.id,
        requested_by=actor.id,
        refund_amount_paise=amount_paise,
        reason=reason,
        status="REQUESTED",
    )
    db.add(refund)
    if booking.status == "CONFIRMED":
        booking.status = "REFUND_PENDING"
    await record_audit_log(
        db,
        action="REFUND_REQUESTED",
        entity_type="refund",
        entity_id=str(refund.id),
        actor_user_id=actor.id,
        after_json={"booking_id": str(booking.id), "amount_paise": amount_paise},
    )
    await db.commit()
    return refund


async def process_refund(
    db: AsyncSession,
    refund_id: UUID,
    new_status: str,
    refund_utr: Optional[str],
    notes: Optional[str],
    reviewer: User,
) -> Refund:
    now = datetime.now(timezone.utc)
    refund = (await db.execute(select(Refund).where(Refund.id == refund_id).with_for_update())).scalar_one_or_none()
    if not refund:
        raise NotFoundError("Refund request not found.")
    if new_status == "COMPLETED" and not normalize_utr(refund_utr):
        raise AppError("REFUND_UTR_REQUIRED", "Manual refund UTR/reference is required to mark a refund COMPLETED.")

    booking = (
        await db.execute(select(Booking).options(selectinload(Booking.items)).where(Booking.id == refund.booking_id).with_for_update())
    ).scalar_one()

    refund.status = new_status
    refund.refund_utr = normalize_utr(refund_utr) if refund_utr else refund.refund_utr
    refund.notes = notes or refund.notes
    refund.processed_by = reviewer.id
    refund.processed_at = now

    if new_status == "COMPLETED":
        booking.status = "REFUNDED"
        # Revoke any tickets issued for this booking & release confirmed inventory
        await db.execute(
            update(Ticket)
            .where(Ticket.booking_id == booking.id, Ticket.status == "ACTIVE")
            .values(status="REVOKED", revoked_at=now, revocation_reason="Refund completed")
        )
        for item in booking.items:
            await db.execute(
                update(TicketInventory)
                .where(
                    TicketInventory.ticket_type_id == item.ticket_type_id,
                    TicketInventory.confirmed_count >= item.quantity,
                )
                .values(
                    confirmed_count=TicketInventory.confirmed_count - item.quantity,
                    available_count=TicketInventory.available_count + item.quantity,
                )
            )
    elif new_status == "REJECTED" and booking.status == "REFUND_PENDING":
        booking.status = "CONFIRMED"

    await record_audit_log(
        db,
        action=f"REFUND_{new_status}",
        entity_type="refund",
        entity_id=str(refund.id),
        actor_user_id=reviewer.id,
        after_json={"refund_utr": refund.refund_utr, "booking_status": booking.status},
    )
    await db.commit()
    return refund
