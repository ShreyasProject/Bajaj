"""PII-safe redaction utilities for logging.

Mobile numbers, loan account numbers (LAN) and customer identifiers must never
appear in plaintext in logs. These helpers mask them while preserving enough
structure for operators to correlate events.
"""
from __future__ import annotations

import re

_MOBILE_RE = re.compile(r"\b(\d{2})(\d{2})(\d{3})(\d{3})\b")
_LAN_RE = re.compile(r"\b(LAN\d{11})\b", re.IGNORECASE)
_NAME_RE = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b")


def mask_mobile(mobile: str | None) -> str:
    if not mobile:
        return ""
    return _MOBILE_RE.sub(r"\1****\3\4", mobile)


def mask_lan(lan: str | None) -> str:
    if not lan:
        return ""
    return _LAN_RE.sub(lambda m: "LAN" + "*" * 6 + m.group(0)[-4:], lan)


def mask_person(name: str | None) -> str:
    if not name:
        return ""
    parts = name.split()
    if not parts:
        return name
    masked = [parts[0]] + [p[0] + "***" for p in parts[1:]]
    return " ".join(masked)


def redact_pii(text: str) -> str:
    """Best-effort scrub of common PII patterns from a log string."""
    return _MOBILE_RE.sub(r"\1****\3\4", text)


def register_log_processors() -> None:
    """No-op helper retained as an extension point for structlog processors."""
    return None

