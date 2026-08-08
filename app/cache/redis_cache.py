"""Cache backend abstraction.

Uses Redis when available (per settings.redis_enabled / connectivity), and
gracefully falls back to an in-process TTL cache so the project runs even
without a Redis instance running. Cache keys follow customer:<id>:<intent>.
"""
from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod

import structlog

from app.config import get_settings
from app.observability.metrics import metrics

logger = structlog.get_logger(__name__)


class CacheBackend(ABC):
    @abstractmethod
    def get(self, key: str) -> str | None:
        ...

    @abstractmethod
    def set(self, key: str, value: str, ttl: int) -> None:
        ...

    @abstractmethod
    def flush(self) -> None:
        ...


class RedisCache(CacheBackend):
    """Redis-backed cache. Imports redis lazily to keep startup light."""

    def __init__(self, redis_url=None) -> None:
        self._client = None
        self._redis_url = redis_url or get_settings().redis_url
        self._available = False
        try:
            import redis  # type: ignore

            self._client = redis.from_url(self._redis_url, decode_responses=True, socket_connect_timeout=1)
            self._client.ping()
            self._available = True
            logger.info("redis_connected", url=self._redis_url.split("@")[-1])
        except Exception as exc:  # pragma: no cover - depends on infra
            self._client = None
            self._available = False
            logger.warning("redis_unavailable", reason=str(exc))

    @property
    def available(self) -> bool:
        return self._available

    def get(self, key: str) -> str | None:
        if not self._available:
            return None
        try:
            val = self._client.get(key)
            return val
        except Exception:
            return None

    def set(self, key: str, value: str, ttl: int) -> None:
        if not self._available:
            return
        try:
            self._client.set(key, value, ex=ttl)
        except Exception:
            pass

    def flush(self) -> None:
        if self._available:
            try:
                self._client.flushdb()
            except Exception:
                pass


class InMemoryCache(CacheBackend):
    """Fallback in-process cache with TTL expiry."""

    def __init__(self, ttl: int = 300) -> None:
        self._store: dict[str, tuple[float, str]] = {}
        self._ttl = ttl

    def get(self, key: str) -> str | None:
        item = self._store.get(key)
        if not item:
            return None
        expires_at, value = item
        if time.time() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        ttl = ttl or self._ttl
        self._store[key] = (time.time() + ttl, value)

    def flush(self) -> None:
        self._store.clear()


def project_cache_key(customer_id: str, intent: str) -> str:
    return f"customer:{customer_id}:{intent}"


class CacheService:
    """High-level service that wraps a backend and tracks hit/miss metrics."""

    def __init__(self, backend: CacheBackend) -> None:
        self.backend = backend

    def get(self, customer_id: str, intent: str) -> tuple[bool, dict | None]:
        key = project_cache_key(customer_id, intent)
        raw = self.backend.get(key)
        if raw is not None:
            metrics.cache_hit(intent)
            try:
                return True, json.loads(raw)
            except json.JSONDecodeError:
                return True, None
        metrics.cache_miss(intent)
        return False, None

    def set(self, customer_id: str, intent: str, value: dict) -> None:
        key = project_cache_key(customer_id, intent)
        self.backend.set(key, json.dumps(value), get_settings().cache_ttl_seconds)

    def flush(self) -> None:
        self.backend.flush()


def get_cache() -> CacheService:
    """Build the appropriate cache backend based on availability."""
    settings = get_settings()
    if settings.redis_enabled:
        redis_backend = RedisCache()
        if redis_backend.available:
            return CacheService(redis_backend)
        logger.info("using_in_memory_cache_fallback")
    return CacheService(InMemoryCache(ttl=settings.cache_ttl_seconds))

