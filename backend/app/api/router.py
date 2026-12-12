"""Versioned API router registry.

Business routers (auth, workspaces, sources, ingest, chat, preferences) mount on `api_router`
from Milestone 2 onward; the router itself exists from Milestone 1 so the
`/api/v1` contract is established and visible in OpenAPI.
"""

from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.ingest import router as ingest_router
from app.api.v1.preferences import router as preferences_router
from app.api.v1.sources import router as sources_router
from app.api.v1.summaries import router as summaries_router
from app.api.v1.workspaces import router as workspaces_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(workspaces_router)
api_router.include_router(ingest_router)
api_router.include_router(sources_router)
api_router.include_router(summaries_router)
api_router.include_router(preferences_router)
