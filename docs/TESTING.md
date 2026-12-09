# Testing Strategy & Verification Matrix — SSN SNUC Tickets

## 1. Test Layers
1. **Backend Unit & Integration Tests (`services/api/tests/`)**: Pytest + `httpx.AsyncClient` testing auth, HMAC OTP challenges, single-use registration authorizations, 4-role RBAC & Club Member scoping, Google OAuth PKCE/reauth, atomic free bookings, all 27 payment & CSV reconciliation scenarios, and Phase 5 atomic QR check-in.
2. **Unified Web Frontend Checks (`apps/web/`)**: TypeScript `tsc --noEmit` across all workspaces and Next.js production build (`npm run build:web`).
3. **Development SMTP Verification**: `python -m app.scripts.verify_smtp --to <recipient>` to confirm real SMTP TLS/SSL delivery in dev.
4. **Live Stack Route & API Verification**: End-to-end checks against PostgreSQL + FastAPI (`:8000`) + unified Next.js (`:3000`).

---

## 2. Running Tests

```powershell
# Backend Pytest
cd services\api
.\.venv\Scripts\pytest.exe -v

# Typecheck & unified web build
cd ..\..
npm run typecheck
npm run build:web
```
