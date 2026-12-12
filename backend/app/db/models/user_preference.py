"""User preference model — stores per-user settings for the Knowledge Studio UI.

Milestone 7: User preferences and reading progress tracking.

Fields:
- user_id: FK to users.id (the account owner)
- theme: "light" | "dark" | "system" — UI theme preference
- font_size: int — base font size for text display (rem units)
- line_height: float — line height multiplier
- auto_scroll: bool — whether auto-scrolling is enabled during reading
- progress: JSON dict mapping source_id → {last_chunk_index, last_read_time, completion_percent}
- updated_at: timestamp of last preference change
"""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(
        String(36), nullable=False
    )  # FK to users.id — one preference row per user

    theme: Mapped[str] = mapped_column(
        String(20), nullable=False, default="system"
    )  # "light", "dark", "system"

    font_size: Mapped[int] = mapped_column(
        String(10), nullable=False, default="16"
    )  # base font size in rem; stored as string for DB flexibility

    line_height: Mapped[float] = mapped_column(
        String(10), nullable=False, default="1.5"
    )  # line height multiplier

    auto_scroll: Mapped[bool] = mapped_column(
        nullable=False, default=False
    )  # auto-scroll during reading

    progress: Mapped[str] = mapped_column(
        Text, nullable=True, default="{}"
    )  # JSON progress map: {source_id: {last_chunk_index, last_read_time, completion_percent}}
