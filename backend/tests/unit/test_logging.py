"""Structured JSON logging formatter."""

import json
import logging

from app.core.context import reset_request_id, set_request_id
from app.core.logging import JsonFormatter


def _record(message: str = "hello") -> logging.LogRecord:
    return logging.LogRecord("app.test", logging.INFO, __file__, 1, message, None, None)


def test_json_formatter_emits_valid_json() -> None:
    payload = json.loads(JsonFormatter().format(_record("hello world")))
    assert payload["message"] == "hello world"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "app.test"
    assert "timestamp" in payload


def test_request_id_included_when_bound() -> None:
    token = set_request_id("req-123")
    try:
        payload = json.loads(JsonFormatter().format(_record()))
        assert payload["request_id"] == "req-123"
    finally:
        reset_request_id(token)
    payload = json.loads(JsonFormatter().format(_record()))
    assert "request_id" not in payload


def test_extra_fields_are_flattened() -> None:
    record = _record()
    record.duration_ms = 12.5
    record.status = 200
    payload = json.loads(JsonFormatter().format(record))
    assert payload["duration_ms"] == 12.5
    assert payload["status"] == 200


def test_non_serializable_extra_falls_back_to_repr() -> None:
    record = _record()
    record.weird = object()
    payload = json.loads(JsonFormatter().format(record))
    assert isinstance(payload["weird"], str)
