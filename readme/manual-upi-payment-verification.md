# Manual UPI Payment Verification Architecture

## 1. Core Invariants

1. **No Auto-Confirmation**: Neither returning from a UPI app (`upi://pay?...` intent), client UPI callbacks, uploaded screenshots, nor submitting a UTR string ever confirms a paid booking or mints admission QR tickets.
2. **Backend Monetary Authority**: `POST /api/v1/payments/bookings/paid` calculates `total_amount_paise` strictly from server-side `TicketType.price_paise` rows inside PostgreSQL/SQLAlchemy `SELECT ... FOR UPDATE` transactions. Frontend amount parameters are ignored.
3. **Strict Ticket & QR Gating**:
   - `GET /api/v1/passes/my` and `GET /api/v1/passes/{ticket_id}` never unmask `qr_token` unless `booking.status == "CONFIRMED"` and `ticket.status in {"ACTIVE", "USED"}`.
   - `GET /api/v1/passes/{ticket_id}/pdf` returns HTTP `403` (`TICKET_NOT_ACTIVATED`) until the booking is `CONFIRMED`.
   - `/api/v1/operations/events/{id}/check-in` rejects non-confirmed bookings with `PAYMENT_NOT_VERIFIED`.
4. **Delayed Daily Review Protection**: Unpaid reservations expire via `expire_unpaid_reservations` after `UNPAID_RESERVATION_MINUTES` (`15` min default). Once a valid UTR is submitted before expiry, seats transition from `reserved_count` to `pending_verification_count`, protecting inventory across multi-hour or end-of-day bank verification (`VERIFICATION_OVERDUE_HOURS = 24`).

---

## 2. Database Extensions (`c4d9a21f6e3b_manual_upi_verification_fields`)

- **`payment_attempts`**: Added `submitted_utr_raw`, `submitted_utr_normalized` (indexed), `acknowledged_by_student`, `verification_deadline_at`, `hold_reason`, `is_late_payment`, `utr_submission_count`, and `duplicate_utr_flagged`.
- **`merchant_transactions`**: Made `import_batch_id` nullable and added `source` (`CSV` | `MANUAL`), `verification_evidence_ref`, and `created_by` while preserving the partial unique index `uq_merchant_txn_normalized_utr` so manually verified bank UTRs cannot later be re-imported or double-allocated via CSV.
- **`payment_verifications`**: Added `verified_amount_paise` and `verification_source` (`CSV` | `MANUAL_BANK_CHECK`) while preserving partial unique indexes `uq_pv_approved_merchant_txn` and `uq_pv_approved_booking`.

---

## 3. End-to-End API Flow

### Student Endpoints
- `POST /api/v1/payments/bookings/paid` — Creates paid `Booking` (`PENDING_PAYMENT`) + `PaymentAttempt` (`INITIATED`) with backend `upi_intent_uri`.
- `POST /api/v1/bookings/{booking_id}/payments/submit-utr` — Validates UTR string (`6–64` raw / `6–48` alphanumeric normalized, preserving leading zeroes), requires `acknowledged: true`, detects duplicates across other bookings (`duplicate_utr_flagged`) without revealing other students' details, moves inventory to `pending_verification_count` (or logs late payments when expired without overselling), and queues email `"Payment submitted — [Event Name]"`.
- `GET /api/v1/bookings/{booking_id}/payments/status` — Lightweight status endpoint polled gently on `/bookings/{id}/pay` until `terminal: true`.
- `GET /api/v1/bookings/{booking_id}/payments/history` — Returns immutable attempt & reviewer decision timeline.

### Super Admin Payment Verification Endpoints (`/api/v1/super-admin/payments*`)
- `GET /api/v1/super-admin/payments/summary` — KPI summary with `Asia/Kolkata` optional date filters (`pending_verification`, `pending_amount_paise`, `approved_payments`, `on_hold_payments`, `duplicate_utr_alerts`, `overdue_verifications`, `net_confirmed_paise`, `unmatched_merchant_transactions`).
- `GET /api/v1/super-admin/payments` — Paginated, server-side search (`q` over UTR, booking ref, student email/name), status/event/club/date/duplicate/overdue filters, `oldest_pending` or `newest` sort.
- `GET /api/v1/super-admin/payments/{payment_id}` — Detailed review view including duplicate booking references & verification history.
- `POST /api/v1/super-admin/payments/{payment_id}/approve` — Transactional approval supporting CSV `merchant_transaction_id` OR manual verification without CSV (`confirmed_bank_utr`, `confirmed_amount_paise`, `confirm_bank_record_checked: true`, `verification_evidence_ref`). Mints tickets idempotently and queues `"Payment verified — Your ticket is ready!"`.
- `POST /api/v1/super-admin/payments/{payment_id}/hold` — Places submission on hold (`ON_HOLD` or `RESUBMISSION_REQUIRED`) while keeping seats protected.
- `POST /api/v1/super-admin/payments/{payment_id}/reject` — Records reason, optionally returns seats (`allow_resubmission`) or releases inventory (`REJECTED`).
- `POST /api/v1/super-admin/payments/batch-approve` — Server-side revalidation per item returning `approved_count`, `failed_count`, and per-item results.
