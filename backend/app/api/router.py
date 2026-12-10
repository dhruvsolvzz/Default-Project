"""Versioned API router registry.

Business routers (auth, workspaces, sources, chat, ...) mount on `api_router`
from Milestone 2 onward; the router itself exists from Milestone 1 so the
`/api/v1` contract is established and visible in OpenAPI.
"""

from fastapi import APIRouter

api_router = APIRouter()
