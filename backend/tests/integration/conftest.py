"""Integration fixtures: skip with an actionable reason when infrastructure is down."""

from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
import redis
from sqlalchemy import make_url

from app.core.config import get_settings
from app.db.models.source import Source
from app.db.models.user import User
from app.db.models.workspace import Workspace
from app.db.models.workspace_member import WorkspaceMember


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


# ---- Helper functions for integration tests --------------------------------


def create_user(overrides: dict | None = None) -> User:
    """Create a user in the public schema / default DB and return the User row."""
    # Use the default database URL; in practice these tests run with Docker Compose.
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        email = overrides.get("email", f"test_{uuid4().hex[:12]}@example.com")
        password = overrides.get("password", "testpass123")
        from app.core.security import hash_password

        user = User(
            id=uuid4().hex,
            email=email,
            password_hash=hash_password(password),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


def create_workspace(owner: User | None = None, overrides: dict | None = None) -> Workspace:
    """Create a workspace and return the Workspace row."""
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        name = overrides.get("name", f"workspace_{uuid4().hex[:8]}")
        description = overrides.get("description", "A test workspace")
        ow = owner or create_user()
        ws = Workspace(
            id=uuid4().hex,
            name=name,
            description=description,
            owner_id=ow.id,
        )
        db.add(ws)
        db.commit()
        db.refresh(ws)
        # Create owner as Owner member
        member = WorkspaceMember(
            workspace_id=ws.id,
            user_id=ow.id,
            role="owner",
        )
        db.add(member)
        db.commit()
        return ws
    finally:
        db.close()


def create_member(
    workspace: Workspace, user: User | None = None, role: str = "editor"
) -> WorkspaceMember:
    """Add a member to a workspace and return the WorkspaceMember row."""
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        u = user or create_user()
        member = WorkspaceMember(
            workspace_id=workspace.id,
            user_id=u.id,
            role=role,
        )
        db.add(member)
        db.commit()
        db.refresh(member)
        return member
    finally:
        db.close()


def create_source_with_storage(
    failure: bool = False,
) -> tuple[Source, str]:
    """Create a source with optional simulated object storage failure.

    Returns (source, status) where status is "completed" or "failed".
    """
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        # Use the first user and a default workspace
        from app.tests.integration.conftest import create_member, create_user, create_workspace

        user = create_user()
        ws = create_workspace(owner=user)
        create_member(workspace=ws, user=user, role="owner")

        # Create a text source (simplest type)
        if failure:
            metadata = {"error": "object storage failed"}
            status_val = "failed"
        else:
            metadata = {"character_count": 100}
            status_val = "completed"

        source = Source(
            type="text",
            user_id=user.id,
            workspace_id=ws.id,
            status=status_val,
            metadata=metadata,
        )
        db.add(source)
        db.commit()
        db.refresh(source)
        return source, status_val
    finally:
        db.close()
