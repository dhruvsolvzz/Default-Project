"""User entity."""

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


def normalize_email(email: str) -> str:
    """Trim and lowercase an email before storage/uniqueness checks."""
    return email.strip().lower()


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A registered account. `password_hash` stays nullable so an external
    identity provider can be introduced later without a schema change."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    @validates("email")
    def _validate_email(self, _key: str, value: str) -> str:
        return normalize_email(value)

    def __repr__(self) -> str:
        return f"<User {self.id}>"
