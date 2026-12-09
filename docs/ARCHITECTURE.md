# Architecture — SSN SNUC Tickets (`ssnsnuc-tickets`)

**Managed by:** SSN Lakshya  
**Institutions:** SSN College of Engineering & Shiv Nadar University Chennai (SNUC)  
**UX Inspiration:** Consumer-first discovery and ticketing flow inspired by District.in with an original SSN Lakshya visual identity.

---

## 1. System Context & High-Level Topology

SSN SNUC Tickets uses **one unified Next.js frontend application (`apps/web`)** backed by a single authoritative FastAPI service (`services/api`), PostgreSQL transactional database, Redis cache/broker, Celery background worker, SMTP provider, and S3-compatible object storage (MinIO in development, AWS S3 / Cloudflare R2 in production).

The legacy separate `apps/student-web`, `apps/admin-web`, and `apps/mobile` workspaces have been removed and consolidated into `apps/web` with role-scoped route groups (`/`, `/operations/*`, `/admin/*`, `/super-admin/*`).

```mermaid
flowchart TB
    subgraph Client["Unified Website (apps/web :3000)"]
        PUB["Public & Student Routes (/, /events, /register, /login, /tickets)"]
        OPS["Club Operations (/operations/*)"]
        CAD["Club Admin (/admin/*)"]
        SAD["Super Admin & Finance (/super-admin/*)"]
    end

    subgraph Shared["Shared Packages"]
        AC["packages/api-client (HttpOnly Cookie + CSRF)"]
        ST["packages/shared-types (OpenAPI Synced)"]
        DT["packages/design-tokens"]
    end

    subgraph Backend["FastAPI Platform (services/api :8000)"]
        API["REST API Layer (/api/v1)"]
        AUTH["Unified Auth, HMAC OTP, Scoped RBAC"]
        SVC["Domain Services (Booking, Payment, Reconciliation, Provisioning, Operations)"]
        WORKER["Celery Workers & Transactional Outbox"]
    end

    subgraph Infra["Stateful Infrastructure"]
        PG[("PostgreSQL 16 (ACID, Row Locks, Check Constraints)")]
        RD[("Redis 7 (Broker, Cache)")]
        S3[("MinIO / S3 (Posters, Logos)")]
        SMTP["SMTP Provider (Gmail SMTP / Mailpit)"]
    end

    Client --> Shared
    Client -->|HTTPS + HttpOnly Cookie / CSRF| API
    API --> AUTH --> SVC --> PG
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
│   └── web/             # Unified Next.js App Router site for all 4 roles
├── services/
│   └── api/             # FastAPI backend, SQLAlchemy 2.0, Alembic, Celery, Pytest
├── packages/
│   ├── api-client/      # Typed fetch client (credentials: include + CSRF)
│   ├── shared-types/    # TypeScript interfaces & OpenAPI-generated schemas
│   └── design-tokens/   # SSN Lakshya color tokens, typography, spacing, radii
├── infrastructure/      # Nginx/Docker configs, backup & restore scripts
├── docs/                # Architecture, Schema, Payment, CSV, Security, Testing docs
├── docker-compose.yml
├── .env.example
├── AGENTS.md
├── PROGRESS.md
├── TASKS.md
└── readme.md
```

---

## 3. Core Architectural Principles

1. **One Website, Four Business Roles**: All users (`SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT`) access the same website and sign in at `/login`. Post-login redirection and workspace availability (`workspaces` in `/auth/me`) are determined server-side.
2. **Account Provisioning Policy**:
   - **Students**: Public 3-step Gmail + SMTP OTP registration (`/auth/register/request-otp` -> `/verify-otp` -> `/complete`). No user record is created before OTP verification and completion.
   - **Club Members**: Existing verified Student accounts granted organization-scoped `CLUB_MEMBER` membership and explicit per-event `EventStaffAssignment` scanning permissions by a Club Head.
   - **Club Admins (`ADMIN`)**: Provisioned by Super Admin via `/super-admin/clubs` (supporting official club email or username; temporary password requiring change on first login).
   - **Super Admins (`SUPER_ADMIN`)**: Predefined accounts provisioned via `app.scripts.provision_super_admin` without hardcoded passwords.
3. **Single Source of Truth**: All business logic, pricing (`*_paise`), `SELECT ... FOR UPDATE` inventory locking, RBAC enforcement, centralized UPI verification, and QR check-in validation live exclusively in `services/api`.
