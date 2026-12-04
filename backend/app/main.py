from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from backend.app.api.routes import router
from backend.app.api.workflow_routes import router as workflow_router
from backend.app.api.processing_routes import router as processing_router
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
        version="0.3.0",
        description="Phase 3 evidence-based resume/job analysis with explicit live AI or deterministic test mode. Historical synthetic workflows remain available. No SSE, tracker or public reliability lab.",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        debug=False,
    )
    app.state.session_limiter = SessionCreationLimiter()
    app.add_middleware(RequestSafetyMiddleware, max_bytes=settings.max_request_bytes)
    register_error_handlers(app)
    app.include_router(router)
    app.include_router(workflow_router)
    app.include_router(processing_router)

    @app.get("/", include_in_schema=False)
    def root():
        return JSONResponse({"service": "ApplyFlow AI API", "docs": "/api/docs"})

    return app
