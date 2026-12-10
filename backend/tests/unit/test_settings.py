"""Settings behavior: defaults, environment override, validation."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings


def test_defaults_for_unset_fields() -> None:
    settings = Settings(_env_file=None)
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.qdrant_collection == "knowledge_studio_chunks"
    assert settings.database_connect_timeout_seconds > 0


def test_environment_variable_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:secret@dbhost:5432/knowledge")
    settings = Settings(_env_file=None)
    assert settings.database_url == "postgresql+psycopg://user:secret@dbhost:5432/knowledge"


def test_invalid_log_format_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, log_format="xml")


def test_settings_are_cached_per_process() -> None:
    assert get_settings() is get_settings()
