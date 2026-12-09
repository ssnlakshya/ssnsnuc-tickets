import os
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["ENVIRONMENT"] = "testing"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_ssnsnuc.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///./test_ssnsnuc.db"

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_engine, get_session_factory, reset_engine_cache  # noqa: E402
from app.main import app  # noqa: E402
from app.scripts.seed_dev import seed_dev_users, seed_rbac_and_policies  # noqa: E402
from app.services.email_service import clear_test_email_outbox  # noqa: E402


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator:
    get_settings.cache_clear()
    reset_engine_cache()
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as session:
        await seed_rbac_and_policies(session)
        await seed_dev_users(session)
        await session.commit()

    clear_test_email_outbox()
    async with factory() as session:
        yield session

    await engine.dispose()
    reset_engine_cache()


@pytest_asyncio.fixture(scope="function")
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
