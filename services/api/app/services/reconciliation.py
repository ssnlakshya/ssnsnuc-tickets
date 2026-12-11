import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO
import re
from typing import Any, Dict, List, Optional
from uuid import UUID

import pandas as pd
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.security import sha256_hex
from app.models.event import Event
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
from app.services.rbac_service import require_scoped_permission, user_has_permission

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
    for fmt in (
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%Y/%m/%d",
        "%d-%b-%Y",
        "%d %b %Y",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
    ):
        try:
            return datetime.strptime(s[:26], fmt).date()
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
    s = str(raw).strip()
    if len(s) <= 11 and ":" not in s and "T" not in s:
        return None
    try:
        ts = pd.to_datetime(s, dayfirst=True, errors="raise")
        dt = ts.to_pydatetime()
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except Exception:
        return None


_BANK_REMARK_UTR_PATTERNS = [
    # e.g. UPI/671113075124/Mr Sathiya Priyan R, UPI-671113075124-..., IMPS/123456789012/..., UPI/DR/123456789012/...
    re.compile(r"(?:UPI|IMPS|NEFT|RTGS)(?:AR|CR|DR)?[/-](?:(?:CR|DR|[A-Z]{2,6})[/-])?([0-9]{10,22})", re.IGNORECASE),
    # Explicit labeled UTR / RRN / REF NO
    re.compile(r"\b(?:UTR|RRN|REF(?:\s*NO)?|TXN(?:\s*ID)?)\s*[:#/-]?\s*([A-Z0-9]{10,24})\b", re.IGNORECASE),
    # Fallback standalone 12-digit NPCI RRN
    re.compile(r"\b(\d{12})\b"),
]


def _extract_utr_from_remarks(remarks: Optional[str], bank_txn_id: Optional[str] = None) -> tuple[Optional[str], Optional[str]]:
    """Extract raw & normalized UTR/RRN from bank statement Description/Narration strings."""
    for src in (remarks, bank_txn_id):
        if not src:
            continue
        text = str(src).strip()
        for pat in _BANK_REMARK_UTR_PATTERNS:
            m = pat.search(text)
            if m:
                raw_token = m.group(1).strip()
                norm = normalize_utr(raw_token)
                if norm and len(norm) >= 6:
                    return raw_token, norm
    return None, None


def _extract_payer_from_remarks(remarks: Optional[str]) -> Optional[str]:
    if not remarks:
        return None
    parts = [p.strip() for p in re.split(r"[/|]", str(remarks)) if p.strip()]
    if len(parts) >= 3 and parts[0].upper().startswith(("UPI", "IMPS", "NEFT")):
        cand = parts[2]
        if cand and not cand.isdigit() and len(cand) >= 2:
            return cand[:160]
    return None


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(h).strip().lower()).strip()


def _auto_resolve_mapping(columns: List[str], mapping: Optional[CsvColumnMapping]) -> CsvColumnMapping:
    if mapping is not None:
        return mapping
    lower_map = {c.strip().lower(): c for c in columns}
    norm_map = {_norm_header(c): c for c in columns}

    def pick(*candidates: str, contains: tuple[str, ...] = ()) -> Optional[str]:
        for cand in candidates:
            if cand in lower_map:
                return lower_map[cand]
            nc = _norm_header(cand)
            if nc in norm_map:
                return norm_map[nc]
        for col in columns:
            cl = col.strip().lower()
            if any(sub in cl for sub in contains):
                return col
        return None

    return CsvColumnMapping(
        transaction_date=pick(
            "transaction_date", "txn_date", "txn date", "tran date", "posting date", "date", "value date",
            contains=("txn date", "transaction date", "tran date"),
        ) or "date",
        transaction_timestamp=pick("transaction_timestamp", "timestamp", "txn_time", "txn time", "datetime"),
        direction=pick("direction", "transaction type", "txn type", "type", "cr/dr", "dr/cr", contains=("dr/cr", "cr/dr")),
        amount=pick("amount", "amt", "transaction_amount", "transaction amount", "txn amount", "amount inr"),
        credit_amount=pick(
            "deposits (cr)", "deposit (cr)", "deposits cr", "deposit cr", "credit", "credit_amount", "credit amount",
            "deposit", "deposits", "cr", "cr amount", "deposit amt", "credit amt",
            contains=("deposit", "(cr)", "credit"),
        ),
        debit_amount=pick(
            "withdrawals (dr)", "withdrawal (dr)", "withdrawals dr", "withdrawal dr", "debit", "debit_amount", "debit amount",
            "withdrawal", "withdrawals", "dr", "dr amount", "withdrawal amt", "debit amt",
            contains=("withdrawal", "(dr)", "debit"),
        ),
        utr=pick(
            "utr", "rrn", "reference", "reference_number", "reference number", "utr_number", "utr number",
            "ref_no", "ref no", "cheque no", "chq/ref no", "ref no./cheque no.", "cheque/ref no", "tran id",
        ),
        remarks=pick(
            "remarks", "description", "narration", "particulars", "transaction remarks", "details",
            contains=("description", "narration", "particular", "remark"),
        ),
        bank_txn_id=pick("bank_txn_id", "txn_id", "transaction_id", "transaction id", "txn id"),
        payer_info=pick("payer_info", "payer", "remitter", "from_upi", "payer name"),
        beneficiary_info=pick("beneficiary_info", "beneficiary"),
        account_identifier=pick("account_identifier", "account_no", "account no", "account"),
    )


async def preview_csv_import(
    db: AsyncSession,
    *,
    file_bytes: bytes,
    filename: str,
    mapping: Optional[CsvColumnMapping],
    bank_profile: Optional[str],
    actor: User,
    event_id: Optional[UUID] = None,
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

    df.columns = [str(c).lstrip("\ufeff").strip() for c in df.columns]
    columns = list(df.columns)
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
        event_id=event_id,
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
        if not utr_norm:
            ext_raw, ext_norm = _extract_utr_from_remarks(remarks, bank_txn_id)
            if ext_norm:
                utr_raw = ext_raw
                utr_norm = ext_norm
        payer_info = raw_dict.get(resolved.payer_info or "", "").strip() or _extract_payer_from_remarks(remarks)
        beneficiary_info = raw_dict.get(resolved.beneficiary_info or "", "").strip() or None
        account_id = raw_dict.get(resolved.account_identifier or "", "").strip() or None
        ts = (
            _parse_timestamp(raw_dict.get(resolved.transaction_timestamp or "", ""))
            if resolved.transaction_timestamp
            else None
        ) or _parse_timestamp(raw_dict.get(resolved.transaction_date, ""))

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


async def confirm_csv_import(
    db: AsyncSession,
    batch_id: UUID,
    actor: User,
    *,
    event_id: Optional[UUID] = None,
) -> dict:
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

    matches_created = await run_matching_pass(db, event_id=event_id or batch.event_id)
    await db.commit()
    return {
        "batch_id": str(batch.id),
        "status": batch.status,
        "imported_count": imported_count,
        "matches_created": matches_created,
    }


async def run_matching_pass(db: AsyncSession, *, event_id: Optional[UUID] = None) -> int:
    """
    Layered matching engine:
    - STRONG: Exact normalized UTR + CREDIT + exact amount_paise.
    - POSSIBLE: Exact amount_paise + booking/attempt ref in remarks + compatible time window.
    - AMBIGUOUS: Exact amount_paise matches multiple open attempts OR missing UTR & remarks ref.
    Suggestions never auto-confirm on their own; event CSV auto-settlement explicitly validates uniqueness.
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
    await _backfill_missing_utr_on_unmatched(db, unmatched_txns)

    stmt = (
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
    if event_id is not None:
        stmt = stmt.where(Booking.event_id == event_id)
    open_attempts = list((await db.execute(stmt)).all())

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


async def _backfill_missing_utr_on_unmatched(db: AsyncSession, txns: list[MerchantTransaction]) -> None:
    """Recover UTR & payer metadata from bank remarks on any existing unconsumed transactions that lack normalized_utr."""
    for txn in txns:
        if txn.normalized_utr or not txn.remarks:
            continue
        ext_raw, ext_norm = _extract_utr_from_remarks(txn.remarks, txn.bank_txn_id)
        if not ext_norm:
            continue
        collision = (
            await db.execute(
                select(MerchantTransaction.id).where(
                    MerchantTransaction.normalized_utr == ext_norm,
                    MerchantTransaction.reconciliation_status != "DUPLICATE",
                    MerchantTransaction.id != txn.id,
                )
            )
        ).scalar_one_or_none()
        if not collision:
            txn.utr_raw = txn.utr_raw or ext_raw
            txn.normalized_utr = ext_norm
            if not txn.payer_info:
                txn.payer_info = _extract_payer_from_remarks(txn.remarks)


async def _reconcile_event_txns(
    db: AsyncSession,
    ev: Event,
    txns: list[MerchantTransaction],
    dup_utrs_in_batch: set[str],
    source_label: str,
    actor: User,
) -> tuple[list[dict], list[dict], list[dict]]:
    from app.services import verification_service

    await _backfill_missing_utr_on_unmatched(db, txns)
    await db.flush()

    event_attempts = list(
        (
            await db.execute(
                select(PaymentAttempt, Booking, User)
                .join(Booking, PaymentAttempt.booking_id == Booking.id)
                .join(User, Booking.user_id == User.id)
                .options(selectinload(User.profile))
                .where(
                    Booking.event_id == ev.id,
                    Booking.status.in_(["PENDING_VERIFICATION", "PENDING_PAYMENT", "EXPIRED"]),
                )
            )
        ).all()
    )

    attempts_by_utr: dict[str, list[tuple[PaymentAttempt, Booking, User]]] = {}
    for att, bk, usr in event_attempts:
        u = att.submitted_utr_normalized or att.returned_utr_normalized
        if u:
            attempts_by_utr.setdefault(u, []).append((att, bk, usr))

    auto_confirmed: list[dict] = []
    pending_manual_review: list[dict] = []
    unmatched_credits: list[dict] = []

    for txn in txns:
        if txn.direction != "CREDIT":
            continue
        if txn.reconciliation_status == "APPROVED":
            continue

        utr_norm = txn.normalized_utr
        if not utr_norm:
            unmatched_credits.append(
                {
                    "merchant_transaction_id": str(txn.id),
                    "amount_paise": txn.amount_paise,
                    "utr": None,
                    "reason": "Bank credit row is missing a UTR/RRN reference.",
                }
            )
            continue

        if utr_norm in dup_utrs_in_batch:
            pending_manual_review.append(
                {
                    "booking_id": None,
                    "booking_reference": None,
                    "attempt_id": None,
                    "merchant_transaction_id": str(txn.id),
                    "utr": utr_norm,
                    "amount_paise": txn.amount_paise,
                    "can_confirm_match": False,
                    "reason": "DUPLICATE_UTR_IN_CSV: Multiple CSV rows shared this UTR — held for manual review.",
                }
            )
            continue

        matches = attempts_by_utr.get(utr_norm, [])
        if not matches:
            unmatched_credits.append(
                {
                    "merchant_transaction_id": str(txn.id),
                    "amount_paise": txn.amount_paise,
                    "utr": utr_norm,
                    "reason": "No open booking with this submitted UTR exists for this event.",
                }
            )
            continue

        if len(matches) > 1:
            for att, bk, usr in matches:
                pending_manual_review.append(
                    {
                        "booking_id": str(bk.id),
                        "booking_reference": bk.booking_reference,
                        "attempt_id": str(att.id),
                        "merchant_transaction_id": str(txn.id),
                        "student_name": usr.profile.full_name if usr.profile else usr.email,
                        "utr": utr_norm,
                        "amount_paise": txn.amount_paise,
                        "expected_amount_paise": bk.total_amount_paise,
                        "can_confirm_match": False,
                        "reason": "AMBIGUOUS_DUPLICATE_UTR: Multiple bookings submitted the same UTR.",
                    }
                )
            continue

        att, bk, usr = matches[0]
        global_utr_count = int(
            (
                await db.execute(
                    select(func.count(func.distinct(PaymentAttempt.booking_id))).where(
                        or_(
                            PaymentAttempt.submitted_utr_normalized == utr_norm,
                            PaymentAttempt.returned_utr_normalized == utr_norm,
                        )
                    )
                )
            ).scalar_one()
            or 0
        )

        if att.duplicate_utr_flagged or global_utr_count > 1:
            pending_manual_review.append(
                {
                    "booking_id": str(bk.id),
                    "booking_reference": bk.booking_reference,
                    "attempt_id": str(att.id),
                    "merchant_transaction_id": str(txn.id),
                    "student_name": usr.profile.full_name if usr.profile else usr.email,
                    "utr": utr_norm,
                    "amount_paise": txn.amount_paise,
                    "expected_amount_paise": att.expected_amount_paise,
                    "can_confirm_match": False,
                    "reason": "DUPLICATE_UTR_FLAGGED: UTR appears across multiple bookings.",
                }
            )
            continue

        if bk.status != "PENDING_VERIFICATION":
            pending_manual_review.append(
                {
                    "booking_id": str(bk.id),
                    "booking_reference": bk.booking_reference,
                    "attempt_id": str(att.id),
                    "merchant_transaction_id": str(txn.id),
                    "student_name": usr.profile.full_name if usr.profile else usr.email,
                    "utr": utr_norm,
                    "amount_paise": txn.amount_paise,
                    "expected_amount_paise": att.expected_amount_paise,
                    "can_confirm_match": bk.status in {"PENDING_PAYMENT", "EXPIRED"} and txn.amount_paise == att.expected_amount_paise,
                    "reason": f"BOOKING_STATUS_{bk.status}: Requires manual review before confirmation.",
                }
            )
            continue

        if txn.amount_paise != att.expected_amount_paise:
            pending_manual_review.append(
                {
                    "booking_id": str(bk.id),
                    "booking_reference": bk.booking_reference,
                    "attempt_id": str(att.id),
                    "merchant_transaction_id": str(txn.id),
                    "student_name": usr.profile.full_name if usr.profile else usr.email,
                    "utr": utr_norm,
                    "amount_paise": txn.amount_paise,
                    "expected_amount_paise": att.expected_amount_paise,
                    "can_confirm_match": False,
                    "reason": f"AMOUNT_MISMATCH: Expected {att.expected_amount_paise} paise, bank credited {txn.amount_paise} paise.",
                }
            )
            continue

        # Valid, unique UTR + exact integer-paise amount match -> confirm via atomic payment verification engine
        approved = await verification_service.approve_payment(
            db,
            att.id,
            txn.id,
            source_label,
            actor,
            verification_source_override="EVENT_CSV_AUTO",
        )
        auto_confirmed.append(
            {
                "booking_id": str(bk.id),
                "booking_reference": bk.booking_reference,
                "student_name": usr.profile.full_name if usr.profile else usr.email,
                "student_email": usr.email,
                "utr": utr_norm,
                "amount_paise": txn.amount_paise,
                "tickets_issued": approved.get("tickets_issued", 1),
                "ticket_references": approved.get("ticket_references", []),
            }
        )

    return auto_confirmed, pending_manual_review, unmatched_credits


async def reconcile_existing_transactions_for_event(
    db: AsyncSession,
    *,
    event_id: UUID,
    actor: User,
) -> dict:
    """Re-run matching for an event against unconsumed CREDIT transactions already imported into the database."""
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")

    can_approve = await user_has_permission(db, actor.id, "event:approve", organization_id=ev.organization_id)
    if not can_approve:
        await require_scoped_permission(db, actor.id, "event:edit", organization_id=ev.organization_id, event_id=ev.id)

    unconsumed_txns = list(
        (
            await db.execute(
                select(MerchantTransaction)
                .where(
                    MerchantTransaction.direction == "CREDIT",
                    MerchantTransaction.reconciliation_status.in_(["UNMATCHED", "SUGGESTED"]),
                )
                .order_by(MerchantTransaction.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    auto_confirmed, pending_manual_review, unmatched_credits = await _reconcile_event_txns(
        db,
        ev,
        unconsumed_txns,
        set(),
        "Auto-confirmed against previously imported bank records",
        actor,
    )

    await record_audit_log(
        db,
        action="EVENT_EXISTING_BANK_TXNS_RECONCILED",
        entity_type="event",
        entity_id=str(ev.id),
        actor_user_id=actor.id,
        organization_id=ev.organization_id,
        event_id=ev.id,
        after_json={
            "checked_transactions": len(unconsumed_txns),
            "auto_confirmed_count": len(auto_confirmed),
            "pending_manual_review_count": len(pending_manual_review),
            "unmatched_credits_count": len(unmatched_credits),
        },
    )
    await db.commit()

    return {
        "event_id": str(ev.id),
        "event_title": ev.title,
        "batch_id": "existing-records",
        "filename": "Previously Imported Bank Records",
        "total_rows": len(unconsumed_txns),
        "valid_rows": len(unconsumed_txns),
        "duplicate_rows": 0,
        "invalid_rows": 0,
        "auto_confirmed_count": len(auto_confirmed),
        "pending_manual_review_count": len(pending_manual_review),
        "unmatched_credits_count": len(unmatched_credits),
        "auto_confirmed": auto_confirmed,
        "pending_manual_review": pending_manual_review,
        "unmatched_credits": unmatched_credits,
    }


async def process_event_bank_statement_csv(
    db: AsyncSession,
    *,
    event_id: UUID,
    file_bytes: bytes,
    filename: str,
    column_mapping_json: Optional[str],
    bank_profile: Optional[str],
    actor: User,
) -> dict:
    """
    Event-scoped Bank Statement CSV upload + automatic exact-UTR & exact-amount verification:
    1. Verifies actor has event:edit (org/event scope) or event:approve.
    2. Imports deduplicated transactions via preview_csv_import + confirm_csv_import.
    3. Also recovers any unconsumed earlier CREDIT rows overlapping this statement, and extracts UTRs from remarks.
    4. For valid, unique CREDIT transactions matching a PENDING_VERIFICATION booking's UTR and exact integer-paise
       expected amount, confirms via verification_service.approve_payment (atomic inventory + QR ticket minting).
    5. Leaves unmatched, duplicate, ambiguous, expired, or amount-mismatched cases pending manual review.
    """
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")

    can_approve = await user_has_permission(db, actor.id, "event:approve", organization_id=ev.organization_id)
    if not can_approve:
        await require_scoped_permission(db, actor.id, "event:edit", organization_id=ev.organization_id, event_id=ev.id)

    mapping = CsvColumnMapping(**json.loads(column_mapping_json)) if column_mapping_json else None
    batch = await preview_csv_import(
        db,
        file_bytes=file_bytes,
        filename=filename,
        mapping=mapping,
        bank_profile=bank_profile,
        actor=actor,
        event_id=ev.id,
    )
    await confirm_csv_import(db, batch.id, actor, event_id=ev.id)

    batch_loaded = (
        await db.execute(
            select(BankImportBatch).options(selectinload(BankImportBatch.rows)).where(BankImportBatch.id == batch.id)
        )
    ).scalar_one()

    # Count UTR occurrences across ALL rows in the uploaded CSV (including remark-extracted UTRs)
    in_csv_utr_counts: dict[str, int] = {}
    dup_fps_in_csv: list[str] = []
    for r in batch_loaded.rows:
        u = None
        if r.normalized_json and r.normalized_json.get("normalized_utr"):
            u = str(r.normalized_json["normalized_utr"])
        elif r.raw_row_json:
            for k in ("utr", "rrn", "reference", "reference_number", "utr_number", "ref_no", "cheque no"):
                for raw_k, raw_v in r.raw_row_json.items():
                    if raw_k.strip().lower() == k and raw_v:
                        u = normalize_utr(str(raw_v))
                        if u:
                            break
                if u:
                    break
            if not u:
                for rk in ("description", "remarks", "narration", "particulars", "transaction remarks"):
                    for raw_k, raw_v in r.raw_row_json.items():
                        if raw_k.strip().lower() == rk and raw_v:
                            _, u = _extract_utr_from_remarks(str(raw_v))
                            if u:
                                break
                    if u:
                        break
        if u:
            in_csv_utr_counts[u] = in_csv_utr_counts.get(u, 0) + 1
        if r.validation_status == "DUPLICATE" and r.row_fingerprint:
            dup_fps_in_csv.append(r.row_fingerprint)

    dup_utrs_in_batch = {u for u, cnt in in_csv_utr_counts.items() if cnt > 1}

    batch_txns = list(
        (
            await db.execute(
                select(MerchantTransaction)
                .where(MerchantTransaction.import_batch_id == batch.id)
                .order_by(MerchantTransaction.created_at.asc())
            )
        )
        .scalars()
        .all()
    )

    # Also include unconsumed CREDIT transactions from earlier overlapping exports matching rows in this CSV
    if dup_fps_in_csv or in_csv_utr_counts:
        seen_ids = {t.id for t in batch_txns}
        overlap_conditions = []
        if dup_fps_in_csv:
            overlap_conditions.append(MerchantTransaction.dedup_fingerprint.in_(dup_fps_in_csv))
        if in_csv_utr_counts:
            overlap_conditions.append(MerchantTransaction.normalized_utr.in_(list(in_csv_utr_counts.keys())))
        if overlap_conditions:
            overlap_txns = list(
                (
                    await db.execute(
                        select(MerchantTransaction).where(
                            MerchantTransaction.direction == "CREDIT",
                            MerchantTransaction.reconciliation_status.in_(["UNMATCHED", "SUGGESTED"]),
                            or_(*overlap_conditions),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for ot in overlap_txns:
                if ot.id not in seen_ids:
                    batch_txns.append(ot)
                    seen_ids.add(ot.id)

    auto_confirmed, pending_manual_review, unmatched_credits = await _reconcile_event_txns(
        db,
        ev,
        batch_txns,
        dup_utrs_in_batch,
        f"Auto-confirmed via Event Bank CSV ({batch.filename})",
        actor,
    )

    await record_audit_log(
        db,
        action="EVENT_BANK_CSV_RECONCILED",
        entity_type="event",
        entity_id=str(ev.id),
        actor_user_id=actor.id,
        organization_id=ev.organization_id,
        event_id=ev.id,
        after_json={
            "batch_id": str(batch.id),
            "filename": batch.filename,
            "auto_confirmed_count": len(auto_confirmed),
            "pending_manual_review_count": len(pending_manual_review),
            "unmatched_credits_count": len(unmatched_credits),
        },
    )
    await db.commit()

    return {
        "event_id": str(ev.id),
        "event_title": ev.title,
        "batch_id": str(batch.id),
        "filename": batch.filename,
        "total_rows": batch_loaded.total_rows,
        "valid_rows": batch_loaded.valid_rows,
        "duplicate_rows": batch_loaded.duplicate_rows,
        "invalid_rows": batch_loaded.invalid_rows,
        "auto_confirmed_count": len(auto_confirmed),
        "pending_manual_review_count": len(pending_manual_review),
        "unmatched_credits_count": len(unmatched_credits),
        "auto_confirmed": auto_confirmed,
        "pending_manual_review": pending_manual_review,
        "unmatched_credits": unmatched_credits,
    }
