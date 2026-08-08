"""Prometheus observability metrics.

Tracks API latency, database latency, cache hit rate, token usage,
authentication failures, request counts and error rates.
"""
from __future__ import annotations

import time
from threading import Lock

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST,
)

REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
AUTH_FAILURES = Counter(
    "auth_failures_total", "Total authentication failures", ["reason"]
)
CACHE_HITS = Counter("cache_hits_total", "Total cache hits", ["intent"])
CACHE_MISSES = Counter("cache_misses_total", "Total cache misses", ["intent"])
ERR_COUNT = Counter("error_total", "Total handled errors", ["component"])
LLM_CALLS = Counter("llm_calls_total", "Total LLM calls", ["provider"])
TOKEN_USAGE = Counter("llm_tokens_total", "Total tokens consumed")
DB_QUERIES = Counter("db_queries_total", "Total database queries")
HTTP_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)
DB_LATENCY = Histogram("db_query_duration_seconds", "DB query latency", ["query"])

# Simple in-process gauge for cache hit ratio
_cache_total = {"hits": 0.0, "misses": 0.0}
_lock = Lock()


class Metrics:
    """Facade around Prometheus metrics for clean imports."""

    @staticmethod
    def request(method: str, path: str, status: int) -> None:
        REQUEST_COUNT.labels(method=method, path=path, status=status).inc()

    @staticmethod
    def auth_failure(reason: str) -> None:
        AUTH_FAILURES.labels(reason=reason).inc()

    @staticmethod
    def cache_hit(intent: str) -> None:
        CACHE_HITS.labels(intent=intent).inc()
        with _lock:
            _cache_total["hits"] += 1

    @staticmethod
    def cache_miss(intent: str) -> None:
        CACHE_MISSES.labels(intent=intent).inc()
        with _lock:
            _cache_total["misses"] += 1

    @staticmethod
    def error(component: str) -> None:
        ERR_COUNT.labels(component=component).inc()

    @staticmethod
    def llm_call(provider: str, tokens: int = 0) -> None:
        LLM_CALLS.labels(provider=provider).inc()
        if tokens:
            TOKEN_USAGE.inc(tokens)

    @staticmethod
    def db_query() -> None:
        DB_QUERIES.inc()

    @staticmethod
    def http_latency(method: str, path: str, seconds: float) -> None:
        HTTP_LATENCY.labels(method=method, path=path).observe(seconds)

    @staticmethod
    def db_latency(query: str, seconds: float) -> None:
        DB_LATENCY.labels(query=query).observe(seconds)

    @staticmethod
    def cache_hit_ratio() -> float:
        with _lock:
            total = _cache_total["hits"] + _cache_total["misses"]
            if total == 0:
                return 0.0
            return round(_cache_total["hits"] / total, 4)


metrics = Metrics()


def render_metrics() -> tuple[bytes, str]:
    """Return prometheus-formatted metrics."""
    body = generate_latest()
    return body, CONTENT_TYPE_LATEST

