"""Pydantic schemas for loan query requests and standard responses."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.entities import LoanRecord


class ChatQuery(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    language: str = Field("en", max_length=8)


class StandardResponse(BaseModel):
    answer: str
    intent: str
    latency_ms: int
    token_usage: int
    request_id: str
    cache_hit: bool = False
    source: str = "deterministic"


class LoanSummary(BaseModel):
    lan: str
    loan_amount: float
    emi_amount: float
    interest_rate_percent: float
    tenure_months: int
    loan_status: str
    loan_type: str
    disbursement_date: str
    outstanding_balance: float
    principal_amount: float


class PaymentSummary(BaseModel):
    lan: str
    loan_amount: float
    principal_paid: float
    remaining_principal: float
    total_emi_paid: float
    emi_amount: float
    tenure_months: int
    remaining_tenure_months: int
    loan_status: str


class LoanProfile(BaseModel):
    name: str
    mobile_no: str
    loans: list[LoanSummary]


def _format_date(value) -> str:
    if not value:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def to_loan_summary(loan: LoanRecord) -> dict[str, Any]:
    return {
        "lan": loan.lan,
        "loan_amount": loan.loan_amount,
        "emi_amount": loan.emi_amount,
        "interest_rate_percent": round(loan.interest_rate * 100, 2),
        "tenure_months": loan.tenure_months,
        "loan_status": loan.loan_status,
        "loan_type": loan.loan_type,
        "disbursement_date": _format_date(loan.disbursement_date),
        "outstanding_balance": max(0.0, loan.principal_amount),
        "principal_amount": loan.principal_amount,
    }

