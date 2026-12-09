# Execution Tasks & Audit Tracker — SSN SNUC Tickets

## Milestone 0 — Existing Implementation Audit
- [x] Inspect repository structure, `PROGRESS.md`, `AGENTS.md`, `git status`, Docker services, and Alembic migrations.
- [x] Verify actual implementation of Phases 0–4 (Phases 0–4 verified passing; Phase 5 & Phase 6 found unimplemented).
- [x] Establish baseline: `pytest` (8/8 passed), `npm run typecheck`, `npm run build:web`.
- [x] Create `TASKS.md` and update `docs/IMPLEMENTATION_PLAN.md`.

## Milestone 1 — 4-Role RBAC & Club Member Management
- [ ] Consolidate business-facing roles to `SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT` via non-destructive Alembic migration.
- [ ] Map centralized Finance, Tech, and Festival governance permissions to `SUPER_ADMIN`.
- [ ] Add `event_staff_assignments` and `club_member_invitations` (single-use expiring hashed tokens).
- [ ] Implement organization member CRUD, invitation acceptance, and event-level staff assignment APIs.
- [ ] Update seed script (`seed_dev.py`) for multi-role accounts (Student + Club Member, multi-club memberships, dual Club Heads).
- [ ] Add comprehensive RBAC & cross-club isolation Pytest suite; verify zero payment/booking regressions.

## Milestone 2 — Authentication Upgrade & SMTP Outbox Email Automation
- [ ] Enforce 5-min OTP expiry, 60-sec resend cooldown, attempt limits, and replay protection.
- [ ] Implement Google OAuth 2.0 / OIDC (`/auth/google`, `/auth/google/callback`) with state/PKCE, verified-email check, and safe account linking.
- [ ] Implement PostgreSQL transactional email outbox (`notifications`, `notification_deliveries`) + retry worker + escaped HTML/plain-text templates.
- [ ] Wire email triggers across auth, club member invites/assignments, free/paid bookings, finance verify/reject, refunds, and event approval/updates.
- [ ] Add auth, OAuth, OTP cooldown, and outbox email Pytest tests.

## Milestone 3 — Phase 5 Event Operations & Browser QR Scanner
- [ ] Implement `/operations` backend APIs: assigned events, live summary, atomic QR & manual check-in (`SELECT ... FOR UPDATE` + uniqueness), check-in log, my scan activity, and Admin audited check-in correction.
- [ ] Build Admin Web Club Members (`/members`), Event Operations & Attendance (`/operations`), and mobile-first browser QR Scanner (`/scanner` using `html5-qrcode` / `BarcodeDetector` + camera selection + torch + manual code fallback + cooldown + audio/vibration).
- [ ] Add Phase 5 check-in concurrency, window, cancellation/refund, and authorization Pytest tests.

## Milestone 4 — District.in-Inspired UI/UX Redesign
- [ ] Inspect `https://www.district.in/` and apply light-first District-inspired tokens across `packages/design-tokens`, `apps/student-web`, and `apps/admin-web`.
- [ ] Redesign Student Web: Header with pill search, category tabs, tall 3:4 portrait event cards, dark charcoal footer, Event Detail, Booking Flow, My Tickets, Profile, and Role-Aware Workspace Switcher.
- [ ] Redesign Admin Web: Cohesive visual identity with role-scoped sidebars for Super Admin, Club Admin, and Club Member.

## Milestone 5 — Phase 6 Instincts & Festival Management
- [ ] Extend festival models/APIs for public Instincts landing page, multi-day schedules, festival passes (`SINGLE_EVENT`, `DAY_PASS`, `MULTI_DAY_PASS`, `COMBO_PASS`), admission rules, and festival attendance/revenue analytics.
- [ ] Build Student Web `/festivals/[slug]` and Admin Web `/festivals` management pages.
- [ ] Add Phase 6 festival & multi-day pass admission Pytest tests.

## Milestone 6 — Phase 7 Production Readiness & Verification
- [ ] Complete security review (rate limiting, correlation IDs, log redaction, CSV injection guards).
- [ ] Run local concurrency/load benchmark and verify fresh + upgrade Alembic migrations.
- [ ] Verify Student Web & Admin Web in live browser across 360px, 390px, 768px, 1024px, and 1440px viewports.
- [ ] Update all documentation (`PROGRESS.md`, `readme/phase-*.md`, `.env.example`, `README.md`, architecture/API/security/testing docs).
