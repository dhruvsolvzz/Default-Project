"""Source entity — user-uploaded or URL-registered content.

Each source belongs to a workspace and a user. The ``status`` field tracks
the lifecycle: ``pending`` → ``processing`` → ``completed`` / ``failed``.
Object storage (MinIO/S3) integration is deferred to M4; M2B stores metadata
and the raw bytes reference so that the status can be set to ``failed`` if
storage is unavailable.
"""

from sqlalchemy import Enum, String, Text, relationship
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SourceVersion, TimestampMixin, UUIDPrimaryKeyMixin


class SourceStatus(Enum):
    """Source content life cycle status."""

    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class Source(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sources"

    user_id: Mapped[str] = mapped_column(
        String(36), nullable=False
    )  # FK to users.id handled via app logic; kept denormalised for fast queries

    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)  # FK to workspaces.id

    type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # "pdf", "youtube", "text", "vtt", "url"

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # For PDF: metadata about the uploaded file
    # For URL: the original URL + SSRF check result
    # For text: character count, etc.
    metadata: Mapped[dict] = mapped_column(Text, nullable=True, default="{}")

    # Optional: parsed/content fields (populated by later milestones)
    # e.g. for PDF: page count, extracted text excerpt; for YouTube: video ID, title
    content_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationship to version history
    versions: Mapped[list["SourceVersion"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
