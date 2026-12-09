from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import (
    admin_rbac,
    auth,
    bookings,
    events,
    finance,
    health,
    notifications,
    operations,
    organizations,
    passes,
    payments,
    super_admin,
    uploads,
    users,
)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(debug=settings.DEBUG)

    application = FastAPI(
        title=f"{settings.APP_NAME} API",
        version="0.2.0",
        description="Backend API for SSN SNUC Tickets — Managed by SSN Lakshya",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    uploads_dir = Path("uploads_local")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    application.mount("/static/uploads", StaticFiles(directory=str(uploads_dir)), name="static-uploads")

    application.include_router(health.router)
    application.include_router(auth.router, prefix=settings.API_V1_PREFIX)
    application.include_router(users.router, prefix=settings.API_V1_PREFIX)
    application.include_router(admin_rbac.router, prefix=settings.API_V1_PREFIX)
    application.include_router(super_admin.router, prefix=settings.API_V1_PREFIX)
    application.include_router(organizations.router, prefix=settings.API_V1_PREFIX)
    application.include_router(events.router, prefix=settings.API_V1_PREFIX)
    application.include_router(bookings.router, prefix=settings.API_V1_PREFIX)
    application.include_router(payments.router, prefix=settings.API_V1_PREFIX)
    application.include_router(finance.router, prefix=settings.API_V1_PREFIX)
    application.include_router(passes.router, prefix=settings.API_V1_PREFIX)
    application.include_router(operations.router, prefix=settings.API_V1_PREFIX)
    application.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
    application.include_router(uploads.router, prefix=settings.API_V1_PREFIX)

    return application


app = create_app()
