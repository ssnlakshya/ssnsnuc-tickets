# Architecture — SSN SNUC Tickets (`ssnsnuc-tickets`)

**Managed by:** SSN Lakshya  
**Institutions:** SSN College of Engineering & Shiv Nadar University Chennai (SNUC)  
**UX Inspiration:** Consumer-first discovery and ticketing flow inspired by District.in with an original SSN Lakshya visual identity.

---

## 1. System Context & High-Level Topology

SSN SNUC Tickets is a multi-client monorepo backed by a single authoritative FastAPI service, PostgreSQL transactional database, Redis cache/broker, Celery background worker, and S3-compatible object storage (MinIO in development, AWS S3 / Cloudflare R2 in production).

```mermaid
flowchart TB
    subgraph Clients
        M["Mobile App (Expo / React Native)"]
        SW["Student Web (Next.js App Router)"]
        AW["Admin & Finance Portal (Next.js App Router)"]
    end

    subgraph Shared["Shared Packages"]
        AC["packages/api-client"]
        ST["packages/shared-types (OpenAPI Generated)"]
        DT["packages/design-tokens"]
    end

    subgraph Backend["FastAPI Platform (services/api)"]
        API["REST API Layer (/api/v1)"]
        AUTH["Auth & Scoped RBAC Dependencies"]
        SVC["Domain Services (Booking, Payment, Reconciliation, Ticketing, Check-in)"]
        REPO["Repository & Row-Locking Layer"]
        WORKER["Celery Workers & Outbox Processor"]
    end

    subgraph Infra["Stateful Infrastructure"]
        PG[("PostgreSQL 16 (ACID, Row Locks, Check Constraints)")]
        RD[("Redis 7 (Broker, Rate Limit, Cache)")]
        S3[("MinIO / S3 (Posters, Logos, PDFs)")]
        SMTP["Mailpit / SMTP"]
    end

    M & SW & AW --> Shared
    M & SW & AW -->|HTTPS + JWT| API
    API --> AUTH --> SVC --> REPO --> PG
    SVC --> S3
    SVC --> RD
    WORKER --> RD
    WORKER --> PG
    WORKER --> SMTP
```

---

## 2. Monorepo Structure

```text
ssnsnuc-tickets/
├── apps/
│   ├── mobile/          # Expo Router React Native app (Student + Volunteer QR Scanner)
│   ├── student-web/     # Responsive Next.js student discovery, checkout & My Tickets
│   └── admin-web/       # Next.js Admin, Club, Festival & Finance Reconciliation Portal
├── services/
│   └── api/             # FastAPI backend, SQLAlchemy 2.0, Alembic, Celery, Pytest
├── packages/
│   ├── api-client/      # Typed fetch client + TanStack Query helpers
│   ├── shared-types/    # TypeScript interfaces & OpenAPI-generated schemas
│   └── design-tokens/   # SSN Lakshya color tokens, typography, spacing, radii
├── infrastructure/      # Nginx/Docker configs, backup & restore scripts
├── scripts/             # OpenAPI export, dev seeders, test runners
├── docs/                # Architecture, Schema, Payment, CSV, Security, Testing docs
├── .github/workflows/   # CI pipelines for backend, web, mobile typecheck
├── docker-compose.yml
├── .env.example
├── AGENTS.md
├── PROGRESS.md
└── README.md
```

---

## 3. Core Architectural Principles

1. **Single Source of Truth**: All business logic, pricing calculations (in integer paise), inventory locking, eligibility checks, RBAC enforcement, payment state machines, and QR validation live exclusively in `services/api`. Frontends never make trust decisions.
2. **Contract-Driven Clients**: `services/api` exports OpenAPI JSON; `packages/shared-types` and `packages/api-client` wrap those exact schemas for `student-web`, `admin-web`, and `mobile`.
3. **Zero-Oversell Inventory Guarantees**: Every booking reservation, expiration release, cancellation, and payment confirmation executes inside a PostgreSQL transaction acquiring `SELECT ... FOR UPDATE` on the relevant `ticket_inventory` row, backed by database `CHECK` constraints.
4. **Defensive Centralized UPI + Bank CSV Reconciliation**:
   - One centralized SSN Lakshya merchant configuration stored in `merchant_configurations` (snapshot copied onto every paid booking/attempt).
   - No automated payment gateway in v1; no club-level UPI IDs.
   - Students initiate UPI Intent/deep-links without mandatory UTR entry or screenshot uploads.
   - Any returned UPI callback is stored in `payment_callback_events` purely as supporting telemetry — **never** as proof of payment.
   - Paid bookings only move to `CONFIRMED` and issue QR tickets after Finance reviews imported bank statement CSV records and explicitly approves in `payment_verifications`.
5. **Cryptographically Opaque QR Tickets**:
   - QR codes contain only an opaque high-entropy signed/random token (no PII, no sequential DB IDs, no payment data).
   - Database stores `qr_token_hash` (SHA-256).
   - Check-in uses atomic transactions and DB uniqueness constraints to eliminate race conditions across concurrent scanners.
6. **Organization & Scope Isolation**:
   - Roles are assigned with optional scopes (`organization_id`, `event_id`, `festival_id`).
   - Services filter queries and enforce write authorization strictly by scope.

---

## 4. Layering Inside `services/api`

- `app/core/`: Config (`pydantic-settings`), logging (`structlog` JSON), security (Argon2id, JWT, opaque token hashing), DB engine/session, Redis client, S3/MinIO client, exceptions.
- `app/models/`: SQLAlchemy 2.0 declarative models with explicit constraints, indexes, and enum definitions.
- `app/schemas/`: Pydantic v2 request/response DTOs (never expose ORM models directly).
- `app/repositories/`: Data access and `FOR UPDATE` row-locking primitives.
- `app/services/`: Pure domain orchestration (auth, rbac, orgs, events, festivals, booking, payment_upi, csv_reconciliation, verification, ticketing, checkin, refunds, notifications, analytics).
- `app/api/v1/`: Thin FastAPI routers, dependency injection, rate limiting, idempotency middleware/dependencies.
- `app/workers/`: Celery tasks for reservation expiry, overdue verification alerts, notification outbox delivery, and reconciliation re-matching.

---

## 5. Identified Risks & Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Race condition overselling tickets | Duplicate sales beyond venue capacity | `SELECT ... FOR UPDATE` on `ticket_inventory` + PostgreSQL `CHECK` constraints (`available + reserved + pending_verification + confirmed + held_cancelled == total_capacity`). |
| Client spoofing UPI callback to get free tickets | Financial fraud | Callbacks never confirm bookings; client status ignored; only Finance approval backed by an unlinked `merchant_transaction` confirms a booking. |
| Same bank UTR/transaction approved for 2 bookings | Double-spending a single transfer | Partial `UNIQUE` index on `payment_verifications(merchant_transaction_id) WHERE decision = 'APPROVED'` and normalized UTR uniqueness on `merchant_transactions`. |
| Two finance officers reviewing the same payment simultaneously | Conflicting decisions / race | Explicit optimistic/pessimistic review lock (`review_locked_by`, `review_lock_expires_at`) + `SELECT ... FOR UPDATE` on `payment_attempts`. |
| Unpaid reservation holds inventory forever | Artificial sold-out state | Configurable 15-minute reservation TTL; Celery expiry job releases `PENDING_PAYMENT` inventory while preserving `PENDING_VERIFICATION` inventory. |
| Late UPI payment after booking expiry | Student paid, inventory expired | Late callback or bank match flags booking as late; Finance resolves manually if inventory exists, or initiates manual refund workflow. |
| Duplicate QR check-in by concurrent volunteers | Two people enter on one ticket | Atomic `SELECT ... FOR UPDATE` on `tickets` + unique constraint on `ticket_check_ins` per checkpoint (or per entry window). |
| Privilege escalation / cross-club data leak | Unauthorized edits or data access | Backend RBAC dependency checks organization/event/festival scope on every endpoint; public registration locked to `STUDENT` role only. |
