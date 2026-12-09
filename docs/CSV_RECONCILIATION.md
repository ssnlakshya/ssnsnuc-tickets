# Bank Statement CSV Reconciliation — SSN SNUC Tickets

## 1. Design Goals
- Support heterogeneous Indian bank CSV statement formats (HDFC, ICICI, SBI, Axis, Indian Bank, Canara, etc.) via configurable column mapping and bank profiles.
- Keep all CSV parsing, normalization, deduplication, and matching inside `services/api/app/services/reconciliation.py` using Python + Pandas — never inside API route handlers.
- Guarantee **idempotent imports**, **auditability of raw rows**, and **human-in-the-loop Finance approval**.

---

## 2. Two-Step Import Workflow

1. **Upload & Preview (`POST /api/v1/finance/csv-imports/preview`)**:
   - Validates file extension (`.csv`), size (<= 10 MB), UTF-8 / Latin-1 decoding.
   - Reads rows using Pandas (`dtype=str`, `keep_default_na=False`).
   - Auto-detects or applies Finance-supplied `column_mapping` for:
     - `transaction_date` (required)
     - `transaction_timestamp` (optional)
     - `direction` (credit/debit indicator, or separate `credit_amount` / `debit_amount` columns)
     - `amount` (required if single amount column)
     - `utr` / `rrn` / `reference_number` (optional)
     - `description` / `remarks` (optional)
     - `bank_txn_id` (optional)
     - `payer_info` / `beneficiary_info` / `account_identifier` (optional)
   - Normalizes amounts into exact integer paise (stripping commas, `INR`, `₹`, whitespace; using `Decimal` -> `int(round(d * 100))`, never `float`).
   - Normalizes UTR/RRN (`UPPER`, stripped whitespace/special separators).
   - Computes deterministic `dedup_fingerprint` (`SHA-256` of date + amount_paise + direction + normalized_utr_or_remarks + bank_txn_id + row_occurrence_index_within_identical_rows? Wait: to prevent duplicate re-imports of the exact same statement while allowing two legitimate identical-looking same-day transfers if they have distinct bank_txn_id or UTR, fingerprint uses `date|direction|amount_paise|normalized_utr|bank_txn_id|remarks|occurrence_in_batch`).
   - Returns batch preview with `valid_rows`, `invalid_rows` (with exact row errors), and `duplicate_rows` (already present in DB or duplicated file hash).

2. **Confirm Import (`POST /api/v1/finance/csv-imports/{batch_id}/confirm`)**:
   - Persists valid non-duplicate `CREDIT` (and `DEBIT` for completeness/audit) rows into `merchant_transactions`.
   - Automatically triggers the **Candidate Matching Pass** against eligible `payment_attempts`.

---

## 3. Layered Matching Strategy

For each unmatched `CREDIT` transaction in `merchant_transactions`, the reconciliation service evaluates active/late `payment_attempts` with matching exact `expected_amount_paise`:

| Tier | Criteria | Action |
| --- | --- | --- |
| **STRONG** | Exact `normalized_utr` match between `merchant_transaction.normalized_utr` and `payment_attempt.returned_utr_normalized` + exact `amount_paise` + `CREDIT` direction | Creates `payment_reconciliation_records` (`match_tier='STRONG'`, score `0.98`) -> status `MATCH_SUGGESTED`. **Still requires Finance approval!** |
| **POSSIBLE** | Exact `amount_paise` + transaction timestamp within reasonable window of `attempt.created_at` (-5m to +48h) + booking/attempt reference (`SSNSNUC-...` or `ATT-...`) detected in `remarks` | Creates suggestion (`match_tier='POSSIBLE'`, score `0.75-0.88`) with explicit reasons. |
| **AMBIGUOUS** | Exact `amount_paise` matches multiple open attempts, OR UTR & remarks references are both absent | Creates `AMBIGUOUS` candidate links (score `0.35-0.50`) or leaves in `UNMATCHED` queue. **Never auto-suggested as strong; requires manual Finance verification.** |

### Strict Safety Invariants
1. **Amount-only matches never auto-confirm** and are explicitly labeled `AMBIGUOUS`.
2. **A match suggestion never confirms a booking** — only an explicit Finance `POST /api/v1/finance/verifications/{attempt_id}/approve` call does.
3. **Partial Unique DB Index** ensures a `merchant_transaction` can only be approved once across the entire platform.
4. **Re-imports never delete or alter** already `APPROVED` transactions or `payment_verifications`.
