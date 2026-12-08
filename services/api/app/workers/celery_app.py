from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ssnsnuc_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    beat_schedule={
        "expire-unpaid-bookings-every-minute": {
            "task": "app.workers.tasks.expire_unpaid_bookings_task",
            "schedule": 60.0,
        },
        "dispatch-notification-outbox-every-30s": {
            "task": "app.workers.tasks.dispatch_notifications_task",
            "schedule": 30.0,
        },
    },
)
