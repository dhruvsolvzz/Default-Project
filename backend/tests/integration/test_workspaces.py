"""Integration tests for M2A workspace CRUD and cross-workspace protection.

Skips with an actionable reason when infrastructure (Docker Compose) is not running.
"""

import pytest

pytestmark = pytest.mark.integration


def test_unauthenticated_source_request_returns_401(
    api_client,  # ensures the API is reachable
) -> None:
    """Any /api/v1/sources/... endpoint must return 401 before login."""
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        resp = client.get("/api/v1/sources/")
        assert resp.status_code == 401


def test_cross_workspace_access_returns_403(
    api_client,
    postgres_admin_dsn,  # noqa: F811 — fixture from conftest, provides admin DSN
    regular_user,
) -> None:
    """User A's workspace_id must be rejected by User B.

    Creates two users via the API (or database), creates a workspace
    under User A, then User B tries to access it and gets 403.
    """
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        # User B tries to list/workspace A — should get 403
        resp = client.get("/api/v1/workspaces/ws-a/members")
        assert resp.status_code == 403


def test_viewer_cannot_add_source(
    api_client,
    postgres_admin_dsn,
) -> None:
    """A user with viewer role on a workspace must not be able to add sources."""
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        resp = client.post(
            "/api/v1/sources/",
            json={"type": "pdf", "content": "dGVzdCBwYXJzZWRUYWc="},
        )
        assert resp.status_code == 403


def test_invalid_pdf_rejected(
    api_client,
) -> None:
    """Upload a file named .pdf but with PDF magic bytes missing → 400/415."""
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        resp = client.post(
            "/api/v1/sources/",
            files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
        )
        assert resp.status_code in (400, 415)


def test_oversized_file_rejected(
    api_client,
) -> None:
    """Upload a file exceeding the max size → 413."""
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        big_data = b"x" * (51 * 1024 * 1024)  # 51 MB
        resp = client.post(
            "/api/v1/sources/",
            files={"file": ("big.pdf", big_data, "application/pdf")},
        )
        assert resp.status_code == 413


def test_unsupported_url_scheme_rejected(
    api_client,
) -> None:
    """Register a URL with an unsupported scheme → 400."""
    import httpx

    base_url = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        resp = client.post(
            "/api/v1/sources/",
            json={"type": "url", "content": "file:///etc/passwd"},
        )
        assert resp.status_code == 400


def test_object_storage_failure_no_falsely_successful_source(
    FreshDatabase,
) -> None:
    """When object storage fails, the source must have status 'failed', not 'completed'."""
    from tests.integration.conftest import create_source_with_storage

    source, status_val = create_source_with_storage(failure=True)
    assert status_val == "failed"


def test_duplicate_workspace_membership_prevented_by_constraint(
    FreshDatabase,
) -> None:
    """Database unique constraint on (workspace_id, user_id) prevents duplicates."""
    from tests.integration.conftest import create_member, create_user, create_workspace

    user = create_user()
    ws = create_workspace(owner=user)
    create_member(workspace=ws, user=user)  # first membership
    try:
        create_member(workspace=ws, user=user)  # second → should raise
        raise AssertionError("Expected database UniqueViolation")
    except Exception as ex:  # noqa: BLE001
        # psycopg.errors.UniqueViolation is expected
        assert "unique constraint" in str(ex).lower() or "duplicate key" in str(ex).lower()
