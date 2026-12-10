"""Migration behavior against a fresh, empty PostgreSQL database."""

from pathlib import Path

import psycopg
import pytest
from alembic.config import Config

from alembic import command
from tests.integration.conftest import FreshDatabase

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _alembic_config(sqlalchemy_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", sqlalchemy_url)
    return cfg


def _public_tables(dsn: str) -> set[str]:
    with psycopg.connect(dsn) as connection:
        rows = connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    return {row[0] for row in rows}


def test_upgrade_head_creates_initial_schema(fresh_database: FreshDatabase) -> None:
    cfg = _alembic_config(fresh_database.sqlalchemy_url)
    command.upgrade(cfg, "head")

    tables = _public_tables(fresh_database.psycopg_dsn)
    assert {"users", "workspaces", "workspace_members", "alembic_version"} <= tables

    with psycopg.connect(fresh_database.psycopg_dsn) as connection:
        row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        assert row is not None and row[0] == "0001_initial"


def test_schema_constraints_and_indexes_exist(fresh_database: FreshDatabase) -> None:
    command.upgrade(_alembic_config(fresh_database.sqlalchemy_url), "head")

    with psycopg.connect(fresh_database.psycopg_dsn) as connection:
        unique_constraints = {
            row[0]
            for row in connection.execute(
                "SELECT conname FROM pg_constraint WHERE contype = 'u'"
            ).fetchall()
        }
        assert "uq_workspace_members_workspace_user" in unique_constraints
        assert "users_email_key" in unique_constraints

        enum_labels = {
            row[0]
            for row in connection.execute(
                """
                SELECT e.enumlabel FROM pg_enum e
                JOIN pg_type t ON t.oid = e.enumtypid
                WHERE t.typname = 'workspace_role'
                """
            ).fetchall()
        }
        assert enum_labels == {"OWNER", "ADMIN", "EDITOR", "VIEWER"}

        indexes = {
            row[0]
            for row in connection.execute(
                "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
            ).fetchall()
        }
        assert {
            "ix_workspaces_created_by",
            "ix_workspace_members_workspace_id",
            "ix_workspace_members_user_id",
        } <= indexes

        foreign_keys = {
            row[0]
            for row in connection.execute(
                "SELECT conname FROM pg_constraint WHERE contype = 'f'"
            ).fetchall()
        }
        assert len(foreign_keys) >= 3  # created_by + workspace_id + user_id

        # Tenant-membership uniqueness: same user cannot join a workspace twice.
        connection.execute(
            """
            INSERT INTO users (id, email, is_active, created_at, updated_at)
            VALUES ('11111111-1111-1111-1111-111111111111', 'a@example.com', true, now(), now())
            """
        )
        connection.execute(
            """
            INSERT INTO workspaces (id, name, created_by, created_at, updated_at)
            VALUES (
                '22222222-2222-2222-2222-222222222222',
                'ws',
                '11111111-1111-1111-1111-111111111111',
                now(), now()
            )
            """
        )
        connection.execute(
            """
            INSERT INTO workspace_members (id, workspace_id, user_id, role, joined_at)
            VALUES ('33333333-3333-3333-3333-333333333333', '22222222-2222-2222-2222-222222222222',
                    '11111111-1111-1111-1111-111111111111', 'OWNER', now())
            """
        )
        with pytest.raises(psycopg.errors.UniqueViolation):
            connection.execute(
                """
                INSERT INTO workspace_members (id, workspace_id, user_id, role, joined_at)
                VALUES (
                    '44444444-4444-4444-4444-444444444444',
                    '22222222-2222-2222-2222-222222222222',
                    '11111111-1111-1111-1111-111111111111',
                    'VIEWER', now()
                )
                """
            )
        connection.rollback()  # abort the failed transaction cleanly


def test_downgrade_to_base_removes_schema(fresh_database: FreshDatabase) -> None:
    cfg = _alembic_config(fresh_database.sqlalchemy_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    # Alembic keeps its own bookkeeping table at base; business tables must be gone.
    tables = _public_tables(fresh_database.psycopg_dsn)
    assert not ({"users", "workspaces", "workspace_members"} & tables)


def test_alembic_check_reports_no_model_drift(fresh_database: FreshDatabase) -> None:
    """Proves SQLAlchemy models and the committed migration agree."""
    cfg = _alembic_config(fresh_database.sqlalchemy_url)
    command.upgrade(cfg, "head")
    command.check(cfg)  # raises CommandError if models drifted from migrations
