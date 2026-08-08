"""Mock OTP service with in-memory TTL storage.

For the assessment this is a mock: a single fixed OTP (from settings) is sent.
In production this would integrate with an SMS provider and store a per-mobile
hash in Redis with a short TTL.
"""
from __future__ import annotations

import time

import structlog

from app.config import get_settings

logger = structlog.get_logger(__name__)


class OtpService:
    def __init__(self, mock_otp: str, expiry: int) -> None:
        self._mock_otp = mock_otp
        self._expiry = expiry
        self._issued: dict[str, float] = {}

    def issue(self, mobile_no: str) -> str:
        """Issue a mock OTP for the mobile number and return it."""
        self._issued[mobile_no] = time.time() + self._expiry
        logger.info("otp_issued", mobile=mobile_no[-2:] + "**")
        return self._mock_otp

    def verify(self, mobile_no: str, otp: str) -> bool:
        expiry = self._issued.get(mobile_no)
        if not expiry:
            return False
        if time.time() > expiry:
            self._issued.pop(mobile_no, None)
            return False
        ok = otp == self._mock_otp
        if ok:
            self._issued.pop(mobile_no, None)
        logger.info("otp_verify", mobile=mobile_no[-2:] + "**", ok=ok)
        return ok

    def has_pending(self, mobile_no: str) -> bool:
        expiry = self._issued.get(mobile_no)
        return expiry is not None and time.time() <= expiry


otp_service = OtpService(
    mock_otp=get_settings().mock_otp,
    expiry=get_settings().otp_expiry_seconds,
)

