# SSN SNUC Tickets — Phase 0 to Phase 5 Technical Report, Running & Testing Guide

**Managed by:** SSN Lakshya  
**Repository Branch:** `dev-sathiya`  
**Generated:** 2026-12-09  

---

## 1. Status Overview: Completed vs. Remaining Phases

| Phase / Milestone | Name | Status | Verification Summary |
| :--- | :--- | :--- | :--- |
| **Phase 0** | Architecture, Schema & Planning | **Completed** | Core specs authored in [docs/](../docs) & [AGENTS.md](../AGENTS.md) |
| **Phase 1** | Foundation (Monorepo, Docker, Auth, RBAC, Web Shells) | **Completed** | Verified in `pytest` (`test_phase1_auth_rbac.py`) |
| **Phase 2** | Event Ecosystem (Orgs, Events, Approvals, Discovery) | **Completed** | Verified in `pytest` (`test_phase2_events.py`) |
| **Phase 3** | Free Ticketing (Atomic Bookings, QR, ReportLab PDFs) | **Completed** | Verified in `pytest` (`test_phase3_free_ticketing.py`) |
| **Phase 4** | Centralized UPI Payments & Bank CSV Reconciliation | **Completed** | Verified in `pytest` (`test_phase4_payments_reconciliation.py`) |
| **Phase 4.1 (M1)** | 4-Role RBAC Consolidation & Club Member Management | **Completed** | Verified in `pytest` (`test_milestone1_rbac_members.py`) |
| **Phase 4.2 (M2)** | Google OAuth, OTP Security & SMTP Outbox Automation | **Completed** | Verified in `pytest` (`test_milestone2_oauth_otp_outbox.py`) |
| **Phase 5 (M3)** | Event Operations & Mobile-First Browser QR Scanner | **Completed** | Verified in `pytest` (12/12 total passing) + web builds |
| **Phase 4.3 (M4)** | District.in-Inspired UI/UX Redesign & Workspace Switcher | **Completed** | Verified via `npm run typecheck` (5/5) + `npm run build:web` |
| **Phase 6 (M5)** | **Instincts & Festival Management** | **Pending** | Next phase to implement |
| **Phase 7 (M6)** | **Production Readiness, Security & Final Verification** | **Pending** | Rate limiting, correlation IDs, load test, browser QA & docs sync |

### Latest Observed Test & Build Results
- **Backend (`services/api/.venv/Scripts/pytest.exe -v`)**: **12 passed, 0 failed** (executed after Phase 5 backend edits; covers Phases 1–5 and Milestones 1–2).
- **TypeScript (`npm run typecheck`)**: **5/5 workspaces passed** (`@ssnsnuc/student-web`, `@ssnsnuc/admin-web`, `@ssnsnuc/api-client`, `@ssnsnuc/design-tokens`, `@ssnsnuc/shared-types`).
- **Web Production Builds (`npm run build:web`)**: Both **Student Web** (14 app routes + `/_not-found`) and **Admin Web** (10 app routes + `/_not-found`) built with exit code `0`.

---

## 2. Technology Stack

### Frontend & Monorepo Tooling
- **Workspaces**: npm workspaces (`apps/student-web`, `apps/admin-web`, `packages/*`) orchestrated via `concurrently` `^9.1.2` (`npm run dev`). *(Note: standalone Expo/React Native `apps/mobile` was removed earlier in favor of responsive mobile/tablet/desktop web apps.)*
- **Student Web (`apps/student-web`, port `3000`) & Admin Portal (`apps/admin-web`, port `3001`)**:
  - Next.js `^15.1.3` (App Router), React `^19.0.0`, TypeScript `^5.7.2`, Tailwind CSS `^4.0.0-beta.8`
  - TanStack Query `^5.62.7`, React Hook Form `^7.54.2`, Zod `^3.24.1`, `lucide-react` `^0.468.0`
  - Student QR rendering: `qrcode.react` `^4.2.0`
  - Admin tables, analytics & browser scanner: `@tanstack/react-table` `^8.20.6`, `recharts` `^2.15.0`, `html5-qrcode` `^2.3.9`
- **Shared Packages**:
  - `@ssnsnuc/design-tokens` — District.in-inspired light-first & dark palette, radii, spacing
  - `@ssnsnuc/shared-types` — TypeScript DTO contracts & generated `openapi.json`
  - `@ssnsnuc/api-client` — Typed fetch wrapper with Bearer injection, automatic 401 refresh rotation, and `formatPaiseToInr`

### Backend API (`services/api`, port `8000`)
- **Framework**: FastAPI `0.115.6`, Uvicorn `0.32.1`, Pydantic `2.10.3`, Pydantic Settings `2.6.1`
- **Persistence & Migrations**: SQLAlchemy Async `2.0.36`, AsyncPG `0.30.0`, Psycopg `3.2.3`, Alembic `1.14.0`, `aiosqlite` `0.20.0` (test suite)
- **Authentication & Crypto**: `argon2-cffi` `23.1.0`, `PyJWT` `2.10.1`
- **Data, PDFs & Object Storage**: Pandas `2.2.3`, ReportLab `4.2.5`, `qrcode[pil]` `8.0`, `boto3` `1.35.81`
- **Background Workers & Logging**: Celery `5.4.0`, Redis `5.2.1`, `structlog` `24.4.0`
- **Testing**: `pytest` `8.3.4`, `pytest-asyncio` `0.24.0`, `httpx` `0.28.1`

### Local Infrastructure (`docker-compose.yml`)
- **PostgreSQL**: `postgres:16-alpine` (host port `5433:5432`)
- **Redis**: `redis:7-alpine` (host port `6379`)
- **Object Storage**: `cgr.dev/chainguard/minio:latest` (API `9000`, Console `9001`)
- **SMTP Capture**: `ghcr.io/axllent/mailpit:latest` (SMTP `1025`, Web UI `8025`)

---

## 3. Detailed Technical Report (Phases 0 – 5 + UI Redesign)

### Phase 0 — Architecture, Schema & Planning ([phase-0-architecture-and-planning.md](../readme/phase-0-architecture-and-planning.md))
- Authored core system specifications in `docs/`: `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `IMPLEMENTATION_PLAN.md`, `SECURITY.md`, `PAYMENT_WORKFLOW.md`, `CSV_RECONCILIATION.md`, `API_DOCUMENTATION.md`, `DEPLOYMENT.md`, `TESTING.md`, alongside [AGENTS.md](../AGENTS.md) and [PROGRESS.md](../PROGRESS.md).
- Established platform invariants: integer `*_paise` money representation everywhere, explicit Finance confirmation before paid ticket minting, `SELECT ... FOR UPDATE` inventory locking, and OpenAPI schema synchronization.

### Phase 1 — Foundation ([phase-1-foundation.md](../readme/phase-1-foundation.md))
- **Infrastructure**: Docker Compose stack, `.env.example`, DB backup/restore shell scripts (`infrastructure/scripts/`), OpenAPI exporter (`services/api/app/scripts/export_openapi.py`).
- **Database Models (`services/api/app/models/identity.py`, `operations.py`)**:
  - `users`, `user_profiles`, `roles`, `permissions`, `role_permissions`, `user_role_assignments`, `refresh_tokens`, `email_verification_codes`, `institutional_email_domains`, `audit_logs`, `file_uploads`, `feature_flags`, `system_policies`.
- **Auth & Security Logic (`core/security.py`, `services/auth_service.py`)**:
  - Argon2id password hashing; SHA-256 hashed OTP codes and refresh tokens.
  - Rotating refresh token sessions (`POST /api/v1/auth/refresh`, `/logout`, `/logout-all`).
  - Admin-configurable institutional domain validation (`SSN`, `SNUC`, `EXTERNAL`).

### Phase 2 — Event Ecosystem ([phase-2-event-ecosystem.md](../readme/phase-2-event-ecosystem.md))
- **Models & Migration (`d06d4cc87586_phase_1_2_schema.py`)**:
  - `organization.py`: `organizations`, `organization_members`, `organization_settings`.
  - `festival.py`: `festivals`, `festival_days`, `festival_announcements`.
  - `event.py`: `event_categories`, `venues`, `events`, `event_media`, `event_faqs`, `event_coordinators`, `event_checkpoints`, `event_approval_history`, `event_registration_forms`, `registration_form_fields`, `saved_events`, `ticket_types`, `ticket_inventory`, `ticket_entitlements`.
- **Inventory & Approval Logic (`services/event_service.py`, `organization_service.py`)**:
  - PostgreSQL `CHECK` constraints enforcing non-negative inventory buckets and `(available_count + reserved_count + pending_verification_count + confirmed_count + cancelled_held_count) = total_capacity`.
  - Event approval workflow (`DRAFT → PENDING_APPROVAL → PUBLISHED → REGISTRATION_CLOSED → COMPLETED → ARCHIVED`) with audited approval transitions.
  - Magic-byte verified image upload endpoint (`api/v1/uploads.py`) supporting MinIO/S3 and local static fallback.
- **Web UIs**: Explore discovery feed, debounced multi-facet `/search`, `/events/[slug]`, `/saved`, `/clubs/[slug]`, and Admin `/organizations` + `/events`.

### Phase 3 — Free Ticketing ([phase-3-free-ticketing.md](../readme/phase-3-free-ticketing.md))
- **Models & Migration (`06a9b866b23e_phase_3_ticketing.py` in `ticketing.py`)**:
  - `bookings`, `booking_items`, `booking_attendees`, `tickets`, `ticket_check_ins`, `waitlist_entries`.
- **Core Logic (`services/booking_service.py`, `services/ticket_service.py`)**:
  - **Oversell Guard**: Row-locks `ticket_inventory` in deterministic ascending ID order (`SELECT ... FOR UPDATE`) + conditional `UPDATE ticket_inventory WHERE available_count >= qty`.
  - **Booking Guards**: Unique `(user_id, idempotency_key)`, eligibility enforcement (`SSN_ONLY`, `SNUC_ONLY`, `SSN_SNUC`), duplicate active registration prevention, versioned custom registration form validation, team size & unique team email validation, atomic cancellation release, and waitlist support.
  - **Opaque QR & PDF Passes**: 32-byte cryptographically random opaque tokens stored with SHA-256 `qr_token_hash` and sealed `qr_token_sealed`; zero PII in QR payloads. Rendered as downloadable A5 ReportLab PDF passes (`GET /api/v1/passes/{id}/pdf`).

### Phase 4 — Centralized UPI Payments & Bank CSV Reconciliation ([phase-4-upi-and-csv-reconciliation.md](../readme/phase-4-upi-and-csv-reconciliation.md))
- **Models & Migration (`866555e09bbb_phase_4_payments_reconciliation.py` in `payment.py`)**:
  - `merchant_configurations` (partial unique active config), `payment_attempts`, `payment_callback_events`, `bank_import_batches`, `bank_import_rows`, `merchant_transactions` (partial unique normalized UTR), `payment_reconciliation_records`, `payment_verifications` (partial unique `APPROVED` indexes on both `merchant_transaction_id` and `booking_id`), `refunds`.
- **Payment & CSV Reconciliation Logic**:
  - **Central Merchant (`merchant_service.py`)**: Single centralized SSN Lakshya UPI merchant; edits require `X-Reauth-Password` re-authentication and full audit snapshots.
  - **UPI Intent & Defensive Callbacks (`payment_service.py`)**: Reserves inventory (`available -> reserved`) with configurable 15-minute TTL, builds `upi://pay?...` URIs from integer paise, and logs all callback variants (`UTR_PRESENT`, `STATUS_ONLY`, `NO_CALLBACK`, `CANCELLED`, `FAILED`, duplicates, late post-expiry callbacks). Client callbacks **never** confirm a booking.
  - **Pandas Reconciliation Engine (`reconciliation.py`)**: Two-step CSV `preview → confirm` supporting configurable bank column headers, `Decimal` paise parsing, row/file/UTR deduplication, and 3-tier match classification (`STRONG`, `POSSIBLE`, `AMBIGUOUS`).
  - **Finance Workbench (`verification_service.py`)**: 10-minute concurrency review lock, manual unmatched linking, explicit Finance approval/rejection (the sole trigger that transitions `PENDING_VERIFICATION → CONFIRMED` and mints QR tickets), and manual refund tracking (`refund_utr`).
- **Web UIs**: Student `/bookings/[id]/pay` + Admin `/merchant` & `/finance`.

### Milestone 1 (Phase 4.1) — 4-Role RBAC & Club Member Management ([phase-4-1-rbac-restructuring.md](../readme/phase-4-1-rbac-restructuring.md))
- **Migration (`4cb35648e65b_milestone_1_4role_rbac_and_club_members.py`)**:
  - Consolidated all platform roles in `rbac_constants.py` to exactly **4 official roles**: `SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, and `STUDENT` (non-destructively remapping legacy roles via `LEGACY_ROLE_MAPPING`).
- **Club Member & Scanner Scoping (`organization.py`, `member_service.py`, `rbac_service.py`)**:
  - Added `EventStaffAssignment` and `ClubMemberInvitation` (single-use expiring hashed tokens).
  - Enforces event-level assignment for scanner access (`user_can_scan_event`); supports multi-role Student + Club Member accounts and safe permission revocation without disabling student passes.

### Milestone 2 (Phase 4.2) — Auth Upgrade & Transactional SMTP Outbox ([phase-4-2-authentication-email.md](../readme/phase-4-2-authentication-email.md))
- **Migration (`8180a312837b_milestone_2_oauth_notifications_outbox.py`)**: Added `oauth_accounts`, `notifications`, and `notification_deliveries`.
- **OTP & Google OAuth (`oauth_service.py`, `auth_service.py`)**:
  - Strict 5-minute OTP expiry, 60-second resend cooldown, max 5 verification attempts, and replay invalidation.
  - PKCE (`S256`) + signed state JWT + nonce validation on `/api/v1/auth/google`, `/auth/google/callback`, and `/auth/google/link` (requires password confirmation before linking existing privileged accounts).
- **Transactional Outbox (`notification_service.py`, `email_service.py`, `email_templates.py`, `workers/tasks.py`)**:
  - Idempotent `dedup_key` outbox persistence queued atomically within business transactions, processed asynchronously with backoff retries and TLS/SSL SMTP + escaped HTML/plain-text templates.

### Phase 5 (Milestone 3) — Event Operations & QR Check-In ([phase-5-event-operations.md](../readme/phase-5-event-operations.md))
- **Migration (`3deb252bd6f0_phase_5_event_operations.py` in `ticketing.py`)**:
  - Extended `ticket_check_ins` with `entry_slot`, `is_reversed`, `reversed_by`, `reversed_at`, `reversal_reason`, `idempotency_key`, and partial unique index `uq_active_checkin_slot` on `(ticket_id, event_id, entry_slot) WHERE is_reversed = false`. Added `check_in_attempt_logs`.
- **Admission Engine (`operations_service.py`, `api/v1/operations.py`)**:
  - Atomic `perform_check_in`: enforces `user_can_scan_event`, row-locks `Ticket` (`SELECT ... FOR UPDATE`), validates QR hash / manual ticket code, booking confirmation, cancellation/refund status, event entitlement, 4h check-in window, and concurrent duplicate protection (`uq_active_checkin_slot` + idempotency key).
  - Admin audited check-in reversal (`/check-ins/{id}/reverse`), live stats (`/summary`), scan history (`/check-ins`, `/my-activity`), and CSV export (`/export.csv`).
- **Admin Web Pages**: `/members`, `/operations`, and mobile-first browser `/scanner` (`html5-qrcode` rear-camera preference, camera switch, torch toggle, cooldown, audio/vibration feedback, and manual code entry).

### Milestone 4 (Phase 4.3) — District.in-Inspired UI/UX Redesign ([phase-4-3-ui-redesign.md](../readme/phase-4-3-ui-redesign.md))
- **Light-First Design System (`packages/design-tokens`, `globals.css`)**: Updated to `#F8F7FA` canvas, `#FFFFFF` cards, `#6B3DF0` royal purple accent, `#F3EFFD` lavender tint, `#6B6B4F` editorial metadata ink, and `#1E1E24` dark charcoal multi-column footer (`Footer.tsx`), while keeping Dark Mode toggle support.
- **Student Web Upgrades**:
  - `Navbar.tsx`: Pill search bar, Notifications bell dropdown, and role-aware **Workspace Switcher** (linking multi-role accounts cleanly to Operations / Admin / Super Admin).
  - `EventCard.tsx` & `page.tsx`: Tall 3:4 portrait cards with `#6B3DF0` price/offer bottom band, inline save toggle, and District underline category tabs (`For you`, `Technical`, `Cultural`, `Workshops`, `Competitions`, `Free Entry`).
  - Auth & Passes: Google Sign-In UI + `/auth/google/callback`, `/forgot-password`, `/invitations/accept`, 60s OTP resend timer on `/register`, 4-tab `/tickets` with high-contrast QR enlarge modal, and Notifications center on `/profile`.
- **Admin Web Upgrades**: Light-first `AdminShell.tsx`, live role-scoped Overview (`src/app/page.tsx`), and Super Admin **Users & Roles** console (`src/app/users/page.tsx`).

---

## 4. Remaining Phases (Yet To Be Done)

1. **Phase 6 — Instincts & Festival Management**:
   - Incremental Alembic migration adding `pass_scope` (`SINGLE_EVENT`, `DAY_PASS`, `MULTI_DAY_PASS`, `COMBO_PASS`), `festival_day_id`, and `requires_event_registration` to `ticket_types`.
   - `festival_service.py` & `/api/v1/festivals` (public festival/Instincts showcase, day schedules, pass purchase through Free/UPI flows, duplicate single-event purchase guard when covered by an active pass, Super Admin CRUD & attendance/revenue reporting).
   - Student `/festivals/[slug]` & Admin `/festivals` pages + Pytest festival & multi-event admission tests.
2. **Phase 7 — Production Readiness & Final Verification**:
   - Rate limiting middleware/dependencies on auth, OTP, bookings, and check-in endpoints + `X-Correlation-ID` structured logging + secret-redaction & CSV formula injection audit.
   - Local load/concurrency benchmark with measured latency/throughput, fresh + upgrade Alembic migration checks, and live multi-viewport browser verification (`360px`, `390px`, `768px`, `1024px`, `1440px`).
   - Final synchronization of [PROGRESS.md](../PROGRESS.md), [TASKS.md](../TASKS.md), [README.md](../README.md), and `docs/*`.

---

## 5. Complete Commands to Run & Test Locally

### A. Running the Application Stack (PowerShell, from `D:\ssnsnuctickets`)

#### 1. Start Infrastructure Containers (PostgreSQL on port `5433`, Redis `6379`, MinIO `9000`, Mailpit `1025`/`8025`)
```powershell
docker compose up -d postgres redis minio mailpit
docker compose ps
```

#### 2. Apply Database Migrations & Seed Development Data
```powershell
cd D:\ssnsnuctickets\services\api
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.scripts.seed_dev
```

#### 3. Start the FastAPI Backend (`http://localhost:8000`, Swagger UI at `http://localhost:8000/docs`)
```powershell
cd D:\ssnsnuctickets\services\api
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

#### 4. Optional — Start Celery Worker & Beat (Reservation Expiry + Email Outbox Dispatch)
```powershell
cd D:\ssnsnuctickets\services\api
.\.venv\Scripts\celery.exe -A app.workers.celery_app worker --beat --loglevel=info --pool=solo
```
*(Mailpit captures local dev emails cleanly at `http://localhost:8025` when `SMTP_HOST=localhost`, `SMTP_PORT=1025`, `SMTP_ENABLED=true`.)*

#### 5. Start Both Web Apps Simultaneously (Student Web `:3000` + Admin Portal `:3001`)
```powershell
cd D:\ssnsnuctickets
npm run dev
```
Or run them individually in separate terminals:
```powershell
npm run dev:student   # http://localhost:3000
npm run dev:admin     # http://localhost:3001
```

---

### B. Testing & Verification Commands

#### 1. Backend Full Automated Test Suite (`pytest`)
```powershell
cd D:\ssnsnuctickets\services\api
.\.venv\Scripts\pytest.exe -v
```

#### 2. Run Individual Phase Test Suites
```powershell
cd D:\ssnsnuctickets\services\api
.\.venv\Scripts\pytest.exe tests\test_phase1_auth_rbac.py -v
.\.venv\Scripts\pytest.exe tests\test_phase2_events.py -v
.\.venv\Scripts\pytest.exe tests\test_phase3_free_ticketing.py -v
.\.venv\Scripts\pytest.exe tests\test_phase4_payments_reconciliation.py -v
.\.venv\Scripts\pytest.exe tests\test_milestone1_rbac_members.py -v
.\.venv\Scripts\pytest.exe tests\test_milestone2_oauth_otp_outbox.py -v
.\.venv\Scripts\pytest.exe tests\test_phase5_operations_checkin.py -v
```

#### 3. Sync OpenAPI Schema, TypeScript Check & Production Next.js Builds
```powershell
cd D:\ssnsnuctickets\services\api
.\.venv\Scripts\python.exe -m app.scripts.export_openapi

cd D:\ssnsnuctickets
npm run typecheck
npm run lint
npm run build:web
```

---

### C. Seeded Development Test Accounts (`seed_dev.py`)

| Role Scope | Email | Password | Portal |
| :--- | :--- | :--- | :--- |
| **Super Admin + Student** | `superadmin@ssn.edu.in` | `LakshyaAdmin@2026!` | Both (`:3000` & `:3001`) |
| **Finance Lead (`SUPER_ADMIN`)** | `finance@ssn.edu.in` | `FinanceTeam@2026!` | Admin Finance (`:3001/finance`) |
| **Club Head (`ADMIN`, SSN ACM)** | `clubadmin@ssn.edu.in` | `ClubAdmin@2026!` | Admin Portal (`:3001`) |
| **Club Head (`ADMIN`, SNUC Coding)** | `snucclub@snuchennai.edu.in` | `ClubAdmin@2026!` | Admin Portal (`:3001`) |
| **Multi-Club Member (`CLUB_MEMBER` + `STUDENT`)** | `multimember@ssn.edu.in` | `Member@2026!` | Student (`:3000`) & Scanner (`:3001/scanner`) |
| **Check-In Member (`CLUB_MEMBER` + `STUDENT`)** | `volunteer@snuchennai.edu.in` | `Volunteer@2026!` | Scanner (`:3001/scanner`) |
| **Student (SSN)** | `student@ssn.edu.in` | `Student@2026!` | Student Web (`:3000`) |
| **Student (SNUC)** | `snucstudent@snuchennai.edu.in` | `Student@2026!` | Student Web (`:3000`) |
