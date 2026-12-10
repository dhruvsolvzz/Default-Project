"""ASGI middleware: request correlation ID propagation and structured access logs."""

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from app.core.context import reset_request_id, set_request_id

logger = logging.getLogger("app.request")

_REQUEST_ID_HEADER = b"x-request-id"
_SAFE_ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")


def _sanitize_request_id(raw: str | None) -> str | None:
    if raw is None or not 1 <= len(raw) <= 128:
        return None
    return raw if all(char in _SAFE_ID_CHARS for char in raw) else None


class RequestContextMiddleware:
    """Bind a request ID (incoming `X-Request-ID` or a fresh UUID) and log one line
    per HTTP request with method, path, status and duration."""

    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming: str | None = None
        for name, value in scope.get("headers", []):
            if name == _REQUEST_ID_HEADER:
                incoming = value.decode("latin-1", errors="replace")
                break
        request_id = _sanitize_request_id(incoming) or uuid.uuid4().hex
        token = set_request_id(request_id)

        status_code: int | None = None

        async def send_wrapper(message) -> None:  # type: ignore[no-untyped-def]
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                message.setdefault("headers", []).append(
                    (b"x-request-id", request_id.encode("ascii"))
                )
            await send(message)

        started_at = time.perf_counter()
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
            logger.info(
                "request",
                extra={
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "status": status_code,
                    "duration_ms": duration_ms,
                },
            )
            reset_request_id(token)
