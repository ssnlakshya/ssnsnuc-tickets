# SSN SNUC Tickets (`ssnsnuc-tickets`)

**Managed by SSN Lakshya** — Official college event discovery, centralized UPI ticketing, bank CSV reconciliation, club operations, and QR check-in platform for **SSN College of Engineering** and **Shiv Nadar University Chennai (SNUC)**.

---

## Platform Architecture (Unified Website + Centralized API)

| Component | Path | Stack |
| --- | --- | --- |
| **Unified Web Application** | [`apps/web`](apps/web) | Single Next.js App Router application (`:3000`) serving Public/Student, Club Member (`/operations`), Club Admin (`/admin`), and Super Admin (`/super-admin`) workspaces |
| **Backend API & Workers** | [`services/api`](services/api) | FastAPI (`:8000`), SQLAlchemy 2.0, PostgreSQL 16, Alembic, Redis, Celery, Pandas, Pytest |
| **Shared Packages** | [`packages/`](packages) | `@ssnsnuc/design-tokens`, `@ssnsnuc/shared-types`, `@ssnsnuc/api-client` |

*(Previous separate `apps/student-web`, `apps/admin-web`, and `apps/mobile` workspaces have been consolidated into the single unified `apps/web` application.)*

---

## Documentation Index

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [Execution Tasks](TASKS.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Security Architecture](docs/SECURITY.md)
- [Centralized UPI Payment Workflow](docs/PAYMENT_WORKFLOW.md)
- [Bank Statement CSV Reconciliation](docs/CSV_RECONCILIATION.md)
- [Deployment & Operations](docs/DEPLOYMENT.md)
- [Testing & Verification](docs/TESTING.md)
- [UI/UX Design System](readme/ui-ux-design-system.md)
- [Manual UPI Payment Verification](readme/manual-upi-payment-verification.md)
- [Technical Team Payment Operations](readme/technical-team-payment-operations.md)
- [Frontend Stabilization](readme/frontend-stabilization.md)
- [Verification Report](readme/verification-report.md)
- [Progress Log](PROGRESS.md)
- [Agent Guidelines](AGENTS.md)

---

## Quick Start (Development)

### 1. Infrastructure (Docker)
```powershell
copy .env.example .env
# Configure SMTP_* (e.g. Gmail SMTP App Password) and secrets in .env
docker compose up -d postgres redis minio mailpit
```

### 2. Backend (`services/api`)
```powershell
cd services\api
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.scripts.seed_dev
# Optional: provision an initial Super Admin without hardcoded passwords
.\.venv\Scripts\python.exe -m app.scripts.provision_super_admin
# Verify SMTP configuration in dev
.\.venv\Scripts\python.exe -m app.scripts.verify_smtp --to <your-test-email>

.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. Unified Frontend (`apps/web`, port `3000`)
```powershell
# From repository root
npm install
npm run dev
```
Open http://localhost:3000 (all roles sign in through `/login`).
