# Implementation Progress — SSN SNUC Tickets

## Status Overview
- **Phase 0 (Architecture, Schema & Planning):** Completed
- **Phase 1 (Foundation — Monorepo, Docker, FastAPI, Auth, RBAC):** Completed
- **Phase 2 (Event Ecosystem):** Completed
- **Phase 3 (Free Ticketing):** Completed
- **Phase 4 (Centralized UPI Payment & CSV Reconciliation):** Completed
- **Phase 5 (Event Operations & QR Check-in):** Completed
- **Critical Revision (Unified Website `apps/web`, Gmail SMTP OTP, 4-Role Provisioning & Cookie/CSRF Sessions):** Completed (automated backend + build + SMTP verified; live browser E2E pending quota/Docker)
- **Phase 6 (Instincts & Festival Management):** Pending
- **Phase 7 (Production Readiness & Final Browser Verification):** Pending

---

## Phase 0 — Architecture & Planning
- **Implemented**: Authored architecture, database schema, implementation plan, security, payment workflow, CSV reconciliation, API documentation, deployment, testing, and agent guidelines.

## Phase 1 — Foundation
- **Implemented**: Monorepo workspaces, Docker Compose, FastAPI auth + Argon2id + rotating refresh tokens + scoped RBAC + audit logs.

## Phase 2 — Event Ecosystem
- **Implemented**: Organizations & club isolation, Festivals & Days, Events & Ticket Inventory invariants, magic-byte image uploads, Explore/Search/Event Detail/Saved/Clubs UIs.

## Phase 3 — Free Ticketing
- **Implemented**: Row-locked + atomic conditional inventory booking engine, opaque SHA-256 + sealed QR tokens, ReportLab PDF passes, My Tickets & cancellation.

## Phase 4 — Centralized UPI Payment & CSV Reconciliation
- **Implemented**: Centralized SSN Lakshya merchant configuration, UPI Intent URI, defensive callback handling, reservation expiry, Pandas CSV preview/confirm, Finance review locks, approvals/rejections, and refunds.

## Phase 5 — Event Operations & QR Check-In
- **Implemented**: Atomic check-in validation (`SELECT ... FOR UPDATE` + `uq_active_checkin_slot`), `/api/v1/operations/*`, audited check-in reversal, CSV export, and browser QR scanner (`html5-qrcode`).

## Critical Architectural Revision — Unified Website, Gmail SMTP OTP & Provisioning
- **Unified Frontend Consolidation (`apps/web`)**:
  - Consolidated `apps/student-web` and `apps/admin-web` into a single Next.js App Router application (`apps/web`, port `3000`) and removed both redundant frontend workspaces and `concurrently` dual-server setup.
  - Implemented role-scoped layouts via `SiteShell` and `WorkspaceShell`: Public/Student (`/`), Club Member Operations (`/operations`, `/operations/events/[id]`, `/operations/events/[id]/scan`, `/operations/activity`), Club Admin (`/admin`, `/admin/club`, `/admin/events`, `/admin/members`, `/admin/reports`), and Super Admin (`/super-admin`, `/super-admin/clubs`, `/super-admin/users`, `/super-admin/events`, `/super-admin/reconciliation`, `/super-admin/merchant`, `/super-admin/festivals`, `/super-admin/audit-logs`, `/super-admin/settings`).
  - Replaced `localStorage` token storage with HttpOnly session cookies (`credentials: "include"`) and automatic `X-CSRF-Token` double-submit header (`packages/api-client`, `apps/web/src/lib/api.ts`, `apps/web/src/components/providers.tsx`).
- **SMTP Configuration & Email Automation (`services/api/app/services/email_service.py`, `email_templates.py`, `app/scripts/verify_smtp.py`)**:
  - Configured Gmail SMTP (`smtp.gmail.com:587`, `STARTTLS`) in `.env` (without exposing credentials in docs or logs) with timeouts, controlled retries, error sanitization, and `send_priority_email_async` for immediate OTP dispatch.
  - Updated branded HTML + plain-text templates for 6-digit OTP verification and Club Member assignment notifications, plus event staff assignment/revocation and Club Admin provisioning/reset notifications.
- **Database Migration & Auth/Provisioning (`alembic/versions/8b1e03f7732f_revised_auth_challenges_and_provisioning.py`)**:
  - Added `users.username`, `users.is_institutionally_verified`, `users.must_change_password`, `email_verification_challenges` (keyed `HMAC-SHA256` OTPs, IP + email hourly rate limiting), and `registration_authorizations` (single-use registration token).
  - Implemented 3-step student registration (`/auth/register/request-otp`, `/register/verify-otp`, `/register/complete`, `/register/resend-otp`) ensuring no user record is created before OTP verification + completion.
  - Updated `/auth/login` (email or username), `/auth/change-password`, enriched `/auth/me` (`memberships`, `workspaces`), `app.scripts.provision_super_admin`, and `/api/v1/super-admin/clubs*` provisioning endpoints.
  - Regenerated `packages/shared-types/openapi.json` and updated `packages/shared-types/src/index.ts`.
- **Tests & Verification Executed**:
  - `services/api/.venv/Scripts/python.exe -m app.scripts.verify_smtp --to <configured-test-recipient>`: **Passed** (live email delivered via `smtp.gmail.com:587`).
  - `services/api/.venv/Scripts/alembic.exe upgrade head`: **Passed** (`3deb252bd6f0 -> 8b1e03f7732f`).
  - `services/api/.venv/Scripts/pytest.exe -v`: **14 passed, 0 failed** (covers Phases 1–5, Milestones 1–2, and `test_revised_auth_provisioning.py`).
  - `npm run typecheck`: **4/4 workspaces passed** (`@ssnsnuc/web`, `@ssnsnuc/api-client`, `@ssnsnuc/design-tokens`, `@ssnsnuc/shared-types`).
  - `npm run build:web`: **Passed** (`@ssnsnuc/web` production build compiled 40+ routes cleanly).
  - Live SSR route check against `next dev`: **30/30 routes returned HTTP 200** during route verification.
- **Known Limitations / Remaining Verification**:
  - Interactive Chromium browser automation (`browser` subagent) failed to start due to `RESOURCE_EXHAUSTED (429)` quota; live PostgreSQL API portion of `verify_live_stack.py` could not complete after the host server restart stopped Docker Desktop.
  - Google OAuth live external redirect was not verified against Google servers (no `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` configured in `.env`).
  - `npm run lint` in `apps/web` requires ESLint configuration/devDependency setup (Next.js production `next build` performs type & lint validation).
