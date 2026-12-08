# Implementation Plan — SSN SNUC Tickets

## Phase 1 — Foundation
- Monorepo setup (`apps/student-web`, `apps/admin-web`, `apps/mobile`, `services/api`, `packages/design-tokens`, `packages/shared-types`, `packages/api-client`).
- Docker Compose (PostgreSQL 16, Redis 7, MinIO, Mailpit, FastAPI API, Celery worker, Student Web, Admin Web).
- FastAPI base app, structured logging, health checks (`/health/live`, `/health/ready`), Alembic initial migration, Argon2id + JWT access/refresh rotation, email OTP verification, password reset, institutional email domain policy, scoped RBAC engine, audit logging, and dev seeder.
- Next.js foundations for `student-web` (District-inspired SSN Lakshya theme, light/dark mode, 5-tab responsive navigation) and `admin-web` (role-scoped sidebar & dashboard shell).
- Expo Router mobile app foundation (`apps/mobile`) with SecureStore, TanStack Query, Zustand, and 5-tab navigation.
- **Verification Gate**: Auth & RBAC pytest suite passes; healthchecks pass; web & mobile foundations compile/typecheck cleanly.

## Phase 2 — Event Ecosystem
- Organizations/clubs CRUD, verification, and org-isolation authorization.
- Venues, categories, events CRUD, media upload (MinIO/S3 with strict MIME/size checks), custom registration forms, FAQs, event approval state machine (`DRAFT -> PENDING_APPROVAL -> PUBLISHED -> ...`).
- Public discovery APIs: Explore sections (featured, trending, happening today, this weekend, free, technical, cultural, workshops, competitions, sports, Instincts, clubs), server-side pagination, multi-facet filtering, debounced search.
- Student Web & Mobile Explore, Search, Event Detail pages, and Admin Event Builder + Approval Queue.
- **Verification Gate**: Event lifecycle, org isolation, and search/filter pytest tests pass; UI verified in browser.

## Phase 3 — Free Ticketing
- Ticket categories (`ticket_types`), `ticket_inventory` row-locking & PostgreSQL `CHECK` invariants.
- Atomic free booking engine, duplicate registration prevention, waitlist, cancellation, opaque SHA-256 QR token ticket generation, PDF ticket download (`reportlab` / `weasyprint` or `fpdf2`), `My Tickets` & booking history across Web & Mobile.
- **Verification Gate**: Concurrent free booking & overselling pytest tests pass; end-to-end free registration and QR pass rendering verified in browser.

## Phase 4 — Centralized UPI Payment & Bank CSV Reconciliation
- Central `merchant_configurations` with re-authentication and audit history; booking snapshots.
- Paid booking reservation (15-min configurable TTL), `payment_attempts`, UPI intent URI generator (`upi://pay?...`).
- Defensive `payment_callback_events` capture endpoint & mobile/web return handler (handles UTR present, status-only, missing fields, cancelled, failed, duplicate, malformed, delayed, post-expiry).
- Background reservation expiry & overdue verification alerting.
- Configurable Bank CSV import service (Pandas): preview, column mapping, row validation, duplicate batch/row/UTR detection, `merchant_transactions` normalization.
- Layered Reconciliation Engine: `STRONG` (exact normalized UTR + credit + amount), `POSSIBLE` (amount + time window + booking ref in remarks), `AMBIGUOUS` (multiple same-amount or missing ref).
- Finance Verification Dashboard in `admin-web`: Verification Queue, CSV Upload & Mapping Workbench, Match Suggestions, Unmatched Queue, Review Lock, Manual Match, Approve/Reject with explicit confirmation, Refunds workflow.
- **Verification Gate**: All 27 required payment & reconciliation test scenarios pass in Pytest; Finance CSV upload -> match -> approval -> ticket issuance verified end-to-end.

## Phase 5 — Event Operations & QR Check-in
- Volunteer scoped assignments & checkpoint management.
- Atomic QR validation & check-in API + manual ticket-reference fallback.
- Expo Camera QR scanner inside `apps/mobile` with clear visual states (Valid, Already Used, Invalid, Wrong Event, Wrong Checkpoint, Cancelled/Revoked/Expired).
- Live attendance counters, volunteer activity logs, and authorized attendee/check-in CSV exports.
- **Verification Gate**: Duplicate & concurrent check-in pytest tests pass; scanner flow verified.

## Phase 6 — Instincts & Festival Management
- Generic multi-day `festivals` module powering **Instincts**.
- Festival landing page, multi-day schedule, participating clubs, announcements, festival passes & combo passes, `ticket_entitlements`, multi-checkpoint re-entry rules, duplicate purchase guard, team registrations, and festival analytics dashboard.
- **Verification Gate**: Festival entitlement, team registration, and duplicate purchase pytest tests pass; Instincts landing & pass booking verified.

## Phase 7 — Production Readiness & Verification
- Transactional outbox notifications (in-app, Mailpit/SMTP email, Expo push hooks) with retries & deduplication.
- Role-specific analytics (Super Admin, Club, Festival, Finance) & CSV exports.
- Security audit & rate limiting, automated E2E browser checks, CI/CD GitHub Actions, database backup/restore scripts, and complete operational documentation.
- **Verification Gate**: Full backend pytest suite, frontend builds/typechecks, and live browser verification pass cleanly.
