from app.core.logging import get_logger
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.workers.tasks.expire_unpaid_bookings_task")
def expire_unpaid_bookings_task() -> dict:
    logger.info("expire_unpaid_bookings_tick")
    return {"expired": 0}


@celery_app.task(name="app.workers.tasks.dispatch_notifications_task")
def dispatch_notifications_task() -> dict:
    logger.info("dispatch_notifications_tick")
    return {"dispatched": 0}
