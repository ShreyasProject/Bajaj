"""Customer endpoints (protected)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.auth.security import get_current_customer
from app.database import database
from app.loan.service import LoanService
from app.repositories import SQLiteCustomerRepository
from app.schemas.loan import LoanProfile, to_loan_summary
from app.utils.pii import mask_mobile

router = APIRouter(prefix="/customer", tags=["Customer"])
_repo = SQLiteCustomerRepository(database)
_service = LoanService(_repo)


@router.get("/profile", response_model=LoanProfile)
async def profile(identity: dict = Depends(get_current_customer)):
    customer = _service.get_customer(identity["customer_id"])
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return LoanProfile(
        name=customer.name,
        mobile_no=mask_mobile(customer.mobile_no),
        loans=[to_loan_summary(loan) for loan in customer.loans],
    )
