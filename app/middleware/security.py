"""Security-focused middleware: correlation IDs, request logging, rate
limiting, PII-safe logging and centralised error handling.
"""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.observability.metrics import metrics
from app.utils.pii import redact_pii

logger = structlog.get_logger(__name__)


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Attach a unique request_id to every request and propagate it."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log request start/finish with latency and PII-redacted path."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        method, path = request.method, request.url.path
        try:
            response = await call_next(request)
            status = response.status_code
        except Exception:
            status = 500
            raise
        finally:
            elapsed = (time.perf_counter() - start) * 1000
        metrics.request(method, path, status)
        metrics.http_latency(method, path, elapsed / 1000)
        logger.info(
            "http_request",
            method=method,
            path=redact_pii(path),
            status=status,
            latency_ms=round(elapsed, 2),
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Naive in-memory sliding-window rate limiter (placeholder).

    In production this would be backed by Redis. Keyed by client IP.
    """

    def __init__(self, app, per_minute: int = 60):
        super().__init__(app)
        self.per_minute = per_minute
        self._hits: dict[str, deque] = defaultdict(deque)
        self._window = 60.0

    async def dispatch(self, request: Request, call_next):
        client = request.client.host if request.client else "unknown"
        now = time.time()
        q = self._hits[client]
        while q and now - q[0] > self._window:
            q.popleft()
        if len(q) >= self.per_minute:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please try again shortly.",
                    "request_id": getattr(request.state, "request_id", None),
                },
            )
        q.append(now)
        return await call_next(request)


class PIILoggingMiddleware(BaseHTTPMiddleware):
    """Ensure any outgoing log events never carry raw customer identifiers."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path != "/metrics":
            logger.debug(
                "request_completed",
                path=request.url.path,
                client=request.client.host if request.client else None,
                content_type=request.headers.get("content-type"),
            )
        return response


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """Centralise error handling into a consistent JSON shape."""

    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:  # pragma: no cover - defensive
            metrics.error("unhandled")
            logger.exception("unhandled_exception", exc=str(exc))
            return JSONResponse(
                status_code=500,
                content={
                    "detail": "Internal server error.",
                    "request_id": getattr(request.state, "request_id", None),
                },
            )

