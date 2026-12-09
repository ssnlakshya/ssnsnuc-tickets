# Phase 4 — Centralized UPI Payment & Bank CSV Reconciliation

## Summary
Implemented the centralized SSN Lakshya merchant UPI payment system, defensive UPI callback/deep-link capture, reservation TTL & expiry worker, Pandas-based bank statement CSV import & layered reconciliation engine (`STRONG`, `POSSIBLE`, `AMBIGUOUS`), Finance verification workbench with concurrency review locks and partial unique anti-double-spend indexes, and manual refund workflows.

## Modules & Files Implemented
- **Database Models & Migration**:
  - `services/api/app/models/payment.py`: `merchant_configurations` (partial unique active config), `payment_attempts`, `payment_callback_events`, `bank_import_batches`, `bank_import_rows`, `merchant_transactions` (partial unique normalized UTR), `payment_reconciliation_records`, `payment_verifications` (partial unique `APPROVED` indexes on both `merchant_transaction_id` and `booking_id`), `refunds`.
  - Alembic migration: `services/api/alembic/versions/866555e09bbb_phase_4_payments_reconciliation.py` (applied to PostgreSQL).
- **Backend Services & APIs (`services/api/app/`)**:
  - `services/merchant_service.py`: Central merchant lookup, production safety gate, password re-authentication (`X-Reauth-Password`) on updates, audit history.
  - `services/payment_service.py`: Paid booking inventory reservation (`available -> reserved`), UPI Intent URI generation (`upi://pay?...` in integer paise), defensive callback handling (UTR present, status-only, no callback, cancel, fail, duplicate, unmatched, late after expiry), retry attempts, reservation expiry release.
  - `services/reconciliation.py`: Dedicated Pandas CSV import preview & confirm, `Decimal` paise parsing, UTR normalization, file/row/UTR deduplication, layered matching engine.
  - `services/verification_service.py`: Finance verification queue, 10-minute concurrency review lock, manual match, explicit Finance approval (only path to `CONFIRMED` + QR minting), rejection, and manual refunds with `refund_utr`.
  - Routes: `api/v1/payments.py` and `api/v1/finance.py`; Celery worker task `workers/tasks.py`.
- **Student Web (`apps/student-web`)**:
  - `src/app/events/[slug]/book/page.tsx`: Paid booking flow -> redirects to centralized UPI checkout.
  - `src/app/bookings/[id]/pay/page.tsx`: Centralized merchant UPI QR, copyable UPI ID, mobile deep-link launcher, `"I've Completed UPI Payment"` submission (no UTR/screenshot required), retry & accurate verification statuses.
- **Admin Portal (`apps/admin-web`)**:
  - `src/app/merchant/page.tsx`: Central Merchant Configuration & version history with password re-auth.
  - `src/app/finance/page.tsx`: Finance KPIs, Bank CSV Upload & Preview, Verification Queue with candidate match reasons, manual transaction selector, Approve/Reject actions, and Refunds processing tab.

## Tests Executed
- `services/api/.venv/Scripts/pytest.exe -v`: **8 passed** (including all 27 payment & CSV reconciliation scenarios in `tests/test_phase4_payments_reconciliation.py`).
- `python -m app.scripts.export_openapi`: Exported updated `packages/shared-types/openapi.json`.

## Git Commit & Push Commands
```powershell
git status
git add -A
git commit -m "feat(phase-4): implement centralized UPI payments, Pandas CSV reconciliation, and Finance dashboard"
git push origin dev-sathiya
```
