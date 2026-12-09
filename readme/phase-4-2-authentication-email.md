# Phase 4.2 — Authentication Upgrade (Google OAuth, OTP Security) & Transactional SMTP Email Outbox

## Status: Verified

## Summary
Upgraded authentication with Google OAuth 2.0 / OIDC sign-in & secure account linking, enforced strict 6-digit OTP expiry/cooldown/attempt policies, and built a PostgreSQL-backed transactional email outbox with escaped HTML/plain-text templates and exponential retry backoff.

## Modules & Files Implemented/Modified
- **Configuration & Models**:
  - `services/api/app/core/config.py` & `.env.example`: Added `SMTP_ENABLED`, `SMTP_USE_SSL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `OTP_EXPIRY_SECONDS=300`, `OTP_RESEND_COOLDOWN_SECONDS=60`, `OTP_MAX_ATTEMPTS=5`.
  - `services/api/app/models/identity.py`: Added `oauth_accounts`.
  - `services/api/app/models/operations.py`: Added `notifications` and `notification_deliveries`.
  - Alembic migration `services/api/alembic/versions/8180a312837b_milestone_2_oauth_notifications_outbox.py`.
- **Services & APIs**:
  - `services/api/app/services/oauth_service.py`: PKCE + signed state JWT, Google ID token claim verification, `STUDENT`-default provisioning, password re-auth required for linking existing privileged accounts.
  - `services/api/app/services/email_templates.py` & `email_service.py`: Escaped HTML/plain-text branded templates and reusable TLS/SSL SMTP sender.
  - `services/api/app/services/notification_service.py`: Idempotent `dedup_key` outbox persistence and `process_email_outbox_batch` retry worker (`workers/tasks.py`).
  - Wired notifications across `auth_service.py`, `booking_service.py`, `payment_service.py`, and `verification_service.py`; added `api/v1/notifications.py`.

## Tests Executed
- `services/api/.venv/Scripts/pytest.exe -v`: **11 passed** (including `tests/test_milestone2_oauth_otp_outbox.py`).
