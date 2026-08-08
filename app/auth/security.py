"""JWT creation/verification and FastAPI dependency guards.

Identity is always derived from the verified JWT, never from the prompt. This
is the foundation of row-level customer isolation.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.repositories import CustomerRepository, SQLiteCustomerRepository
from app.database import database
from app.utils.pii import mask_mobile

_bearer = HTTPBearer(auto_error=False)
_settings = get_settings()
_repo: CustomerRepository = SQLiteCustomerRepository(database)


class AuthError(Exception):
    pass


def create_access_token(customer_id: str, mobile_no: str) -> dict:
    """Issue an access token carrying customer identity in the payload."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=_settings.jwt_expiry_minutes)
    payload = {
        "sub": customer_id,
        "customer_id": customer_id,
        "mobile_no": mobile_no,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    token = jwt.encode(payload, _settings.jwt_secret_key, algorithm=_settings.jwt_algorithm)
    return {
        "access_token": token,
        "expires_in": _settings.jwt_expiry_minutes * 60,
    }


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            _settings.jwt_secret_key,
            algorithms=[_settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Invalid token") from exc


def verify_jwt(credentials) -> dict:
    if credentials is None or credentials.credentials is None:
        raise AuthError("Missing credentials")
    return decode_token(credentials.credentials)


def get_current_customer(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """Validate the JWT and return the decoded identity payload.

    Used as a FastAPI dependency on all protected endpoints.
    """
    try:
        payload = verify_jwt(credentials)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    # Always load the customer fresh from DB by identity from the token.
    cid = payload.get("customer_id")
    if not cid:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    customer = _repo.get_by_customer_id(cid)
    if not customer:
        raise HTTPException(status_code=401, detail="Customer not found")
    # Return the identity object used by downstream services.
    return {
        "customer_id": customer.customer_id,
        "mobile_no": customer.mobile_no,
        "name": customer.name,
        "payload": payload,
    }

