"""FastAPI application factory and entrypoint."""

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware


def create_app() -> FastAPI:
    """Build the FastAPI application with middleware, error handlers and routers."""
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Knowledge Studio backend API (Milestone 1 foundation).",
    )

    application.add_middleware(RequestContextMiddleware)
    register_exception_handlers(application)

    # Health endpoints live at the root; business endpoints under /api/v1.
    application.include_router(health_router)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()
