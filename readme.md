# SSN SNUC Tickets (`ssnsnuc-tickets`)

**Managed by SSN Lakshya** — Official college event discovery, centralized UPI ticketing, bank CSV reconciliation, and QR check-in platform for **SSN College of Engineering** and **Shiv Nadar University Chennai (SNUC)**.

---

## Platform Components

| Component | Path | Stack |
| --- | --- | --- |
| **Backend API & Workers** | [`services/api`](services/api) | FastAPI, SQLAlchemy 2.0, PostgreSQL 16, Alembic, Redis, Celery, Pandas, Pytest |
| **Student Web App** | [`apps/student-web`](apps/student-web) | Next.js App Router, TypeScript, Tailwind CSS, TanStack Query, Zod |
| **Admin & Finance Portal** | [`apps/admin-web`](apps/admin-web) | Next.js App Router, TypeScript, Tailwind CSS, TanStack Table, Recharts |
| **Student & Volunteer Mobile** | [`apps/mobile`](apps/mobile) | React Native, Expo Router, TypeScript (strict), SecureStore, Expo Camera |
| **Shared Packages** | [`packages/`](packages) | `design-tokens`, `shared-types`, `api-client` |

---

## Documentation Index

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Security Architecture](docs/SECURITY.md)
- [Centralized UPI Payment Workflow](docs/PAYMENT_WORKFLOW.md)
- [Bank Statement CSV Reconciliation](docs/CSV_RECONCILIATION.md)
- [Deployment & Operations](docs/DEPLOYMENT.md)
- [Testing & Verification](docs/TESTING.md)
- [Progress Log](PROGRESS.md)
- [Agent Guidelines](AGENTS.md)

---

## Quick Start (Development)

```bash
cp .env.example .env
docker compose up -d postgres redis minio mailpit
```

See [Deployment & Operations](docs/DEPLOYMENT.md) for full backend, web, and mobile setup instructions.
