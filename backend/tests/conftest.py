"""Shared test fixtures.

Sets the test environment before any application module is imported, then
provides a fresh FastAPI app + TestClient per test (so dependency overrides
never leak between tests).
"""

import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("LOG_FORMAT", "console")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://knowledge:knowledge@localhost:5432/knowledge_studio",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def app():
    application = create_app()
    yield application
    application.dependency_overrides.clear()


@pytest.fixture()
def client(app):
    # raise_server_exceptions=False: our Exception handler owns the 500 response.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
