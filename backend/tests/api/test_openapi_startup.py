"""Application startup, OpenAPI availability and error response shapes."""


def test_openapi_is_available(client) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    assert spec["info"]["title"] == "Knowledge Studio"
    assert "/health/live" in spec["paths"]
    assert "/health/ready" in spec["paths"]


def test_api_v1_prefix_is_mounted(client) -> None:
    # No business routes exist in Milestone 1: the prefix must 404 cleanly,
    # proving the router is mounted without inventing endpoints.
    response = client.get("/api/v1")
    assert response.status_code == 404


def test_unknown_route_returns_stable_error_shape(client) -> None:
    response = client.get("/definitely-not-a-route")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["message"]
    assert error["request_id"]


def test_request_id_header_is_echoed(client) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "probe-42"})
    assert response.headers["x-request-id"] == "probe-42"


def test_unsafe_incoming_request_id_is_replaced(client) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "bad id\twith spaces"})
    request_id = response.headers["x-request-id"]
    assert request_id != "bad id\twith spaces"
    assert request_id.isalnum()
