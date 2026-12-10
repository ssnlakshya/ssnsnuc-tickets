# Execution Tasks & Audit Tracker — SSN SNUC Tickets

## Completed Milestones
- [x] **Phases 0–4**: Architecture, schema, auth/RBAC, event ecosystem, atomic free ticketing, centralized UPI payments, Pandas CSV reconciliation, and Finance workbench.
- [x] **Phase 4.1–5**: 4-role RBAC (`SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT`), Club Member & event staff management, Google OAuth PKCE, transactional outbox, and mobile-first browser QR scanner.
- [x] **Critical Revision M1 — Unified Frontend Consolidation (`apps/web`)**: Merged `apps/student-web` and `apps/admin-web` into single `apps/web` (`:3000`) with role-scoped `/`, `/operations/*`, `/admin/*`, and `/super-admin/*` layouts; removed redundant `apps/student-web` and `apps/admin-web`.
- [x] **Critical Revision M2 — Unified Auth, Sessions & Provisioning**: Unified email/username `/login`, HttpOnly cookies + CSRF double-submit protection, enriched `/auth/me` (`memberships`, `workspaces`), `provision_super_admin` CLI, Super Admin Club & Club Admin provisioning (`/super-admin/clubs`), and forced first-login `/change-password`.
- [x] **Critical Revision M3 — Gmail SMTP & Pre-Account OTP Registration**: Configured Gmail SMTP (`smtp.gmail.com:587`, `STARTTLS`) in `.env`, added `verify_smtp` CLI, implemented 3-step `/auth/register/request-otp` -> `/verify-otp` -> `/complete` with keyed HMAC-SHA256 `email_verification_challenges` and single-use `registration_authorizations`.
- [x] **Critical Revision M4 — Email Automation & Workspace Switching**: Branded HTML/plain-text OTP and Club Member assignment templates, event staff notifications, Profile menu & `/operations` workspace switching.
- [x] **UI/UX Refinement, Application Stabilization & Manual UPI Payment Verification**: Extended `@ssnsnuc/design-tokens`, `next/font/google` typography, shared toast/badge/skeleton/carousel UI primitives, ESLint setup, `/bookings/[id]/pay` mandatory UTR + confirmation + controlled polling, strict `/passes/*` ticket/QR/PDF guards, Alembic `c4d9a21f6e3b` migration, `/api/v1/super-admin/payments*` manual approval (CSV & non-CSV), hold/correction, batch approve, `test_manual_upi_verification.py`, and `readme/*.md` documentation.

## Remaining / External Verification Dependencies
- [ ] **Phase 6**: Instincts & Festival Management (multi-day festival pass scopes & analytics).
- [ ] **Phase 7 / Browser QA**: Interactive Chromium browser E2E verification across all 7 journeys (blocked in this environment by browser subagent `429 RESOURCE_EXHAUSTED` quota) and live external Google OAuth verification (requires real `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`).
