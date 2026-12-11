"""Application settings loaded from the environment via pydantic-settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration shared by API and worker processes."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Knowledge Studio"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"

    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://knowledge:knowledge@localhost:5432/knowledge_studio"
    database_connect_timeout_seconds: int = 3

    redis_url: str = "redis://localhost:6379/0"

    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "knowledge_studio_chunks"
    secret_key: str = "knowledge-studio-dev-secret"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance (cached, one per process)."""
    return Settings()
