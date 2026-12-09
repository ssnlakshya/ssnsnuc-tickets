import asyncio

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.services.payment_service import expire_unpaid_reservations
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


async def _run_expiry() -> int:
    factory = get_session_factory()
    async with factory() as db:
        return await expire_unpaid_reservations(db)


@celery_app.task(name="app.workers.tasks.expire_unpaid_bookings_task")
def expire_unpaid_bookings_task() -> dict:
    expired = asyncio.run(_run_expiry())
    logger.info("expire_unpaid_bookings_tick", expired=expired)
    return {"expired": expired}


@celery_app.task(name="app.workers.tasks.dispatch_notifications_task")
def dispatch_notifications_task() -> dict:
    logger.info("dispatch_notifications_tick")
    return {"dispatched": 0}
