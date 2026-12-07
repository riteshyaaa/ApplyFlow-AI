from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from backend.app.api.routes import router
from backend.app.api.workflow_routes import router as workflow_router
from backend.app.api.processing_routes import router as processing_router
from backend.app.api.observation_routes import router as observation_router
from backend.app.api.productivity_routes import router as productivity_router
from backend.app.api.reliability_lab_routes import router as reliability_lab_router
from backend.app.database import productivity_models  # Register additive Phase 5 metadata.
from backend.app.observability.streaming import StreamLimits
from backend.app.core.config import get_settings
from backend.app.core.errors import register_error_handlers
from backend.app.core.middleware import RequestSafetyMiddleware, configure_logging
from backend.app.services.sessions import SessionCreationLimiter


def create_app() -> FastAPI:
    try:
        settings = get_settings()
    except ValidationError:
        # Pydantic's original exception can include input values. Never print it.
        raise RuntimeError("Invalid application configuration. Check required environment settings.") from None
    configure_logging()
    app = FastAPI(
        title="ApplyFlow AI",
        version="0.6.0",
        description="Private evidence-backed analysis and durable workflow observability, with an isolated deterministic reliability lab using fictional samples. No automatic application submission or public publishing.",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        debug=False,
    )
    app.state.session_limiter = SessionCreationLimiter()
    app.state.stream_limits = StreamLimits()
    app.add_middleware(RequestSafetyMiddleware, max_bytes=settings.max_request_bytes)
    register_error_handlers(app)
    app.include_router(router)
    app.include_router(observation_router)
    app.include_router(workflow_router)
    app.include_router(processing_router)
    app.include_router(productivity_router)
    app.include_router(reliability_lab_router)

    @app.get("/", include_in_schema=False)
    def root():
        return JSONResponse({"service": "ApplyFlow AI API", "docs": "/api/docs"})

    return app
