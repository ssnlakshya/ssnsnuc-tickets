# Phase 1 — Foundation (Monorepo, Auth, RBAC, Web & Mobile Shells)

## Summary
Built the monorepo foundation across FastAPI (`services/api`), shared TypeScript packages (`packages/*`), Next.js Student Web (`apps/student-web`), Next.js Admin Portal (`apps/admin-web`), and Expo Router Mobile (`apps/mobile`).

## Modules & Files Implemented
- **Infrastructure**: `docker-compose.yml`, `.env.example`, `.gitignore`, `package.json`, `infrastructure/scripts/backup_db.sh`, `infrastructure/scripts/restore_db.sh`.
- **Shared Packages**:
  - `packages/design-tokens` — SSN Lakshya dark/light palette, radii, spacing.
  - `packages/shared-types` — TypeScript DTO contracts + exported `openapi.json`.
  - `packages/api-client` — Fetch client with Bearer token injection, automatic refresh-on-401, `formatPaiseToInr`.
- **FastAPI Backend (`services/api`)**:
  - Core: `config.py`, `logging.py`, `database.py`, `security.py` (Argon2id + JWT + SHA-256 tokens/OTPs), `storage.py`, `exceptions.py`, `rbac_constants.py`.
  - Models: `identity.py` (`users`, `user_profiles`, `roles`, `permissions`, `role_permissions`, `user_role_assignments`, `refresh_tokens`, `email_verification_codes`, `institutional_email_domains`), `operations.py` (`audit_logs`, `file_uploads`, `feature_flags`, `system_policies`).
  - Services & APIs: `auth.py`, `users.py`, `admin_rbac.py`, `health.py`, `seed_dev.py`, `export_openapi.py`, `celery_app.py`.
- **Frontend Foundations**:
  - `apps/student-web`: Responsive 5-tab navigation (Explore, Search, My Tickets, Saved, Profile), light/dark theme toggle, Login, Register + OTP flow, Profile view.
  - `apps/admin-web`: Role-scoped sidebar (`AdminShell`), Admin Login, Overview shell.
  - `apps/mobile`: Expo Router 5-tab layout, SecureStore token persistence, Zustand `authStore`, Login screen.

## Tests Executed
- `services/api/.venv/Scripts/pytest.exe -v` (`tests/test_phase1_auth_rbac.py`): **3 passed**.
- `npm run typecheck`: **6/6 workspaces passed** (`student-web`, `admin-web`, `mobile`, `api-client`, `design-tokens`, `shared-types`).

## Git Commit & Push Commands
```powershell
git status
git add -A
git commit -m "feat(phase-1): scaffold monorepo, FastAPI auth/RBAC, and web/mobile shells"
git push origin dev-sathiya
```
