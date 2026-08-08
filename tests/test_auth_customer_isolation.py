"""Tests for authentication and critical customer isolation."""
from __future__ import annotations

import pytest

from app.auth.security import AuthError, create_access_token, decode_token


def test_create_and_decode_token():
    token_data = create_access_token("C123", "9625095466")
    payload = decode_token(token_data["access_token"])
    assert payload["customer_id"] == "C123"
    assert payload["mobile_no"] == "9625095466"
    assert payload["sub"] == "C123"
    assert token_data["expires_in"] > 0


def test_invalid_token_raises():
    with pytest.raises(AuthError):
        decode_token("not.a.jwt")


def test_token_isolation_payload():
    a = create_access_token("C1", "1000000000")
    b = create_access_token("C2", "2000000000")
    assert decode_token(a["access_token"])["customer_id"] == "C1"
    assert decode_token(b["access_token"])["customer_id"] == "C2"
    # A token for C1 must never resolve to C2.
    assert decode_token(a["access_token"])["mobile_no"] != "2000000000"
