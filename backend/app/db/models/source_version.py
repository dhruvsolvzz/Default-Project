"""Version model for sources — tracks changes over time."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.db.models.source import Source


class SourceVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "source_versions"

    source_id: Mapped[str] = mapped_column(String(36), nullable=False)  # FK to sources.id
    version_num: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    metadata: Mapped[str] = mapped_column(String(500), nullable=True, default="{}")
    changed_by: Mapped[str | None] = mapped_column(
        String(36), nullable=True
    )  # user who triggered the change
    change_description: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Relationship
    source: Mapped[Source] = relationship(back_populates="versions")
