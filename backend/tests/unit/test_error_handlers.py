"""Error handlers produce stable, safe payloads without stack traces."""

import asyncio
import json

from fastapi import Request

from app.core.exceptions import AppError, app_error_handler, unhandled_error_handler


def _request(path: str = "/test") -> Request:
    return Request(
        scope={
            "type": "http",
            "method": "GET",
            "path": path,
            "query_string": b"",
            "headers": [],
            "scheme": "http",
            "server": ("testserver", 80),
        }
    )


def test_app_error_handler_uses_code_and_status() -> None:
    exc = AppError(code="not_found", message="Source not found.", status_code=404)
    response = asyncio.run(app_error_handler(_request(), exc))
    assert response.status_code == 404
    body = json.loads(response.body)
    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"] == "Source not found."


def test_unhandled_error_handler_hides_details() -> None:
    exc = RuntimeError("database password=supersecret leaked")
    response = asyncio.run(unhandled_error_handler(_request(), exc))
    assert response.status_code == 500
    text = response.body.decode()
    assert "supersecret" not in text
    assert "Traceback" not in text
    body = json.loads(text)
    assert body["error"]["code"] == "internal_error"
