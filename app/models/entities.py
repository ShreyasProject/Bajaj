"""Domain entities for the loan assistant.

These are plain dataclasses decoupled from both the database and the API layer.
They represent the structured customer and loan information that the assistant
retrieves deterministically.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class LoanRecord:
    """A single loan account for a customer."""

    lan: str
    loan_amount: float
    interest_rate: float  # expressed as a fraction, e.g. 0.1498 => 14.98%
    tenure_months: int
    principal_amount: float
    loan_type: str
    dpd_30: str = ""
    dpd_90: str = ""
    app_score: float = 0.0
    loan_status: str = "Active"
    disbursement_date: date | None = None
    emi_amount: float = 0.0
    age: int = 0
    gender: str = ""
    employment_type: str = ""


def _date_key(value: str | None):
    """Return a sortable key for a date stored as an ISO string or date."""
    if not value:
        return date.min
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return date.min


@dataclass
class Customer:
    """A customer identified by their mobile number."""

    customer_id: str
    mobile_no: str
    name: str
    loans: list[LoanRecord] = field(default_factory=list)

    def active_loans(self) -> list[LoanRecord]:
        return [loan for loan in self.loans if loan.loan_status.lower() == "active"]

    def primary_loan(self) -> LoanRecord | None:
        """Return the primary active loan, else the most recently disbursed."""
        active = self.active_loans()
        if active:
            # Prefer the largest active loan as the primary answer source.
            return max(active, key=lambda loan: loan.loan_amount)
        if self.loans:
            return max(self.loans, key=lambda loan: _date_key(loan.disbursement_date))
        return None
