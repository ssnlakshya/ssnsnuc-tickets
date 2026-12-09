# Deployment & Operations Guide — SSN SNUC Tickets

## 1. Environments
- **Development**: Docker Compose infrastructure (`postgres`, `redis`, `minio`, `mailpit`), FastAPI backend (`services/api` on `:8000`), and the single unified Next.js frontend (`apps/web` on `:3000`).
- **Testing**: Isolated test suite via Pytest (`services/api/tests/`) and Next.js typecheck/build verification.
- **Staging / Production**: Managed PostgreSQL, Redis, AWS S3 or Cloudflare R2, HTTPS/TLS, production secrets, real SMTP provider (e.g. Gmail SMTP App Password or transactional SMTP relay), and verified SSN Lakshya merchant UPI account (`ENVIRONMENT=production`).

---

## 2. Local Development Setup

### Prerequisites
- Docker & Docker Compose
- Python 3.11+ (`.venv` in `services/api`)
- Node.js 20+ (24 verified) & npm

### Steps
1. Copy `.env.example` to `.env` and configure secrets and SMTP settings:
   - Never commit `.env` or store SMTP credentials in frontend variables (`NEXT_PUBLIC_*`).
   - For Gmail SMTP, set `SMTP_HOST="smtp.gmail.com"`, `SMTP_PORT="587"`, `SMTP_USE_TLS="true"`, `SMTP_USE_SSL="false"`, `SMTP_ENABLED="true"`, `SMTP_USERNAME`, and an App Password in `SMTP_PASSWORD`.
2. Start Docker infrastructure:
   ```powershell
   docker compose up -d postgres redis minio mailpit
   ```
3. Run backend migrations and seed development data:
   ```powershell
   cd services\api
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe -m app.scripts.seed_dev
   ```
   To provision a Super Admin account securely without hardcoded passwords:
   ```powershell
   .\.venv\Scripts\python.exe -m app.scripts.provision_super_admin
   ```
   To verify SMTP delivery to an authorized test recipient in development:
   ```powershell
   .\.venv\Scripts\python.exe -m app.scripts.verify_smtp --to <test-recipient@example.com>
   ```
4. Start FastAPI backend & optional Celery worker:
   ```powershell
   cd services\api
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   .\.venv\Scripts\celery.exe -A app.workers.celery_app worker --beat --loglevel=info --pool=solo
   ```
5. Start the unified web application (`apps/web` on `http://localhost:3000`) from the repository root:
   ```powershell
   npm install
   npm run dev
   ```
   All four roles (`STUDENT`, `CLUB_MEMBER`, `ADMIN`, `SUPER_ADMIN`) sign in at `http://localhost:3000/login` and access their workspaces (`/`, `/operations`, `/admin`, `/super-admin`) on the same website.

---

## 3. Production Build & Backup Strategy

### Unified Frontend Production Build
```powershell
npm run typecheck
npm run build:web
npm run start
```

### Database Backup & Restore
Scripts are provided in `infrastructure/scripts/`:
- Backup: `pg_dump -Fc "$DATABASE_URL" > backups/ssnsnuc_$(date +%Y%m%d_%H%M%S).dump`
- Restore: `pg_restore --clean --if-exists -d "$DATABASE_URL" backups/<file>.dump`

### Production Checklist
- Rotate `JWT_SECRET_KEY`, `OTP_HMAC_SECRET`, and MinIO/S3 keys.
- Set `ENVIRONMENT=production` and `DEBUG=false` (enables `Secure` flag on HttpOnly auth cookies).
- Configure `CORS_ORIGINS` strictly to the production web origin.
- Run `alembic upgrade head` before rolling new API/worker containers.
- Provision initial Super Admin via `python -m app.scripts.provision_super_admin` (do not run `seed_dev` in production).
- Configure verified SSN Lakshya `merchant_configurations` via `/super-admin/merchant` with password re-authentication.
