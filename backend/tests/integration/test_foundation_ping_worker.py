"""End-to-end proof that a real Celery worker consumes and executes foundation_ping.

The assertion is based on the worker's own task-succeeded event: it carries the
dispatched task id and the fixed payload, so it can only be published by a
worker after foundation_ping actually ran.

The subscriber is a plain Redis PSUBSCRIBE rather than celery.events.EventReceiver
because EventReceiver's consumer setup (connect -> declare -> subscribe) takes
4-13s in this stack, and events published before its subscription exists are
silently lost. Here we wait for the psubscribe acknowledgement before dispatching,
which makes the ordering deterministic.

Skips with an actionable reason when the broker or worker is not running.
"""

import ast
import base64
import json
import time

import pytest
import redis

from app.core.config import get_settings
from app.workers.celery_app import celery_app
from app.workers.foundation_tasks import foundation_ping

pytestmark = pytest.mark.integration

EVENT_WAIT_SECONDS = 15.0  # worker may batch/flush events a few seconds late


@pytest.fixture(scope="session")
def worker_available(redis_available) -> None:  # type: ignore[no-untyped-def]
    try:
        replies = celery_app.control.ping(timeout=3)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(
            f"Celery broker/worker not reachable ({type(exc).__name__}). "
            "Start: docker compose up -d redis worker"
        )
    if not replies:
        pytest.skip("No Celery worker replied to ping. Start: docker compose up -d worker")


def _events_from_message(message: dict) -> list[dict]:
    """Decode one Redis pub/sub message into celery event dicts.

    Celery publishes events as kombu message envelopes whose body is a
    base64-encoded JSON payload: either a single event dict or a batch list.
    """
    raw = message.get("data")
    if isinstance(raw, bytes):
        raw = raw.decode()
    envelope = json.loads(raw)
    body = envelope.get("body", envelope)
    if isinstance(body, str):
        try:
            body = json.loads(base64.b64decode(body).decode())
        except (ValueError, TypeError):
            body = json.loads(body)
    return body if isinstance(body, list) else [body]


def test_worker_executes_foundation_ping(worker_available, redis_available) -> None:  # type: ignore[no-untyped-def]
    client = redis.Redis.from_url(get_settings().redis_url)
    pubsub = client.pubsub(ignore_subscribe_messages=False)
    pubsub.psubscribe("*")

    # Wait until the server confirms the subscription: events published before
    # this point would be invisible to us.
    ack = pubsub.get_message(timeout=5)
    assert ack is not None and ack["type"] == "psubscribe", (
        "redis did not confirm the pub/sub subscription; "
        "check that redis is reachable at the configured URL"
    )

    result = foundation_ping.delay("integration-check")

    deadline = time.monotonic() + EVENT_WAIT_SECONDS
    matched: dict | None = None
    while time.monotonic() < deadline and matched is None:
        message = pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
        if message is None:
            continue
        for event in _events_from_message(message):
            if event.get("type") == "task-succeeded" and event.get("uuid") == result.task_id:
                matched = event
                break

    pubsub.close()
    client.close()

    assert matched is not None, (
        f"worker did not report success for task {result.task_id} within "
        f"{EVENT_WAIT_SECONDS}s; check `docker compose logs worker`"
    )
    # Celery events carry the result as a Python repr string, not JSON.
    assert ast.literal_eval(matched.get("result", "")) == {
        "status": "ok",
        "echo": "integration-check",
    }
