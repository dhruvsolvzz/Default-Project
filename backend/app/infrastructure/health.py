"""Dependency health checks used by the readiness endpoint.

Checks use short timeouts and report component names plus an up/down status
only; connection strings and credentials are never surfaced.
"""

import logging
from dataclasses import dataclass

import redis
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import SessionLocal

logger = logging.getLogger("app.health")

_PROBE_TIMEOUT_SECONDS = 2


@dataclass(frozen=True)
class ComponentStatus:
    name: str
    status: str  # "up" | "down"


@dataclass(frozen=True)
class ReadinessReport:
    healthy: bool
    checks: tuple[ComponentStatus, ...]


def check_postgres() -> ComponentStatus:
    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - probe must never raise
        logger.warning(
            "health_check_failed",
            extra={"component": "postgres", "error": type(exc).__name__},
        )
        return ComponentStatus(name="postgres", status="down")
    return ComponentStatus(name="postgres", status="up")


def check_redis() -> ComponentStatus:
    settings = get_settings()
    client = redis.Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=_PROBE_TIMEOUT_SECONDS,
        socket_timeout=_PROBE_TIMEOUT_SECONDS,
    )
    try:
        client.ping()
    except Exception as exc:  # noqa: BLE001 - probe must never raise
        logger.warning(
            "health_check_failed",
            extra={"component": "redis", "error": type(exc).__name__},
        )
        return ComponentStatus(name="redis", status="down")
    finally:
        client.close()
    return ComponentStatus(name="redis", status="up")


def build_readiness_report() -> ReadinessReport:
    """Probe all mandatory dependencies (PostgreSQL, Redis)."""
    checks = (check_postgres(), check_redis())
    return ReadinessReport(
        healthy=all(check.status == "up" for check in checks),
        checks=checks,
    )
