"""Minimal harmless task proving API → broker → worker connectivity."""

import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger("app.tasks")


@celery_app.task(name="foundation_ping")
def foundation_ping(echo: str = "pong") -> dict[str, str]:
    """Deterministic, side-effect free, idempotent: safe to deliver more than once."""
    logger.info("foundation_ping executed", extra={"echo": echo})
    return {"status": "ok", "echo": echo}
