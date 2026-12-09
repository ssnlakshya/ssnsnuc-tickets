# Centralized UPI Payment Workflow — SSN SNUC Tickets

## 1. Core Policy
- **No Automated Gateway in v1**: All paid events across SSN, SNUC, clubs, and Instincts collect funds into **one centralized official SSN Lakshya merchant UPI account**.
- **No Club-Level Merchant Accounts**: Clubs cannot configure UPI IDs, payment QRs, or bank accounts. Club reports reflect accounting attribution only.
- **Frictionless Student Flow**: Students are **not** required to manually type UTRs or upload screenshots in the standard flow.
- **Callback Realism**: UPI Intent / deep-link callback payloads vary drastically across GPay, PhonePe, Paytm, BHIM, iOS, and Android. Many apps omit `txnRef`/`ApprovalRefNo` (UTR/RRN) or return no callback on iOS/web. Therefore, **callbacks are strictly advisory; Finance approval against actual bank statement CSV credits is mandatory**.

---

## 2. State Machines

### Booking Status (`bookings.status`)
```text
PENDING_PAYMENT ──(student returns / submits payment)──▶ PENDING_VERIFICATION ──(Finance approves)──▶ CONFIRMED
       │                                                          │
       ├──(15m TTL expires)──▶ EXPIRED                            ├──(Finance rejects)──▶ REJECTED
       └──(student cancels)──▶ CANCELLED                          └──(Refund requested)──▶ REFUND_PENDING ──▶ REFUNDED
```

### Payment Attempt Status (`payment_attempts.status`)
```text
INITIATED ──▶ AWAITING_UPI_RESPONSE ──▶ AWAITING_RECONCILIATION ──▶ MATCH_SUGGESTED ──▶ UNDER_REVIEW ──▶ APPROVED
                                                │                                            │
                                                ├──(UPI app returned FAILURE)──▶ FAILED       ├──▶ REJECTED / RESUBMISSION_REQUIRED
                                                ├──(UPI app returned CANCEL)──▶ CANCELLED     └──▶ REFUND_PENDING ──▶ REFUNDED
                                                └──(Booking expired before pay)──▶ EXPIRED / UNMATCHED
```

---

## 3. End-to-End Paid Booking Sequence

1. **Checkout Initiation**: Student selects tickets; FastAPI acquires `FOR UPDATE` lock on `ticket_inventory`, moves `available_count -> reserved_count`, calculates exact `total_amount_paise`, snapshots active `merchant_configurations`, creates `bookings(PENDING_PAYMENT, expires_at=+15m)` and `payment_attempts(INITIATED)`, and builds a standard UPI Intent URI:
   `upi://pay?pa=<merchant_upi>&pn=<merchant_name>&tr=<attempt_ref>&tn=<booking_ref>&am=<exact_rupees>&cu=INR`
2. **UPI App Launch**:
   - **Mobile**: Opens installed UPI app via `Linking.openURL(upiIntentUri)` and listens for deep-link return / AppState foreground return.
   - **Student Web**: On mobile browsers offers deep-link launch; on desktop displays the centralized merchant QR code, UPI ID copy button, booking reference, and "I've completed payment" submission action.
3. **Callback / Return Handling**:
   - Client sends whatever response fields were received (if any) to `POST /api/v1/payments/attempts/{attempt_id}/callback` (or `/submit` when no callback is supported on desktop/iOS).
   - Backend hashes payload for idempotency, stores raw payload in `payment_callback_events`, normalizes UTR/RRN if present, and transitions booking to `PENDING_VERIFICATION` (`reserved_count -> pending_verification_count`) so inventory is **held safely** while awaiting Finance verification.
   - If the UPI app explicitly reports `FAILURE` or `CANCELLED`, the attempt updates accordingly while preserving reservation until TTL or user retry/cancellation.
   - **Student UI Messaging**: Shows `"Payment submitted — Awaiting bank reconciliation"` (never `"Payment successful"` prior to Finance approval).
4. **Bank Statement CSV Reconciliation**:
   - Finance uploads the official merchant bank statement CSV.
   - Reconciliation engine matches `CREDIT` rows against awaiting `payment_attempts` (see `CSV_RECONCILIATION.md`).
5. **Finance Approval & Ticket Issuance**:
   - Finance inspects candidate transaction, booking, and any callback data, then clicks **Approve**.
   - Backend validates amount equality, `CREDIT` direction, and uniqueness constraints, records `payment_verifications(APPROVED)`, transitions booking to `CONFIRMED` (`pending_verification_count -> confirmed_count`), idempotently generates opaque QR `tickets`, and queues email + in-app notifications.

---

## 4. Edge Cases Handled
- **Duplicate Callbacks**: Deduplicated via `idempotency_hash` on `payment_callback_events`.
- **Missing UTR/RRN**: Attempt enters `AWAITING_RECONCILIATION` cleanly; matched via amount + timestamp window + remark reference or manual Finance lookup.
- **Late Payment After Expiry**: Callback or bank credit arriving after `EXPIRED` is flagged `LATE_AFTER_EXPIRY` / `UNMATCHED`. Finance reviews whether inventory is still available for controlled reinstatement or marks it for manual refund.
- **Multiple Attempts Per Booking**: If an earlier attempt failed/cancelled within the reservation window, student can initiate a retry attempt under the same booking.
