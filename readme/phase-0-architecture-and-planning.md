# Phase 0 — Architecture, Schema & Planning

## Summary
Inspected the greenfield repository, preserved the master specification in `docs/MASTER_PROMPT.md`, and produced the core engineering specifications prior to code implementation.

## Deliverables Created
- `docs/ARCHITECTURE.md` — System context, monorepo layout, layering, risk register.
- `docs/DATABASE_SCHEMA.md` — Normalized PostgreSQL schema, integer-paise invariant, partial unique indexes, transaction boundaries.
- `docs/IMPLEMENTATION_PLAN.md` — Phased delivery roadmap (Phases 1–7) and verification gates.
- `docs/SECURITY.md` — Argon2id, JWT/refresh rotation, scoped RBAC, payment anti-fraud, QR opacity, upload validation.
- `docs/PAYMENT_WORKFLOW.md` — Centralized SSN Lakshya merchant UPI flow & defensive callback handling.
- `docs/CSV_RECONCILIATION.md` — Pandas bank statement CSV import, deduplication, and layered matching tiers.
- `docs/API_DOCUMENTATION.md` — REST conventions, error envelope, idempotency headers.
- `docs/DEPLOYMENT.md` — Docker Compose, environment configuration, backup/restore commands.
- `docs/TESTING.md` — Test layers and Section 26 acceptance matrix.
- `AGENTS.md`, `PROGRESS.md`, `README.md`.

## Git Commit & Push Commands
```powershell
git status
git add -A
git commit -m "docs(phase-0): add architecture, database schema, security, and payment specs"
git push origin dev-sathiya
```
