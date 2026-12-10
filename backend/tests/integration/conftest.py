"""Integration fixtures: skip with an actionable reason when infrastructure is down."""

from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
import redis
from sqlalchemy import make_url

from app.core.config import get_settings


@dataclass(frozen=True)
class FreshDatabase:
    """Connection details for a throwaway database created by a test."""

    name: str
    psycopg_dsn: str  # postgresql://... with libpq connect_timeout
    sqlalchemy_url: str  # postgresql+psycopg://... for Alembic/SQLAlchemy


def sqlalchemy_url_with_timeout(seconds: int = 2):  # type: ignore[no-untyped-def]
    """Application database URL with a libpq connect_timeout (via URI query params)."""
    url = make_url(get_settings().database_url)
    query = dict(url.query)
    query["connect_timeout"] = str(seconds)
    return url.set(query=query)


def to_psycopg_dsn(url) -> str:  # type: ignore[no-untyped-def]
    """Render a SQLAlchemy URL as a psycopg-compatible `postgresql://` DSN."""
    return url.render_as_string(hide_password=False).replace(
        "postgresql+psycopg://", "postgresql://", 1
    )


@pytest.fixture(scope="session")
def postgres_admin_dsn() -> str:
    """DSN for the `postgres` maintenance database; skips if PG is unreachable."""
    dsn = to_psycopg_dsn(sqlalchemy_url_with_timeout().set(database="postgres"))
    try:
        with psycopg.connect(dsn) as connection:
            connection.execute("SELECT 1")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(
            f"PostgreSQL not reachable ({type(exc).__name__}). "
            "Start infrastructure: docker compose up -d postgres redis"
        )
    return dsn


@pytest.fixture()
def fresh_database(postgres_admin_dsn: str):
    """A brand-new empty database, dropped (with FORCE) after the test."""
    name = f"m1_test_{uuid4().hex[:12]}"
    with psycopg.connect(postgres_admin_dsn, autocommit=True) as connection:
        connection.execute(f'CREATE DATABASE "{name}"')

    yield FreshDatabase(
        name=name,
        psycopg_dsn=to_psycopg_dsn(sqlalchemy_url_with_timeout().set(database=name)),
        sqlalchemy_url=make_url(get_settings().database_url)
        .set(database=name)
        .render_as_string(hide_password=False),
    )

    with psycopg.connect(postgres_admin_dsn, autocommit=True) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture(scope="session")
def redis_available() -> None:
    client = redis.Redis.from_url(
        get_settings().redis_url,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        client.ping()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(
            f"Redis not reachable ({type(exc).__name__}). "
            "Start infrastructure: docker compose up -d postgres redis"
        )
    finally:
        client.close()


@pytest.fixture(scope="session")
def migrated_dev_database(postgres_admin_dsn: str) -> None:
    """Bring the development database to head (idempotent) for session tests."""
    from alembic.config import Config

    from alembic import command

    cfg = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url)
    command.upgrade(cfg, "head")
