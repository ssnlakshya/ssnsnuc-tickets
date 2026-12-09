# Deployment & Operations Guide — SSN SNUC Tickets

## 1. Environments
- **Development**: Docker Compose (`postgres`, `redis`, `minio`, `mailpit`, `api`, `worker`, `student-web`, `admin-web`). Uses `ENVIRONMENT=development` and clearly labeled demonstration merchant UPI configuration.
- **Testing**: Isolated test PostgreSQL schema/database via Pytest + Playwright.
- **Staging**: Production-like build with staging merchant test account and TLS termination.
- **Production**: Managed PostgreSQL, Redis, AWS S3 or Cloudflare R2, HTTPS/TLS, production secrets, and verified SSN Lakshya merchant UPI account (`ENVIRONMENT=production`). **Production payments remain blocked until an authorized Super Admin configures and verifies an active `PRODUCTION` merchant configuration.**

---

## 2. Local Development Setup

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (3.13 verified)
- Node.js 20+ (24 verified) & npm

### Steps
1. Copy `.env.example` to `.env` and review values.
2. Start infrastructure & apps via Docker Compose:
   ```bash
   docker compose up -d postgres redis minio mailpit
   ```
3. Run backend migrations and dev seeder:
   ```bash
   cd services/api
   alembic upgrade head
   python -m app.scripts.seed_dev
   ```
4. Start FastAPI backend & Celery worker:
   ```bash
   uvicorn app.main:app --reload --port 8000
   celery -A app.workers.celery_app worker --loglevel=info
   ```
5. Start web apps from repo root:
   ```bash
   npm run dev:student
   npm run dev:admin
   ```
6. Start mobile app (`apps/mobile`):
   ```bash
   cd apps/mobile
   npx expo start
   ```
   Set `EXPO_PUBLIC_API_URL` to your machine's LAN IP (e.g., `http://192.168.1.x:8000`) when testing on a physical device, or `http://10.0.2.2:8000` on Android emulator.

---

## 3. Production Build & Backup Strategy

### Database Backup & Restore
Scripts are provided in `infrastructure/scripts/`:
- Backup: `pg_dump -Fc "$DATABASE_URL" > backups/ssnsnuc_$(date +%Y%m%d_%H%M%S).dump`
- Restore: `pg_restore --clean --if-exists -d "$DATABASE_URL" backups/<file>.dump`

### Production Checklist
- Rotate `JWT_SECRET_KEY` and MinIO/S3 keys.
- Set `ENVIRONMENT=production` and `DEBUG=false`.
- Configure `CORS_ORIGINS` strictly to production domains.
- Run `alembic upgrade head` before rolling new API/worker containers.
- Configure verified SSN Lakshya `merchant_configurations` via Super Admin portal with re-authentication.
