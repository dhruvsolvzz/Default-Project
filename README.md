# Knowledge Studio — Backend

Multi-tenant AI knowledge workspace backend (modular monolith). This repository
currently contains **Milestone 1 (foundation)** only: project scaffolding,
database schema, health endpoints, Celery wiring, tests and local infrastructure.
No authentication, uploads, embeddings, chat or frontend yet.

## Stack

- Python 3.12, `uv` for dependencies, FastAPI + Uvicorn, Pydantic v2
- PostgreSQL 16 (source of truth), SQLAlchemy 2.x (sync), Alembic migrations
- Celery 5 with Redis broker (`ingestion`, `generation`, `maintenance` queues, JSON only, no result backend)
- Qdrant (running in Compose, unused until Milestone 4)
- Ruff for lint/format, pytest for tests

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/) (installs the pinned Python 3.12 automatically)
- Docker Desktop with Compose

## Setup (fresh checkout)

```bash
# 1. Python dependencies (creates .venv from uv.lock)
cd backend
uv sync

# 2. Local settings (optional; the defaults work with the Compose credentials)
copy .env.example .env
```

## Start local infrastructure

From the repository root:

```bash
docker compose up -d --build
docker compose ps
```

Services (all ports bound to `127.0.0.1` only):

| Service   | Port                     | Purpose                       |
| --------- | ------------------------ | ----------------------------- |
| `api`     | `127.0.0.1:8000`         | FastAPI application           |
| `postgres`| `127.0.0.1:5432`         | PostgreSQL 16                 |
| `redis`   | `127.0.0.1:6379`         | Redis 7 (Celery broker)       |
| `qdrant`  | `127.0.0.1:6333-6334`    | Qdrant (unused in M1)         |
| `worker`  | —                        | Celery worker                 |

Inside containers the API and worker reach infrastructure by service DNS names
(`postgres`, `redis`, `qdrant`), never `localhost`.

## Migrations

```bash
cd backend
uv run alembic upgrade head      # apply migrations
uv run alembic current           # show current revision (0001_initial)
uv run alembic check             # verify models and migrations agree
```

## Run the API

Container (production-like, used by the tests' health checks):

```bash
docker compose up -d api
```

Host (hot reload, avoids clashing with the container on port 8000):

```bash
cd backend
uv run uvicorn app.main:app --reload --port 8001
```

OpenAPI docs: <http://127.0.0.1:8001/docs> (or `:8000/docs` in the container).

## Run the Celery worker

Container:

```bash
docker compose up -d worker
docker compose logs -f worker
```

Host:

```bash
cd backend
uv run celery -A app.workers.celery_app worker --loglevel=INFO
```

Verify the worker responds:

```bash
uv run celery -A app.workers.celery_app inspect ping
```

## Health endpoints

- `GET /health/live` — process liveness only, no dependency calls.
- `GET /health/ready` — checks PostgreSQL and Redis; returns `200` with a
  component-level status only when both are up, `503` otherwise.

```bash
curl http://127.0.0.1:8000/health/live
curl http://127.0.0.1:8000/health/ready
```

## Tests

```bash
cd backend
uv run pytest                      # full suite (unit + API + integration)
uv run pytest tests/unit tests/api # fast subset, no infrastructure needed
```

Integration tests need the Compose stack running (`postgres`, `redis`,
`worker`); they skip with an actionable message when infrastructure is down.

## Lint

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
```

## Stop everything

```bash
docker compose down        # stop containers (keeps data volumes)
docker compose down -v     # stop and delete data volumes
```

## Project layout

```
backend/
  app/
    main.py                # application factory
    api/                   # routers (/api/v1 prefix, health routes)
    core/                  # settings, logging, middleware, errors
    db/                    # engine/session, models (users, workspaces, members)
    infrastructure/        # readiness checks (Postgres, Redis)
    workers/               # Celery app, foundation_ping task
  alembic/                 # migrations (versions/0001_initial.py)
  tests/                   # unit / api / integration suites
docker-compose.yml         # postgres, redis, qdrant, api, worker
```

## Notes

- **No secrets are committed.** `.env` is gitignored; `.env.example` holds
  placeholders/defaults for local development only.
- **MinIO is intentionally absent** from Compose: the official `minio/minio`
  image is no longer publicly pullable, and object storage is not required
  until Milestone 3 (documented deviation from the brief).
- Celery has **no result backend**: job status will live in PostgreSQL tables
  from Milestone 3 onward; `foundation_ping` proves connectivity only.
