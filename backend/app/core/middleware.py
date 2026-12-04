import json
import logging
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

logger = logging.getLogger("applyflow")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        result = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "event": record.getMessage(),
        }
        for name in ("request_id", "method", "route", "status", "duration_ms", "error_type", "run_id", "event_type"):
            if hasattr(record, name):
                result[name] = getattr(record, name)
        return json.dumps(result)


def configure_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False


class RequestSafetyMiddleware:
    """Bound request buffering before FastAPI; redact request logging by design."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = str(uuid.uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        started = time.monotonic()
        status_code = 500
        headers = Headers(scope=scope)
        limit = self.max_bytes
        if scope.get("path") == "/api/v1/resumes/upload":
            from backend.app.core.config import get_settings
            limit = get_settings().max_upload_bytes + 32768  # Bounded multipart overhead.
        elif scope.get("path") in {"/api/v1/resumes", "/api/v1/runs"} or scope.get("path", "").endswith("/provide-input"):
            limit = max(limit, 131072)

        async def send_with_headers(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                output = MutableHeaders(scope=message)
                output["X-Request-ID"] = request_id
                output["X-Content-Type-Options"] = "nosniff"
                output["Referrer-Policy"] = "same-origin"
                output["Cache-Control"] = "no-store"
                output["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            await send(message)

        async def reject(status, code, message):
            await JSONResponse({"error": {"code": code, "message": message, "request_id": request_id}}, status_code=status)(scope, receive, send_with_headers)

        try:
            if scope["method"] in {"POST", "PATCH", "PUT", "DELETE"}:
                origin = headers.get("origin")
                if headers.get("sec-fetch-site") == "cross-site" or (
                    origin is not None
                    and (urlsplit(origin).netloc != headers.get("host") or urlsplit(origin).scheme not in {"http", "https"})
                ):
                    return await reject(403, "ORIGIN_REJECTED", "This request must come from the application.")
            length = headers.get("content-length")
            if length:
                try:
                    if int(length) < 0 or int(length) > limit:
                        return await reject(413, "REQUEST_TOO_LARGE", "The request exceeds the allowed size.")
                except ValueError:
                    return await reject(400, "INVALID_LENGTH", "Invalid request length.")
            chunks = []
            size = 0
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                size += len(chunk)
                if size > limit:
                    return await reject(413, "REQUEST_TOO_LARGE", "The request exceeds the allowed size.")
                chunks.append(chunk)
                if not message.get("more_body", False):
                    break
            delivered = False

            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": b"".join(chunks), "more_body": False}
                return await receive()

            await self.app(scope, replay, send_with_headers)
        except Exception as exc:
            logger.error("request_failed", extra={"request_id": request_id, "error_type": type(exc).__name__})
            await reject(500, "INTERNAL_ERROR", "An unexpected error occurred. Please try again.")
        finally:
            # Route templates avoid leaking arbitrary URL path contents.
            route = scope.get("route")
            logger.info("request_completed", extra={
                "request_id": request_id,
                "method": scope["method"],
                "route": getattr(route, "path", "unmatched"),
                "status": status_code,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
            })
