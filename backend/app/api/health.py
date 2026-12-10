"""Liveness and readiness endpoints.

- Liveness: process is running; performs no dependency calls.
- Readiness: mandatory dependencies (PostgreSQL, Redis) are reachable;
  responses expose component names and status only — never URLs or credentials.
"""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.infrastructure.health import ReadinessReport, build_readiness_report

router = APIRouter(tags=["health"])


class LivenessResponse(BaseModel):
    status: str


class ComponentStatusModel(BaseModel):
    name: str
    status: str


class ReadinessResponse(BaseModel):
    status: str
    checks: list[ComponentStatusModel]


@router.get("/health/live", response_model=LivenessResponse)
def liveness() -> LivenessResponse:
    """Process liveness only; no dependency checks."""
    return LivenessResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse}},
)
def readiness(
    response: Response,
    report: ReadinessReport = Depends(build_readiness_report),
) -> ReadinessResponse:
    """Report component-level readiness; 503 if any mandatory dependency is down."""
    healthy = report.healthy
    response.status_code = 200 if healthy else 503
    response.headers["Cache-Control"] = "no-store"
    return ReadinessResponse(
        status="ok" if healthy else "unavailable",
        checks=[
            ComponentStatusModel(name=check.name, status=check.status) for check in report.checks
        ],
    )
