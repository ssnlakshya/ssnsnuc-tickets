# Implementation Plan — SSN SNUC Tickets

## Completed Foundation (Phases 0–4)
- **Phase 0**: Architecture, PostgreSQL schema, security, payment workflow, CSV reconciliation specs.
- **Phase 1**: Monorepo (`services/api`, `apps/student-web`, `apps/admin-web`, `packages/*`), Docker Compose, Argon2id + JWT + rotating refresh tokens, scoped RBAC, audit logging.
- **Phase 2**: Organizations, event lifecycle (`DRAFT -> PENDING_APPROVAL -> PUBLISHED`), discovery/search/filters, image uploads.
- **Phase 3**: Atomic free booking engine (`FOR UPDATE` + conditional `UPDATE`), opaque sealed QR tokens, ReportLab PDF passes, My Tickets.
- **Phase 4**: Centralized SSN Lakshya merchant UPI configuration, defensive callback capture, reservation TTL & expiry, Pandas CSV reconciliation (`STRONG`/`POSSIBLE`/`AMBIGUOUS`), Finance verification locks, approvals, rejections, and manual refunds.

---

## Upgrade & Completion Milestones (Milestones 1–6)

### Milestone 1 — 4-Role RBAC Consolidation & Club Member Management
- Consolidate platform business roles to exactly four: `SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT` via non-destructive Alembic migration.
- Map Finance, Tech, and Festival governance permissions to `SUPER_ADMIN`.
- Implement `event_staff_assignments`, `club_member_invitations` (single-use expiring tokens), and Club Member management endpoints.

### Milestone 2 — Authentication Upgrade & Transactional SMTP Email Outbox
- Enforce 5-minute OTP expiry and 60-second resend cooldown.
- Add Google OAuth 2.0 / OIDC sign-in and secure account linking (without auto-linking privileged roles).
- Implement PostgreSQL-backed transactional email outbox (`notifications`, `notification_deliveries`), retry worker, and escaped HTML/plain-text email templates.

### Milestone 3 — Phase 5 Event Operations & Mobile-Browser QR Check-in
- Implement `/operations` endpoints: assigned events, live attendance stats, atomic QR & manual code check-in validation, scan history, and Admin audited check-in correction.
- Build Club Members management, Operations dashboard, and browser QR scanner (rear camera preference, torch, continuous scan with cooldown, manual code fallback).

### Milestone 4 — District.in-Inspired UI/UX Redesign & Workspace Switching
- Align `packages/design-tokens`, `apps/student-web`, and `apps/admin-web` to the District.in-inspired light-first visual identity (tall 3:4 portrait event cards, pill search header, category underline tabs, dark charcoal footer, responsive sticky CTAs, and role-aware workspace switching).

### Milestone 5 — Phase 6 Instincts & Festival Management
- Extend festival APIs and UIs for Instincts landing page, multi-day schedules, pass entitlements (day passes, multi-day passes, single-event passes), and festival analytics.

### Milestone 6 — Phase 7 Production Readiness & Verification
- Rate limiting, correlation IDs, full Pytest suite, load/concurrency measurement, live browser verification at `360px` / `390px` / `768px` / `1024px` / `1440px`, and complete `readme/` + `PROGRESS.md` updates.
