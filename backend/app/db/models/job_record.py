"""Job/outbox record — PostgreSQL-backed job status, the source of truth for
asynchronous job processing (M4+ ingestion workers)."""

from datetime import datetime

from sqlalchemy import String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


class JobRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "job_records"

    source_id: Mapped[str] = mapped_column(String(36), nullable=False)  # FK to sources.id
    kind: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # "ingest", "embed", "summarize", etc.
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )  # "pending", "processing", "completed", "failed"
    payload: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # JSON-serialized job parameters
    result: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # JSON-serialized job result/output
    created_at: Mapped[datetime] = mapped_column(
        Time(timezone=True), nullable=False, default=datetime.now
    )
    started_at: Mapped[datetime | None] = mapped_column(Time(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(Time(timezone=True), nullable=True)
