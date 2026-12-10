"""Validation and unhandled errors surface as safe JSON responses."""

from fastapi.testclient import TestClient
from pydantic import BaseModel


def test_validation_error_returns_422_with_safe_details(app, client) -> None:
    class _Body(BaseModel):
        value: int

    def endpoint(body: _Body) -> dict[str, int]:
        return {"value": body.value}

    app.add_api_route("/__test_validation", endpoint, methods=["POST"])
    try:
        response = client.post("/__test_validation", json={"value": "not-an-int"})
    finally:
        app.router.routes = [
            route
            for route in app.router.routes
            if getattr(route, "path", None) != "/__test_validation"
        ]

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["message"] == "Request validation failed."
    assert error["details"]
    assert error["request_id"]
    assert "Traceback" not in response.text


def test_unhandled_exception_returns_500_without_stack_trace(app) -> None:
    def boom() -> None:
        raise RuntimeError("internal detail with password=supersecret")

    app.add_api_route("/__test_boom", boom, methods=["GET"])
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get("/__test_boom")
    finally:
        app.router.routes = [
            route for route in app.router.routes if getattr(route, "path", None) != "/__test_boom"
        ]

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["message"] == "An unexpected error occurred."
    assert "supersecret" not in response.text
    assert "Traceback" not in response.text
