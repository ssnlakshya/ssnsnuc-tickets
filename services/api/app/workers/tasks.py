import asyncio

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.services.notification_service import process_email_outbox_batch
from app.services.payment_service import expire_unpaid_reservations
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


async def _run_expiry() -> int:
    factory = get_session_factory()
    async with factory() as db:
        return await expire_unpaid_reservations(db)


async def _run_outbox() -> dict:
    factory = get_session_factory()
    async with factory() as db:
        return await process_email_outbox_batch(db)


@celery_app.task(name="app.workers.tasks.expire_unpaid_bookings_task")
def expire_unpaid_bookings_task() -> dict:
    expired = asyncio.run(_run_expiry())
    logger.info("expire_unpaid_bookings_tick", expired=expired)
    return {"expired": expired}


@celery_app.task(name="app.workers.tasks.dispatch_notifications_task")
def dispatch_notifications_task() -> dict:
    res = asyncio.run(_run_outbox())
    logger.info("dispatch_notifications_tick", **res)
    return res
