"""Celery configuration and the foundation_ping task (no broker required)."""

from app.workers.celery_app import TASK_QUEUES, celery_app
from app.workers.foundation_tasks import foundation_ping


def test_named_queues_are_configured() -> None:
    assert TASK_QUEUES == ("ingestion", "generation", "maintenance")
    configured = {queue.name for queue in celery_app.conf.task_queues}
    assert configured == set(TASK_QUEUES)
    assert celery_app.conf.task_default_queue in TASK_QUEUES


def test_queues_have_isolated_exchanges_and_routing_keys() -> None:
    # Regression: bare Queue(name) leaves exchange/routing_key empty, silently
    # collapsing every queue onto task_default_exchange (all queues would
    # receive every message).
    for queue in celery_app.conf.task_queues:
        assert queue.exchange.name == queue.name
        assert queue.exchange.type == "direct"
        assert queue.routing_key == queue.name


def test_json_serialization_only() -> None:
    assert set(celery_app.conf.accept_content) == {"json"}
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.result_serializer == "json"


def test_result_backend_disabled() -> None:
    assert celery_app.conf.result_backend is None
    assert celery_app.conf.task_ignore_result is True


def test_foundation_ping_is_registered_and_routed() -> None:
    assert "foundation_ping" in celery_app.tasks
    assert celery_app.conf.task_routes["foundation_ping"]["queue"] == "maintenance"


def test_foundation_ping_returns_fixed_payload() -> None:
    result = foundation_ping.apply(args=("ping",))
    assert result.get() == {"status": "ok", "echo": "ping"}


def test_foundation_ping_is_idempotent() -> None:
    first = foundation_ping.apply(args=("ping",)).get()
    second = foundation_ping.apply(args=("ping",)).get()
    assert first == second
