"""Model invariants that need no database."""

from app.db.models import User, WorkspaceRole, normalize_email


def test_normalize_email() -> None:
    assert normalize_email("  Alice@Example.COM ") == "alice@example.com"


def test_user_email_is_normalized_on_assignment() -> None:
    user = User(email="  Bob@Example.COM ")
    assert user.email == "bob@example.com"


def test_user_is_active_column_defaults_to_true() -> None:
    # Column defaults apply at flush/insert time (verified end-to-end in the
    # integration session tests); here we assert the default is configured.
    assert User.__table__.c.is_active.default.arg is True


def test_workspace_role_values() -> None:
    assert [role.value for role in WorkspaceRole] == ["OWNER", "ADMIN", "EDITOR", "VIEWER"]
