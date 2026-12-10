# Implementation Plan — SSN SNUC Tickets

## Completed Baseline (Phases 0–5)
- **Phase 0**: Architecture, PostgreSQL schema, security, payment workflow, CSV reconciliation specs.
- **Phase 1–4**: FastAPI core, Argon2id + rotating refresh tokens, scoped RBAC, organizations, event lifecycle, atomic free ticketing (`SELECT ... FOR UPDATE`), opaque QR + ReportLab PDFs, centralized SSN Lakshya merchant UPI, Pandas CSV reconciliation, and Finance verification workbench.
- **Phase 4.1–5**: 4-role RBAC consolidation (`SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT`), Club Member + event-specific `EventStaffAssignment`, Google OAuth PKCE, transactional email outbox (`notifications` + `notification_deliveries`), and mobile-first browser QR check-in (`/operations`).

---

## Revised Architecture & Auth Milestones (Executed)

### Milestone 1 — Unified Frontend Consolidation (`apps/web`)
- Retain `apps/student-web` consumer foundation, migrate all `apps/admin-web` features, and consolidate into **one unified Next.js application** (`apps/web`, port `3000`).
- Remove redundant `apps/student-web` and `apps/admin-web` workspaces and update root `package.json`.
- Separate visual workspaces using role-scoped nested layouts (`/`, `/operations/*`, `/admin/*`, `/super-admin/*`).

### Milestone 2 — Unified Auth, Sessions & Provisioning
- Unified `/login` supporting email or username, password, Google Sign-In, forgot password, and role-based post-login redirects (plus mandatory first-login `/change-password` when `must_change_password=True`).
- HttpOnly `SameSite=Lax` auth cookies + double-submit `X-CSRF-Token` protection + Bearer compatibility; enriched `/auth/me` with `memberships` and `workspaces`.
- Secure CLI Super Admin provisioning (`app.scripts.provision_super_admin`) and Super Admin Club + Club Admin provisioning APIs/UI (`/super-admin/clubs`).

### Milestone 3 — Gmail SMTP & Pre-Account OTP Registration
- Configure Gmail SMTP (`smtp.gmail.com:587`, `STARTTLS`) in backend `.env`, add retry/timeout/sanitized error handling + `verify_smtp` dev script.
- Implement pre-account 3-step student registration (`/auth/register/request-otp`, `/verify-otp`, `/complete`, `/resend-otp`) backed by keyed `HMAC-SHA256` `email_verification_challenges` and single-use `registration_authorizations` (zero `users` rows before verification + completion).
- Distinguish `is_email_verified` from `is_institutionally_verified`.

### Milestone 4 — Club Member Email Automation & Workspace Switching
- Branded HTML + plain-text templates for OTP verification, Club Member assignment, invitations, event staff assignment/revocation, and Club Admin provisioning/reset.
- Profile dropdown and `/operations` workspace switching with one-click return to Student Experience (`/`).

### Refinement, District UI/UX & Manual UPI Payment Verification Cycle
- Extended `@ssnsnuc/design-tokens` (`typography`, `fontWeights`, `shadows`, `componentSizes`, `breakpoints`, `motion`, `zIndex`, `statusStyles`) and integrated `Plus Jakarta Sans` + `JetBrains Mono` via `next/font/google`.
- Built shared UI primitives (`ToastProvider`, `StatusBadge`, `Skeletons`, `FeaturedCarousel`), password toggles on `/login` + `/register`, conditional Google OAuth button rendering via `/api/v1/auth/providers`, and 5-tab `/tickets` filtering.
- Added Alembic migration `c4d9a21f6e3b_manual_upi_verification_fields` extending `payment_attempts`, `merchant_transactions` (`source` `CSV`/`MANUAL`, nullable `import_batch_id`), and `payment_verifications`.
- Implemented `/api/v1/bookings/{id}/payments/submit-utr`, `/status`, `/history`, strict QR/PDF ticket activation guards in `/passes/*`, and `/api/v1/super-admin/payments*` (paginated search/filters, manual verification without CSV, `ON_HOLD`/correction workflow, batch approve).
- Documented system guides inside `readme/`.

---

## Remaining Work
- **Phase 6 — Instincts & Festival Management**: Festival pass scopes (`SINGLE_EVENT`, `DAY_PASS`, `MULTI_DAY_PASS`, `COMBO_PASS`), festival schedule/analytics UI & tests.
- **Phase 7 — Final Browser QA & Production Hardening**: Live interactive Chromium E2E across all 7 journeys (once browser automation quota is available), external Google OAuth verification with real client credentials, and load/rate-limit verification.
