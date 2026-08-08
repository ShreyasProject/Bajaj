"""Authentication endpoints: login, verify OTP, logout."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.otp import otp_service
from app.auth.security import create_access_token, get_current_customer
from app.database import database
from app.repositories import SQLiteCustomerRepository
from app.schemas.auth import LoginRequest, TokenResponse, VerifyOtpRequest
from app.utils.pii import mask_mobile
from app.observability.logging_setup import get_logger

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = get_logger(__name__)
_repo = SQLiteCustomerRepository(database)


@router.post("/login", status_code=200)
async def login(payload: LoginRequest):
    customer = _repo.get_by_mobile(payload.mobile_no)
    if not customer:
        logger.info("login_unknown", mobile=mask_mobile(payload.mobile_no))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mobile number not registered.",
        )
    otp_service.issue(payload.mobile_no)
    logger.info("login_otp_issued", mobile=mask_mobile(payload.mobile_no))
    return {
        "status": "success",
        "message": "OTP sent successfully.",
        "otp": otp_service._mock_otp,  # mock only; remove in production
        "expires_in": otp_service._expiry,
    }


@router.post("/verify-otp", status_code=200)
async def verify_otp(payload: VerifyOtpRequest):
    customer = _repo.get_by_mobile(payload.mobile_no)
    if not customer:
        raise HTTPException(status_code=404, detail="Mobile number not registered.")
    if not otp_service.verify(payload.mobile_no, payload.otp):
        raise HTTPException(status_code=401, detail="Invalid or expired OTP.")
    token_data = create_access_token(customer.customer_id, customer.mobile_no)
    return TokenResponse(
        access_token=token_data["access_token"],
        token_type="bearer",
        expires_in=token_data["expires_in"],
        customer_id=customer.customer_id,
        name=customer.name,
    )


@router.post("/logout", status_code=200)
async def logout(_identity: dict = Depends(get_current_customer)):
    # JWT is stateless; logout is a client-side token discard. In production,
    # add the token jti to a denylist in Redis.
    return {"status": "success", "message": "Logged out successfully."}
