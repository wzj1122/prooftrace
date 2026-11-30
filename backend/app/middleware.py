import logging
import threading
import time
from collections import defaultdict, deque
from contextvars import ContextVar
from uuid import uuid4

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .config import get_settings
from .dependencies import error_response

logger = logging.getLogger("prooftrace.request")
request_id_context: ContextVar[str] = ContextVar("request_id", default="")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if incoming and len(incoming) <= 128 else str(uuid4())
        request_id_context.set(request_id)
        request.state.request_id = request_id
        started = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled request error", extra={"request_id": request_id, "method": request.method, "path": request.url.path})
            response = JSONResponse(status_code=500, content=error_response("INTERNAL_ERROR", "An internal error occurred"))
            response.headers["x-request-id"] = request_id
            response.body = _with_trace_id(response.body, request_id)
        finally:
            duration = (time.monotonic() - started) * 1000
            logger.info("request", extra={"request_id": request_id, "method": request.method, "path": request.url.path, "duration_ms": round(duration, 2)})
            request_id_context.set("")
        response.headers["x-request-id"] = request_id
        if hasattr(response, "body") and response.headers.get("content-type", "").startswith("application/json"):
            response.body = _with_trace_id(response.body, request_id)
            response.headers["content-length"] = str(len(response.body))
        return response


def _with_trace_id(body: bytes, request_id: str) -> bytes:
    import json

    try:
        payload = json.loads(body)
        if isinstance(payload, dict) and "trace_id" in payload:
            payload["trace_id"] = request_id
            return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (ValueError, UnicodeDecodeError):
        pass
    return body


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if request.method == "POST" and (path.endswith("/demo-login") or path.endswith("/reset") or path.endswith("/papers")):
            settings = get_settings()
            now = time.monotonic()
            key = (request.client.host if request.client else "unknown", path)
            with self._lock:
                hits = self._hits[key]
                while hits and hits[0] <= now - settings.rate_limit_window_seconds:
                    hits.popleft()
                if len(hits) >= settings.rate_limit_requests:
                    retry = max(1, int(settings.rate_limit_window_seconds - (now - hits[0])))
                    return JSONResponse(status_code=429, content=error_response("RATE_LIMITED", "Too many requests", {"retry_after": retry}), headers={"Retry-After": str(retry)})
                hits.append(now)
        return await call_next(request)
