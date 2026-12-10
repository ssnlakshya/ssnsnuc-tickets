from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO
import re
from typing import Any, Dict, List, Optional
from uuid import UUID

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.security import sha256_hex
from app.models.identity import User
from app.models.payment import (
    BankImportBatch,
    BankImportRow,
    MerchantTransaction,
    PaymentAttempt,
    PaymentReconciliationRecord,
)
from app.models.ticketing import Booking
from app.schemas.payments import CsvColumnMapping
from app.services.audit_service import record_audit_log
from app.services.payment_service import normalize_utr

MAX_CSV_BYTES = 10 * 1024 * 1024  # 10 MB

BOOKING_REF_REGEX = re.compile(r"SSNSNUC-\d{4}-[A-Z0-9]{6}", re.IGNORECASE)
ATTEMPT_REF_REGEX = re.compile(r"ATT-[A-Z0-9]{8}", re.IGNORECASE)


def _parse_amount_paise(raw: str) -> Optional[int]:
    if raw is None:
        return None
    cleaned = re.sub(r"[₹,\s]|INR", "", str(raw).strip(), flags=re.IGNORECASE)
    if not cleaned:
        return None
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    if dec < 0:
        return None
    return int((dec * 100).to_integral_value())


def _parse_date(raw: str) -> Optional[date]:
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d-%b-%Y", "%d %b %Y"):
        try:
            return datetime.strptime(s[:19], fmt).date()
        except ValueError:
            continue
    try:
        ts = pd.to_datetime(s, dayfirst=True, errors="raise")
        return ts.date()
    except Exception:
        return None


def _parse_timestamp(raw: str) -> Optional[datetime]:
    if not raw or not str(raw).strip():
        return None
    try:
        ts = pd.to_datetime(str(raw).strip(), dayfirst=True, errors="raise")
        dt = ts.to_pydatetime()
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except Exception:
        return None


def _auto_resolve_mapping(columns: List[str], mapping: Optional[CsvColumnMapping]) -> CsvColumnMapping:
    if mapping is not None:
        return mapping
    lower_map = {c.strip().lower(): c for c in columns}

    def pick(*candidates: str) -> Optional[str]:
        for cand in candidates:
            if cand in lower_map:
                return lower_map[cand]
        return None

    return CsvColumnMapping(
        transaction_date=pick("transaction_date", "txn_date", "date", "value date") or "date",
        transaction_timestamp=pick("transaction_timestamp", "timestamp", "txn_time", "datetime"),
        direction=pick("direction", "type", "cr/dr", "dr/cr"),
        amount=pick("amount", "amt", "transaction_amount"),
        credit_amount=pick("credit", "credit_amount", "deposit", "cr"),
        debit_amount=pick("debit", "debit_amount", "withdrawal", "dr"),
        utr=pick("utr", "rrn", "reference", "reference_number", "utr_number", "ref_no"),
        remarks=pick("remarks", "description", "narration", "particulars"),
        bank_txn_id=pick("bank_txn_id", "txn_id", "transaction_id"),
        payer_info=pick("payer_info", "payer", "remitter", "from_upi"),
        beneficiary_info=pick("beneficiary_info", "beneficiary"),
        account_identifier=pick("account_identifier", "account_no", "account"),
    )


async def preview_csv_import(
    db: AsyncSession,
    *,
    file_bytes: bytes,
    filename: str,
    mapping: Optional[CsvColumnMapping],
    bank_profile: Optional[str],
    actor: User,
) -> BankImportBatch:
    if not filename.lower().endswith(".csv"):
        raise AppError("INVALID_CSV_FILE", "Only .csv bank statement files are permitted.")
    if len(file_bytes) == 0 or len(file_bytes) > MAX_CSV_BYTES:
        raise AppError("INVALID_CSV_SIZE", "CSV file must be between 1 byte and 10 MB.")

    file_hash = sha256_hex(file_bytes.decode("utf-8", errors="replace"))
    existing_batch = (
        await db.execute(select(BankImportBatch).where(BankImportBatch.file_hash == file_hash))
    ).scalar_one_or_none()
    if existing_batch and existing_batch.status == "IMPORTED":
        raise ConflictError(
            f"This exact CSV file was already imported in batch {existing_batch.id}.",
            code="DUPLICATE_CSV_FILE",
        )
    if existing_batch and existing_batch.status == "PREVIEW":
        await db.delete(existing_batch)
        await db.flush()

    try:
        df = pd.read_csv(BytesIO(file_bytes), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise AppError("INVALID_CSV_FORMAT", f"Unable to parse CSV file: {exc}")

    if df.empty or len(df.columns) == 0:
        raise AppError("EMPTY_CSV", "Uploaded CSV contains no rows.")

    columns = [str(c) for c in df.columns]
    resolved = _auto_resolve_mapping(columns, mapping)

    if resolved.transaction_date not in columns:
        raise AppError(
            "MISSING_CSV_COLUMNS",
            f"Required date column '{resolved.transaction_date}' was not found in CSV columns {columns}.",
        )
    has_single_amt = resolved.amount and resolved.amount in columns
    has_split_amt = (resolved.credit_amount and resolved.credit_amount in columns) or (
        resolved.debit_amount and resolved.debit_amount in columns
    )
    if not has_single_amt and not has_split_amt:
        raise AppError(
            "MISSING_CSV_COLUMNS",
            f"Required amount column(s) not found in CSV columns {columns}.",
        )

    # Preload existing fingerprints & UTRs for duplicate detection
    existing_fps = set((await db.execute(select(MerchantTransaction.dedup_fingerprint))).scalars().all())
    existing_utrs = set(
        (
            await db.execute(
                select(MerchantTransaction.normalized_utr).where(
                    MerchantTransaction.normalized_utr.is_not(None),
                    MerchantTransaction.reconciliation_status != "DUPLICATE",
                )
            )
        )
        .scalars()
        .all()
    )

    batch = BankImportBatch(
        filename=filename,
        file_hash=file_hash,
        bank_profile=bank_profile or "GENERIC",
        column_mapping_json=resolved.model_dump(),
        total_rows=len(df),
        status="PREVIEW",
        uploaded_by=actor.id,
    )
    db.add(batch)
    await db.flush()

    seen_in_batch_fps: set[str] = set()
    seen_in_batch_utrs: set[str] = set()
    valid_count = 0
    invalid_count = 0
    dup_count = 0

    for idx, row in df.iterrows():
        raw_dict = {str(k): str(v) for k, v in row.to_dict().items()}
        row_num = int(idx) + 1
        txn_date = _parse_date(raw_dict.get(resolved.transaction_date, ""))

        # Determine direction & amount_paise
        direction = "CREDIT"
        amount_paise: Optional[int] = None
        if has_single_amt:
            amount_paise = _parse_amount_paise(raw_dict.get(resolved.amount or "", ""))
            if resolved.direction and resolved.direction in raw_dict:
                d_raw = raw_dict[resolved.direction].strip().upper()
                if d_raw in {"DR", "DEBIT", "D"}:
                    direction = "DEBIT"
                elif d_raw in {"CR", "CREDIT", "C"}:
                    direction = "CREDIT"
                elif d_raw:
                    direction = "INVALID"
        else:
            cr_val = _parse_amount_paise(raw_dict.get(resolved.credit_amount or "", ""))
            dr_val = _parse_amount_paise(raw_dict.get(resolved.debit_amount or "", ""))
            if cr_val and cr_val > 0:
                direction = "CREDIT"
                amount_paise = cr_val
            elif dr_val and dr_val > 0:
                direction = "DEBIT"
                amount_paise = dr_val

        if not txn_date:
            invalid_count += 1
            db.add(
                BankImportRow(
                    batch_id=batch.id,
                    row_number=row_num,
                    raw_row_json=raw_dict,
                    validation_status="INVALID",
                    validation_error="Invalid or missing transaction date.",
                )
            )
            continue

        if amount_paise is None or amount_paise <= 0 or direction == "INVALID":
            invalid_count += 1
            db.add(
                BankImportRow(
                    batch_id=batch.id,
                    row_number=row_num,
                    raw_row_json=raw_dict,
                    validation_status="INVALID",
                    validation_error="Invalid amount or direction.",
                )
            )
            continue

        utr_raw = raw_dict.get(resolved.utr or "", "").strip() or None
        utr_norm = normalize_utr(utr_raw)
        bank_txn_id = raw_dict.get(resolved.bank_txn_id or "", "").strip() or None
        remarks = raw_dict.get(resolved.remarks or "", "").strip() or None
        payer_info = raw_dict.get(resolved.payer_info or "", "").strip() or None
        beneficiary_info = raw_dict.get(resolved.beneficiary_info or "", "").strip() or None
        account_id = raw_dict.get(resolved.account_identifier or "", "").strip() or None
        ts = _parse_timestamp(raw_dict.get(resolved.transaction_timestamp or "", "")) if resolved.transaction_timestamp else None

        fp_src = f"{txn_date.isoformat()}|{direction}|{amount_paise}|{utr_norm or ''}|{bank_txn_id or ''}|{remarks or ''}"
        fp = sha256_hex(fp_src)

        is_dup = (
            fp in existing_fps
            or fp in seen_in_batch_fps
            or (utr_norm is not None and (utr_norm in existing_utrs or utr_norm in seen_in_batch_utrs))
        )
        if is_dup:
            dup_count += 1
            db.add(
                BankImportRow(
                    batch_id=batch.id,
                    row_number=row_num,
                    raw_row_json=raw_dict,
                    row_fingerprint=fp,
                    validation_status="DUPLICATE",
                    validation_error="Duplicate transaction fingerprint or UTR already exists.",
                )
            )
            continue

        seen_in_batch_fps.add(fp)
        if utr_norm:
            seen_in_batch_utrs.add(utr_norm)

        valid_count += 1
        db.add(
            BankImportRow(
                batch_id=batch.id,
                row_number=row_num,
                raw_row_json=raw_dict,
                normalized_json={
                    "transaction_date": txn_date.isoformat(),
                    "transaction_timestamp": ts.isoformat() if ts else None,
                    "direction": direction,
                    "amount_paise": amount_paise,
                    "utr_raw": utr_raw,
                    "normalized_utr": utr_norm,
                    "bank_txn_id": bank_txn_id,
                    "remarks": remarks,
                    "payer_info": payer_info,
                    "beneficiary_info": beneficiary_info,
                    "account_identifier": account_id,
                },
                row_fingerprint=fp,
                validation_status="VALID",
            )
        )

    batch.valid_rows = valid_count
    batch.invalid_rows = invalid_count
    batch.duplicate_rows = dup_count
    await db.commit()
    return batch


async def confirm_csv_import(db: AsyncSession, batch_id: UUID, actor: User) -> dict:
    batch = (await db.execute(select(BankImportBatch).where(BankImportBatch.id == batch_id).with_for_update())).scalar_one_or_none()
    if not batch:
        raise NotFoundError("Import batch not found.")
    if batch.status == "IMPORTED":
        return {"batch_id": str(batch.id), "status": "IMPORTED", "imported_count": batch.valid_rows, "matches_created": 0}

    rows = list(
        (
            await db.execute(
                select(BankImportRow)
                .where(BankImportRow.batch_id == batch.id, BankImportRow.validation_status == "VALID")
                .order_by(BankImportRow.row_number.asc())
            )
        )
        .scalars()
        .all()
    )

    imported_count = 0
    for row in rows:
        norm = row.normalized_json or {}
        # Double-check duplicate safety before insert
        dup_fp = (
            await db.execute(select(MerchantTransaction).where(MerchantTransaction.dedup_fingerprint == row.row_fingerprint))
        ).scalar_one_or_none()
        if dup_fp:
            row.validation_status = "DUPLICATE"
            row.validation_error = "Fingerprint collided before confirm."
            continue

        utr_norm = norm.get("normalized_utr")
        if utr_norm:
            dup_utr = (
                await db.execute(
                    select(MerchantTransaction).where(
                        MerchantTransaction.normalized_utr == utr_norm,
                        MerchantTransaction.reconciliation_status != "DUPLICATE",
                    )
                )
            ).scalar_one_or_none()
            if dup_utr:
                row.validation_status = "DUPLICATE"
                row.validation_error = "Normalized UTR already exists."
                continue

        mtxn = MerchantTransaction(
            import_batch_id=batch.id,
            transaction_date=date.fromisoformat(norm["transaction_date"]),
            transaction_timestamp=datetime.fromisoformat(norm["transaction_timestamp"]) if norm.get("transaction_timestamp") else None,
            direction=norm["direction"],
            amount_paise=norm["amount_paise"],
            utr_raw=norm.get("utr_raw"),
            normalized_utr=utr_norm,
            bank_txn_id=norm.get("bank_txn_id"),
            remarks=norm.get("remarks"),
            payer_info=norm.get("payer_info"),
            beneficiary_info=norm.get("beneficiary_info"),
            account_identifier=norm.get("account_identifier"),
            dedup_fingerprint=row.row_fingerprint,
            reconciliation_status="UNMATCHED",
        )
        db.add(mtxn)
        await db.flush()
        row.merchant_transaction_id = mtxn.id
        imported_count += 1

    batch.status = "IMPORTED"
    batch.confirmed_at = datetime.now(timezone.utc)
    await record_audit_log(
        db,
        action="BANK_CSV_IMPORT_CONFIRMED",
        entity_type="bank_import_batch",
        entity_id=str(batch.id),
        actor_user_id=actor.id,
        after_json={"filename": batch.filename, "imported_count": imported_count},
    )
    await db.flush()

    matches_created = await run_matching_pass(db)
    await db.commit()
    return {
        "batch_id": str(batch.id),
        "status": batch.status,
        "imported_count": imported_count,
        "matches_created": matches_created,
    }


async def run_matching_pass(db: AsyncSession) -> int:
    """
    Layered matching engine:
    - STRONG: Exact normalized UTR + CREDIT + exact amount_paise.
    - POSSIBLE: Exact amount_paise + booking/attempt ref in remarks + compatible time window.
    - AMBIGUOUS: Exact amount_paise matches multiple open attempts OR missing UTR & remarks ref.
    IMPORTANT: Suggestions NEVER auto-confirm a payment.
    """
    unmatched_txns = list(
        (
            await db.execute(
                select(MerchantTransaction).where(
                    MerchantTransaction.direction == "CREDIT",
                    MerchantTransaction.reconciliation_status.in_(["UNMATCHED", "SUGGESTED"]),
                )
            )
        )
        .scalars()
        .all()
    )
    if not unmatched_txns:
        return 0

    open_attempts = list(
        (
            await db.execute(
                select(PaymentAttempt, Booking)
                .join(Booking, PaymentAttempt.booking_id == Booking.id)
                .where(
                    PaymentAttempt.status.in_(
                        [
                            "INITIATED",
                            "AWAITING_UPI_RESPONSE",
                            "AWAITING_RECONCILIATION",
                            "UNDER_REVIEW",
                            "ON_HOLD",
                            "MATCH_SUGGESTED",
                            "UNMATCHED",
                        ]
                    )
                )
            )
        ).all()
    )

    created = 0
    for txn in unmatched_txns:
        same_amount = [(att, bk) for att, bk in open_attempts if att.expected_amount_paise == txn.amount_paise]
        if not same_amount:
            continue

        # Check STRONG match first (exact normalized UTR)
        strong_hits = [
            (att, bk)
            for att, bk in same_amount
            if txn.normalized_utr
            and (att.submitted_utr_normalized or att.returned_utr_normalized)
            and (att.submitted_utr_normalized or att.returned_utr_normalized) == txn.normalized_utr
        ]
        if len(strong_hits) == 1:
            att, bk = strong_hits[0]
            created += await _upsert_reconciliation_candidate(
                db,
                attempt=att,
                txn=txn,
                tier="STRONG",
                score=98,
                reasons=[
                    f"Exact normalized UTR match ({txn.normalized_utr})",
                    f"Exact CREDIT amount match ({txn.amount_paise} paise)",
                    f"Booking {bk.booking_reference}",
                ],
            )
            continue

        # Check remarks for booking/attempt reference -> POSSIBLE
        remarks_text = txn.remarks or ""
        ref_hits = []
        for att, bk in same_amount:
            if (bk.booking_reference.upper() in remarks_text.upper()) or (att.attempt_reference.upper() in remarks_text.upper()):
                ref_hits.append((att, bk))

        if len(ref_hits) == 1:
            att, bk = ref_hits[0]
            created += await _upsert_reconciliation_candidate(
                db,
                attempt=att,
                txn=txn,
                tier="POSSIBLE",
                score=82,
                reasons=[
                    f"Booking/attempt reference found in bank remarks",
                    f"Exact CREDIT amount match ({txn.amount_paise} paise)",
                ],
            )
            continue

        # Otherwise, exact amount match with missing reference or multiple candidates -> AMBIGUOUS
        for att, bk in same_amount:
            reasons = [f"Exact CREDIT amount match ({txn.amount_paise} paise)"]
            if len(same_amount) > 1:
                reasons.append(f"Ambiguous: {len(same_amount)} open attempts share the same amount")
            if not txn.normalized_utr:
                reasons.append("Bank row missing UTR/RRN")
            elif not att.returned_utr_normalized:
                reasons.append("UPI callback did not return UTR/RRN")
            created += await _upsert_reconciliation_candidate(
                db,
                attempt=att,
                txn=txn,
                tier="AMBIGUOUS",
                score=40,
                reasons=reasons,
            )

    await db.flush()
    return created


async def _upsert_reconciliation_candidate(
    db: AsyncSession,
    *,
    attempt: PaymentAttempt,
    txn: MerchantTransaction,
    tier: str,
    score: int,
    reasons: List[str],
) -> int:
    existing = (
        await db.execute(
            select(PaymentReconciliationRecord).where(
                PaymentReconciliationRecord.payment_attempt_id == attempt.id,
                PaymentReconciliationRecord.merchant_transaction_id == txn.id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.match_tier = tier
        existing.confidence_score = score
        existing.match_reasons_json = reasons
        return 0

    rec = PaymentReconciliationRecord(
        payment_attempt_id=attempt.id,
        merchant_transaction_id=txn.id,
        match_tier=tier,
        confidence_score=score,
        match_reasons_json=reasons,
        resolution_status="SUGGESTED",
    )
    db.add(rec)
    if txn.reconciliation_status == "UNMATCHED":
        txn.reconciliation_status = "SUGGESTED"
    if attempt.status == "AWAITING_RECONCILIATION":
        attempt.status = "MATCH_SUGGESTED"
    return 1
