# Phase 2 — Event Ecosystem

## Summary
Implemented the complete organization/club, festival foundation, event lifecycle, approval workflow, ticket category/inventory modeling, and fully responsive discovery experience across FastAPI, Student Web, and Admin Portal.

## Modules & Files Implemented
- **Backend Models (`services/api/app/models/`)**:
  - `organization.py`: `organizations`, `organization_members`, `organization_settings`.
  - `festival.py`: `festivals`, `festival_days`, `festival_announcements`.
  - `event.py`: `event_categories`, `venues`, `events`, `event_media`, `event_faqs`, `event_coordinators`, `event_checkpoints`, `event_approval_history`, `event_registration_forms`, `registration_form_fields`, `saved_events`, `ticket_types`, `ticket_inventory` (with PostgreSQL `CHECK` invariants), `ticket_entitlements`.
  - Alembic migration: `services/api/alembic/versions/d06d4cc87586_phase_1_2_schema.py`.
- **Backend Services & APIs (`services/api/app/`)**:
  - `schemas/events.py`, `services/organization_service.py`, `services/event_service.py`.
  - `api/v1/organizations.py`: Public club pages, org creation, scoped org editing, admin assignment, verification.
  - `api/v1/events.py`: `/explore`, paginated `/events` search/filters, `/manage`, `/saved`, `/{slug_or_id}`, create/update/submit/approval workflow, ticket categories, save/unsave.
  - `api/v1/uploads.py`: Magic-byte validated image upload via MinIO/S3 with local fallback.
  - `scripts/seed_dev.py`: Seeds SSN/SNUC organizations, categories, venues, Instincts 2026 festival, and sample events.
- **Student Web (`apps/student-web`)**:
  - `src/components/EventCard.tsx`, Explore with mobile snap carousels & desktop grids (`src/app/page.tsx`), Search & Filters (`src/app/search/page.tsx`), responsive Event Detail (`src/app/events/[slug]/page.tsx`), Saved (`src/app/saved/page.tsx`), Club Public Page (`src/app/clubs/[slug]/page.tsx`).
- **Admin Portal (`apps/admin-web`)**:
  - Responsive `AdminShell` mobile drawer + desktop sidebar, Clubs & Organizations (`src/app/organizations/page.tsx`), and Events Builder & Approval Queue with mobile cards + desktop table (`src/app/events/page.tsx`).

## Commands to Run Locally
```powershell
# 1. Start infrastructure (Postgres mapped to host port 5433)
docker compose up -d postgres redis minio mailpit

# 2. Apply migrations, seed database & start FastAPI backend
cd services\api
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.scripts.seed_dev
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 3. Start Student Web (port 3000) & Admin Portal (port 3001) from repo root
npm run dev:student
npm run dev:admin
```

## Git Commit & Push Commands
```powershell
git status
git add -A
git commit -m "feat(phase-2): implement organizations, event ecosystem, and responsive web portals"
git push origin dev-sathiya
```
