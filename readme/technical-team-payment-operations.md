# Technical Team Payment Operations Guide

This guide explains how **Super Admin** Finance officers verify daily UPI collections in **SSN SNUC Tickets** (`/super-admin/payments` and `/super-admin/reconciliation`). Only `SUPER_ADMIN` accounts may verify, approve, hold, or reject centralized payments; `ADMIN` (Club Heads) and `CLUB_MEMBER` users are denied by backend RBAC (`payment:verify`).

---

## 1. Daily Verification Options

### Option A — Approve Using Official Bank CSV Statement
1. Navigate to **Super Admin -> CSV & Refunds** (`Bank CSV Import` tab).
2. Upload the official merchant bank statement CSV and click **Preview CSV** to verify valid, duplicate, and invalid row counts.
3. Click **Confirm Import & Match**. The backend imports unique credits (skipping already-recorded UTRs) and suggests `STRONG` / `POSSIBLE` / `AMBIGUOUS` candidate matches. CSV import never activates tickets on its own.
4. Open **Payment Verification** (`/super-admin/payments`). Review matched rows or select multiple strongly matched bookings for **Batch Approve** with the confirmation modal.

### Option B — Manual Bank Verification Without CSV Upload
1. Open **Payment Verification** (`/super-admin/payments`), search by booking reference or UTR, and click **Review** on a pending submission.
2. Check your official merchant bank statement or UPI business dashboard directly for an incoming **CREDIT** matching:
   - Exact **UTR / UPI Reference ID**
   - Exact **Payable Amount (INR)**
   - Correct **SSN Lakshya** merchant account
   - No duplicate usage across multiple bookings (check the drawer's red **Duplicate UTR Warning** banner)
3. Under **Option B — Manual Bank Verification**, enter the confirmed Bank UTR, exact received INR amount, evidence reference (e.g., statement page/row ID), and check **"I confirm this credit transaction matches official SSN Lakshya bank records."**
4. Click **Verify Bank Credit & Activate Ticket**. The backend records an authoritative `MANUAL` `MerchantTransaction`, confirms the booking, mints QR passes once, and queues `"Payment verified — Your ticket is ready!"`.

---

## 2. Handling Exceptions (`On Hold`, `Reject`, `Late Payment`, `Refunds`)

- **On Hold / Correction Needed**: When a bank statement is delayed or a student made a typo in their UTR, use **Place On Hold** (keep `Allow student to submit corrected UTR` checked if they should correct the reference). Seats stay safely reserved without double-paying.
- **Reject Submission**: Select a structured reason (e.g., *Transaction not found*, *Incorrect amount*, *Duplicate transaction*). Keep *allow resubmit* unchecked to release reserved inventory back to the event pool, or checked to give the student another attempt.
- **Late Payments**: Submissions arriving after initial reservation expiry are flagged `Late Pay`. If seats remain available, manual approval allocates inventory safely without overselling; otherwise issue a manual refund via the **Refunds** tab after verifying bank receipt.
