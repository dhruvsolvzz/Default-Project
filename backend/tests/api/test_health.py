"""Health endpoints: liveness performs no checks; readiness reports components."""

import json

from app.infrastructure.health import (
    ComponentStatus,
    ReadinessReport,
    build_readiness_report,
)


def test_liveness_never_calls_readiness_checks(client) -> None:
    def _boom() -> None:
        raise AssertionError("liveness must not probe dependencies")

    client.app.dependency_overrides[build_readiness_report] = _boom
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_all_up_returns_200(client) -> None:
    client.app.dependency_overrides[build_readiness_report] = lambda: ReadinessReport(
        healthy=True,
        checks=(
            ComponentStatus(name="postgres", status="up"),
            ComponentStatus(name="redis", status="up"),
        ),
    )
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert {check["name"] for check in body["checks"]} == {"postgres", "redis"}
    assert all(check["status"] == "up" for check in body["checks"])


def test_readiness_dependency_down_returns_503(client) -> None:
    client.app.dependency_overrides[build_readiness_report] = lambda: ReadinessReport(
        healthy=False,
        checks=(
            ComponentStatus(name="postgres", status="up"),
            ComponentStatus(name="redis", status="down"),
        ),
    )
    response = client.get("/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert {check["name"] for check in body["checks"]} == {"postgres", "redis"}
    assert body["checks"][1]["status"] == "down"


def test_readiness_response_never_leaks_connection_details(client) -> None:
    client.app.dependency_overrides[build_readiness_report] = lambda: ReadinessReport(
        healthy=False,
        checks=(ComponentStatus(name="postgres", status="down"),),
    )
    text = client.get("/health/ready").text.lower()
    for secret in ("redis://", "postgresql", "password", "knowledge:knowledge", "localhost"):
        assert secret not in text


def test_readiness_body_is_json_without_details_field(client) -> None:
    client.app.dependency_overrides[build_readiness_report] = lambda: ReadinessReport(
        healthy=True, checks=(ComponentStatus(name="postgres", status="up"),)
    )
    response = client.get("/health/ready")
    body = json.loads(response.text)
    assert set(body) == {"status", "checks"}
    assert response.headers.get("cache-control") == "no-store"
