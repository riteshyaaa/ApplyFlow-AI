import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("applyflow")


def safe_response(request: Request, status: int, code: str, message: str):
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "request_id": getattr(request.state, "request_id", "unavailable")}},
        headers={"Cache-Control": "no-store"},
    )


def register_error_handlers(app: FastAPI):
    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, dict) else {}
        codes = {401: "SESSION_REQUIRED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 413: "REQUEST_TOO_LARGE", 429: "RATE_LIMITED"}
        response = safe_response(request, exc.status_code, detail.get("code", codes.get(exc.status_code, "REQUEST_ERROR")), detail.get("message", "The request could not be completed."))
        if exc.headers and "Retry-After" in exc.headers:
            response.headers["Retry-After"] = exc.headers["Retry-After"]
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Do not echo submitted values, Pydantic context, or document contents.
        return safe_response(request, 422, "INVALID_INPUT", "Check the request fields and try again.")

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.warning("database_unavailable", extra={"request_id": request.state.request_id})
        return safe_response(request, 503, "SERVICE_UNAVAILABLE", "The service is temporarily unavailable. Please try again.")

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        # The exception can contain credentials or private input. Log only its class.
        logger.error("request_failed", extra={"request_id": getattr(request.state, "request_id", None), "error_type": type(exc).__name__})
        return safe_response(request, 500, "INTERNAL_ERROR", "An unexpected error occurred. Please try again.")
