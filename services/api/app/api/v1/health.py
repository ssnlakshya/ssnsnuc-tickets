from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.storage import storage_service

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
async def liveness():
    settings = get_settings()
    return {"status": "ok", "service": settings.APP_SLUG, "environment": settings.ENVIRONMENT}


@router.get("/ready")
async def readiness(db: AsyncSession = Depends(get_db)):
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    s3_ok = storage_service.check_health()
    return {
        "status": "ready" if db_ok else "degraded",
        "checks": {
            "database": "up" if db_ok else "down",
            "storage": "up" if s3_ok else "fallback_local",
        },
    }
