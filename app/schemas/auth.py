"""Pydantic schemas for the authentication flow."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


def _normalise_mobile(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) == 11 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10:
        raise ValueError("Mobile number must be 10 digits")
    return digits


class LoginRequest(BaseModel):
    mobile_no: str = Field(..., description="10-digit customer mobile number")

    @field_validator("mobile_no")
    @classmethod
    def clean_mobile(cls, value: str) -> str:
        return _normalise_mobile(value)


class VerifyOtpRequest(BaseModel):
    mobile_no: str = Field(..., description="10-digit customer mobile number")
    otp: str = Field(..., min_length=4, max_length=8)

    @field_validator("mobile_no")
    @classmethod
    def clean_mobile(cls, value: str) -> str:
        return _normalise_mobile(value)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    customer_id: str
    name: str


class ProfileResponse(BaseModel):
    name: str
    mobile_no: str

    class Config:
        json_encoders = {}

