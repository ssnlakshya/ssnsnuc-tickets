from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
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
from app.models.ticketing import Booking, Ticket
from app.services.audit_service import record_audit_log
from app.services.notification_service import enqueue_notification
from app.services.payment_service import _utc, normalize_utr
from app.services.ticket_service import mint_tickets_for_confirmed_booking


async def get_finance_summary(db: AsyncSession) -> dict:
    total_attempts = (await db.execute(select(func.count()).select_from(PaymentAttempt))).scalar_one()
    pending_verif = (
        await db.execute(
            select(func.count()).select_from(Booking).where(Booking.status == "PENDING_VERIFICATION")
        )
    ).scalar_one()
    approved_count = (
        await db.execute(select(func.count()).select_from(PaymentVerification).where(PaymentVerification.decision == "APPROVED"))
    ).scalar_one()
    rejected_count = (
        await db.execute(select(func.count()).select_from(PaymentVerification).where(PaymentVerification.decision == "REJECTED"))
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
        "approved_payments": approved_count,
        "rejected_payments": rejected_count,
        "overdue_verifications": overdue_count,
        "gross_confirmed_paise": int(gross_confirmed_paise or 0),
        "refunded_paise": int(refunded_paise or 0),
        "net_confirmed_paise": int((gross_confirmed_paise or 0) - (refunded_paise or 0)),
        "imported_bank_transactions": imported_txns,
        "unmatched_merchant_transactions": unmatched_txns,
        "csv_import_batches": import_batches,
    }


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
        is_overdue = bool(bk.status == "PENDING_VERIFICATION" and att.submitted_at and _utc(att.submitted_at) < overdue_cutoff)
        result.append(
            {
                "attempt_id": att.id,
                "attempt_reference": att.attempt_reference,
                "attempt_status": att.status,
                "booking_id": bk.id,
                "booking_reference": bk.booking_reference,
                "booking_status": bk.status,
                "student_name": user.profile.full_name if user.profile else user.email,
                "student_email": user.email,
                "event_title": ev.title if ev else "Festival Pass",
                "organization_name": ev.organization.name if ev and ev.organization else "SSN Lakshya",
                "expected_amount_paise": att.expected_amount_paise,
                "callback_received": att.callback_received,
                "callback_status": att.callback_status,
                "returned_utr_normalized": att.returned_utr_normalized,
                "submitted_at": att.submitted_at,
                "created_at": att.created_at,
                "is_overdue": is_overdue,
                "review_locked_by": att.review_locked_by,
                "candidates": recs,
            }
        )
    return result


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
    merchant_txn_id: UUID,
    internal_notes: Optional[str],
    reviewer: User,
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
            .options(selectinload(Booking.items))
            .where(Booking.id == att.booking_id)
            .with_for_update()
        )
    ).scalar_one()

    # Idempotency / duplicate approval check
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
            return {"status": "APPROVED", "booking_id": str(booking.id), "tickets_issued": len(tickets), "idempotent": True}
        raise ConflictError("This booking has already been approved.", code="DUPLICATE_BOOKING_APPROVAL")

    txn = (
        await db.execute(select(MerchantTransaction).where(MerchantTransaction.id == merchant_txn_id).with_for_update())
    ).scalar_one_or_none()
    if not txn:
        raise NotFoundError("Merchant transaction not found.")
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

    # Lock inventory rows and transition counts safely
    tt_ids = sorted({it.ticket_type_id for it in booking.items})
    await db.execute(
        select(TicketInventory)
        .where(TicketInventory.ticket_type_id.in_(tt_ids))
        .order_by(TicketInventory.ticket_type_id.asc())
        .with_for_update()
    )

    for item in booking.items:
        if booking.status == "PENDING_VERIFICATION":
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
        elif booking.status == "PENDING_PAYMENT":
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
        elif booking.status == "EXPIRED":
            # Late payment: only confirm if inventory is still available; never oversell!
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
                raise ConflictError(
                    "Booking expired and inventory is no longer available. Issue a manual refund instead.",
                    code="LATE_PAYMENT_NO_INVENTORY_REFUND_REQUIRED",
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
    student = (await db.execute(select(User).where(User.id == booking.user_id))).scalar_one()
    await enqueue_notification(
        db,
        user_id=booking.user_id,
        recipient_email=student.email,
        event_type="PAYMENT_VERIFIED",
        template_id="PAYMENT_VERIFIED",
        title="Payment Verified & QR Pass Issued",
        subject=f"Payment Confirmed — {booking.booking_reference}",
        body_paragraphs=[
            f"SSN Lakshya Finance has verified your payment for booking {booking.booking_reference}.",
            "Your digital QR pass is now active in My Tickets.",
        ],
        meta_rows=[("Booking Reference", booking.booking_reference), ("Tickets Issued", str(len(tickets)))],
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
            "tickets_issued": len(tickets),
        },
    )
    await db.commit()
    return {
        "status": "APPROVED",
        "booking_id": str(booking.id),
        "booking_reference": booking.booking_reference,
        "tickets_issued": len(tickets),
        "idempotent": False,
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
    await db.execute(
        select(TicketInventory)
        .where(TicketInventory.ticket_type_id.in_(tt_ids))
        .order_by(TicketInventory.ticket_type_id.asc())
        .with_for_update()
    )

    if allow_resubmission:
        att.status = "RESUBMISSION_REQUIRED"
        if booking.status == "PENDING_VERIFICATION":
            for item in booking.items:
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
    else:
        att.status = "REJECTED"
        for item in booking.items:
            if booking.status == "PENDING_VERIFICATION":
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
            elif booking.status == "PENDING_PAYMENT":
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
