"""Ingestion job record — tracks the lifecycle of async ingestion jobs.

Each job is linked to a source and records the job kind (pdf, url, text),
its status (pending, processing, completed, failed), serialized payload
and result, and timestamps.  This is the outbox record that M4 writes
and that M5/M6 workers can consume to take further action.
"""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class IngestionJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ingestion_jobs"

    source_id: Mapped[str] = mapped_column(String(36), nullable=False)  # FK to sources.id
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf, url, text
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )  # pending, processing, completed, failed
    payload: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON input parameters
    result: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON output/status
