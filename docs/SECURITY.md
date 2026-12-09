# Security Architecture & Threat Mitigations — SSN SNUC Tickets

## 1. Authentication & Session Security
- **Password Hashing**: Argon2id via `argon2-cffi` (`time_cost=3`, `memory_cost=65536`, `parallelism=4`).
- **Unified Sessions (HttpOnly Cookies + CSRF + Bearer)**:
  - Access tokens (`15m` default) and refresh tokens (`14d` default) are issued as `HttpOnly`, `SameSite=Lax` cookies (`Secure=true` in production) for browser clients, alongside Bearer token support for API clients.
  - Cookie-authenticated state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) enforce double-submit CSRF validation (`X-CSRF-Token` header matching the `ssnsnuc_csrf_token` cookie).
  - Rotating refresh tokens are stored hashed (`SHA-256`) in `refresh_tokens` with `family_id` theft detection: reusing a rotated token revokes the entire session family.
- **Pre-Account Gmail OTP Verification**:
  - Public registration runs across 3 backend-controlled steps: `/auth/register/request-otp` -> `/auth/register/verify-otp` -> `/auth/register/complete`.
  - No `users` record is created until OTP verification succeeds and `register/complete` atomically consumes a single-use `registration_authorizations` token inside a `SELECT ... FOR UPDATE` transaction.
  - OTPs are generated with `secrets.randbelow` (preserving leading zeroes), stored strictly as keyed `HMAC-SHA256` digests in `email_verification_challenges` (never plaintext), capped at `OTP_MAX_ATTEMPTS=5`, rate-limited per email and IP, and expire in `OTP_EXPIRY_SECONDS=300`.
  - Gmail OTP verification sets `is_email_verified=True` while leaving `is_institutionally_verified=False` unless the domain matches an active `InstitutionalEmailDomain`.

## 2. Four-Role Authorization & Account Provisioning
- **Exactly Four Business Roles**: `SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT`.
- **Public Registration Lock**: Public registration (`/auth/register/complete` and Google OAuth new users) strictly assigns `STUDENT` only.
- **Super Admin Provisioning**: Predefined via `app.scripts.provision_super_admin` without hardcoded source passwords.
- **Club Admin Provisioning**: Created exclusively by `SUPER_ADMIN` under `/super-admin/clubs`, supporting official club emails or usernames, temporary passwords with mandatory first-login password change (`must_change_password=True`), and instant session revocation on credential reset or deactivation.
- **Club Member & Event-Specific Scanning**:
  - Club Heads add registered students by Gmail without ever knowing or resetting the student's password.
  - `CLUB_MEMBER` permissions are scoped to `organization_id`, and QR scanning requires an active per-event `EventStaffAssignment`. Revoking membership or event staff assignment rejects subsequent check-ins immediately while keeping the student's personal account and passes intact.
- **Google OAuth Safeguards**: Validates `iss`, `aud`, `exp`, `email_verified`, signed JWT `state`, and PKCE (`S256`). Privileged accounts (`ADMIN`, `CLUB_MEMBER`, `SUPER_ADMIN`) are never auto-linked by email match alone and require explicit password confirmation (`/auth/google/link`).

## 3. Financial, Check-In & Secret Security
- **Centralized Merchant Lock**: Only `SUPER_ADMIN` with `X-Reauth-Password` can modify `merchant_configurations`. Client UPI callbacks never confirm paid bookings; only explicit Finance verification backed by a `CREDIT` `merchant_transaction` mints paid QR tickets.
- **Opaque QR & Atomic Check-In**: QR payloads carry cryptographic opaque tokens (hashed with SHA-256 in DB); concurrent scans are serialized with `SELECT ... FOR UPDATE` and partial unique index `uq_active_checkin_slot`.
- **SMTP Credential Protection**: Credentials live exclusively in backend `.env` (gitignored), are never passed to `NEXT_PUBLIC_*`, are sanitized from error messages, and are never printed in logs or API responses.
