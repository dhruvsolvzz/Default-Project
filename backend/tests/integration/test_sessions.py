"""Session-per-request behavior: independence, rollback and cleanup."""

import uuid

import pytest

from app.api.dependencies import get_db
from app.db.models import User
from app.db.session import SessionLocal

pytestmark = pytest.mark.integration


def _cleanup(email: str) -> None:
    with SessionLocal() as session:
        session.query(User).filter_by(email=email).delete()
        session.commit()


def test_sessions_are_independent(migrated_dev_database) -> None:  # type: ignore[no-untyped-def]
    email = f"session-test-{uuid.uuid4().hex[:8]}@example.com"
    session_one = SessionLocal()
    session_two = SessionLocal()
    try:
        assert session_one is not session_two, "sessions must not be shared"

        user = User(email=email)
        session_one.add(user)
        session_one.commit()

        # A separate session sees the committed row (no shared identity map).
        found = session_two.query(User).filter_by(email=email).one()
        assert found.id == user.id
        assert found.is_active is True  # column default applied on insert
    finally:
        session_one.close()
        session_two.close()
        _cleanup(email)


def test_get_db_rolls_back_uncommitted_work_on_error(migrated_dev_database) -> None:  # type: ignore[no-untyped-def]
    email = f"rollback-test-{uuid.uuid4().hex[:8]}@example.com"
    session_iter = get_db()
    session = next(session_iter)
    try:
        session.add(User(email=email))
        session.flush()  # row exists only inside this transaction

        with pytest.raises(RuntimeError):
            session_iter.throw(RuntimeError("request failed mid-transaction"))

        # get_db must have rolled back: the row must not be visible anywhere.
        with SessionLocal() as check:
            assert check.query(User).filter_by(email=email).count() == 0
    finally:
        _cleanup(email)
