"""End-to-end readiness against real PostgreSQL and Redis."""

import pytest

pytestmark = pytest.mark.integration


def test_ready_returns_200_when_mandatory_dependencies_are_up(
    client,  # type: ignore[no-untyped-def]
    postgres_admin_dsn,  # type: ignore[no-untyped-def]
    redis_available,  # type: ignore[no-untyped-def]
) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert {check["name"] for check in body["checks"]} == {"postgres", "redis"}
    assert all(check["status"] == "up" for check in body["checks"])


def test_liveness_needs_no_dependencies(client) -> None:  # type: ignore[no-untyped-def]
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
