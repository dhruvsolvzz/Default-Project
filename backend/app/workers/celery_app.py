"""Celery application: Redis broker, named queues, JSON serialization.

The result backend is intentionally disabled: PostgreSQL business tables are
the source of truth for user-visible job status (introduced in Milestone 3).
"""

from celery import Celery
from celery.app.amqp import Queue
from kombu import Exchange

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level, settings.log_format)

TASK_QUEUES: tuple[str, ...] = ("ingestion", "generation", "maintenance")

celery_app = Celery(
    "knowledge_studio",
    broker=settings.redis_url,
    backend=None,
    include=["app.workers.foundation_tasks"],
)

celery_app.conf.update(
    # JSON only — pickle is never enabled.
    accept_content=["json"],
    task_serializer="json",
    result_serializer="json",
    # PostgreSQL job tables are the status source of truth (M3+).
    result_backend=None,
    task_ignore_result=True,
    # One direct exchange + routing key per queue. Explicit values are required:
    # bare Queue(name) leaves exchange/routing_key empty, which silently falls
    # back to task_default_exchange and collapses all queues into one.
    task_queues=[
        Queue(name, exchange=Exchange(name, type="direct"), routing_key=name)
        for name in TASK_QUEUES
    ],
    task_default_queue="maintenance",
    task_routes={"foundation_ping": {"queue": "maintenance"}},
    # Reliability.
    broker_connection_retry_on_startup=True,
    # Timezone.
    enable_utc=True,
    timezone="UTC",
    # Logging: use the process root logger (JSON) instead of hijacking it.
    worker_hijack_root_logger=False,
    worker_log_color=False,
    # Emit task lifecycle events so execution can be observed (monitoring/tests).
    worker_send_task_events=True,
)
