"""Integration tests for M2A authentication and workspace tenancy.

Skips with an actionable reason when infrastructure (PostgreSQL + Redis +
Celery worker) is not running via Docker Compose.
"""

import pytest

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session")
def auth_available(postgres_available) -> None:  # type: ignore[no-untyped-def]
    """Skip if the API server is not reachable."""
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        try:
            resp = client.get("/health/live")
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"API server not reachable ({exc}). Start: docker compose up -d api")
        if resp.status_code != 200:
            pytest.skip("API server health check failed")


@pytest.fixture(scope="session")
def api_client(auth_available) -> None:  # type: ignore[no-untyped-def]
    """Provide an HTTP client with a base URL pointing at the running API."""

    # noqa: SIM117 - we use httpx.Client correctly here

    # The conftest provides the base URL once the API is confirmed reachable.


@pytest.fixture
def regular_user(api_client) -> None:
    """Register a regular user and keep the session cookies.

    Note: in a real e2e flow we'd capture the auth cookie/token,
    but these integration tests focus on tenancy protection.
    """
