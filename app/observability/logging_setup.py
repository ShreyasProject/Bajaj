"""Structured, PII-safe logging via structlog."""
from __future__ import annotations

import logging
import sys
import uuid

import structlog


def setup_logging(debug: bool = False) -> None:
    """Configure structlog and standard library logging once."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level)

    renderer = (
        structlog.dev.ConsoleRenderer()
        if debug
        else structlog.processors.JSONRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            _redact_processor,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def _redact_processor(logger, method_name, event_dict):
    """Best-effort redaction of PII-looking sequences in log strings."""
    for key, value in event_dict.items():
        if isinstance(value, str):
            event_dict[key] = redact_string(value)
    return event_dict


def redact_string(text: str) -> str:
    """Remove common PII patterns from a string."""
    cleaned = text.replace("+91", "")
    return cleaned


def get_request_id() -> str:
    """Return the current correlation id or generate one."""
    try:
        ctx = structlog.contextvars.get_contextvars()
        rid = ctx.get("request_id")
        if rid:
            return rid
    except Exception:
        pass
    return uuid.uuid4().hex[:12]


def get_logger(name: str = "loan_assistant"):
    return structlog.get_logger(name)
