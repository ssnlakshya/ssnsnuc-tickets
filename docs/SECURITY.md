# Security Architecture & Threat Mitigations — SSN SNUC Tickets

## 1. Authentication & Session Security
- **Password Hashing**: Argon2id via `argon2-cffi` with strong memory/time parameters.
- **JWT Access Tokens**: Short-lived (15 minutes default) signed tokens carrying `sub`, `jti`, `iat`, `exp`, and session ID. Permissions are resolved/checked against live user suspension and scoped role assignments on the backend.
- **Refresh Token Rotation**: Opaque 256-bit random tokens hashed with SHA-256 before persistence in `refresh_tokens`. Every refresh rotates the token within a `family_id`. Reuse of an already-rotated token triggers immediate revocation of the entire token family (theft detection).
- **Email Verification & Password Reset**: 6-digit OTP stored as a salted SHA-256 hash in `email_verification_codes`, 10-minute TTL, max 5 failed attempts before invalidation.
- **Session Revocation**: Supports single-session logout and "Logout from all devices" (`revoked_at` across all user refresh families).

## 2. Authorization & Organization Isolation
- Public registration strictly assigns `STUDENT` role only. Privileged roles (`CLUB_ADMIN`, `EVENT_COORDINATOR`, `CHECKIN_VOLUNTEER`, `FINANCE_TEAM`, `LAKSHYA_TECH`, `FESTIVAL_ADMIN`, `SUPER_ADMIN`) can only be granted by authorized administrators and are recorded in `audit_logs`.
- Every protected FastAPI route uses declarative RBAC dependencies validating:
  1. Account is active, email-verified (where required), and not suspended.
  2. User holds the required permission in the global scope OR matching `organization_id` / `event_id` / `festival_id` scope.
- Club admins and coordinators are strictly isolated to organizations/events they are assigned to.

## 3. Financial & Payment Fraud Prevention
- **Centralized Merchant Lock**: Only `SUPER_ADMIN` (with explicit password re-authentication via `X-Reauth-Password` / reauth challenge) can update `merchant_configurations`. Clubs cannot set UPI IDs or payment QRs.
- **Untrusted Callbacks**: Client-submitted UPI deep-link callbacks are recorded in `payment_callback_events` for audit/matching hints only. No client callback, client status string, or CSV suggestion can confirm a paid booking.
- **Database-Level Anti-Double-Spend**:
  - Partial unique index prevents one `merchant_transaction_id` from ever backing more than one `APPROVED` row in `payment_verifications`.
  - Partial unique index prevents one `booking_id` from ever receiving more than one `APPROVED` verification.
  - Normalized UTR uniqueness on `merchant_transactions` rejects duplicate UTR uploads across CSV batches.
- **Concurrency Review Lock**: Finance officers acquire a timed review lock (`review_locked_by`, `review_lock_expires_at`) inside `FOR UPDATE` transactions so two reviewers cannot simultaneously decide on the same payment.

## 4. QR Ticket & Check-In Security
- QR codes contain only an opaque URL-safe cryptographic token (`secrets.token_urlsafe(32)`), never PII, booking amounts, or sequential IDs.
- Only SHA-256 hashes (`qr_token_hash`) are stored in `tickets`.
- Tickets are minted **only** when a booking reaches `CONFIRMED`.

## 5. Input, File Upload & Infrastructure Security
- **SQL Injection**: Parameterized SQLAlchemy 2.0 ORM queries only; zero raw string SQL interpolation.
- **CSV Formula Injection**: Exported CSVs sanitize leading `=`, `+`, `-`, `@`, `\t`, `\r` characters. Uploaded CSVs are parsed safely with Pandas (`dtype=str` during raw ingestion) with strict file size/row limits.
- **File Uploads**: Validated by content size (max 5 MB posters, 10 MB CSVs), extension allowlist, and magic-byte inspection before writing to MinIO/S3. Exceptional payment evidence (if ever uploaded) is stored in a private bucket/prefix accessible only via Finance-authorized signed URLs.
- **CORS & Headers**: Strict origin allowlists via environment config; rate limiting on login, OTP, booking creation, and callback endpoints.
- **Secrets Management**: `.env` excluded from git; `.env.example` contains only safe non-secret placeholders; development merchant UPI ID is explicitly tagged `ENVIRONMENT=DEVELOPMENT` and blocked in production mode unless verified.
