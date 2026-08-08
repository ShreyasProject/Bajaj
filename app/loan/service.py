"""Loan business logic.

This is the deterministic core of the assistant. All structured data is
retrieved from the repository (SQLite) using identity from the JWT. The LLM is
never used here. Each function returns a plain answer string (or structured
data) that the response engine turns into a final template response.
"""
from __future__ import annotations

from datetime import date

from app.models.entities import Customer, LoanRecord
from app.repositories.customer_repository import CustomerRepository


class LoanService:
    def __init__(self, repo: CustomerRepository) -> None:
        self.repo = repo

    # ------------------------------------------------------------------ #
    # Retrieval helpers
    # ------------------------------------------------------------------ #
    def get_customer(self, customer_id: str) -> Customer | None:
        return self.repo.get_by_customer_id(customer_id)

    def _primary(self, customer: Customer) -> LoanRecord | None:
        return customer.primary_loan()

    # ------------------------------------------------------------------ #
    # Deterministic getters
    # ------------------------------------------------------------------ #
    def get_emi(self, loan: LoanRecord) -> str:
        return f"Your monthly EMI is ₹{loan.emi_amount:,.0f}."

    def get_outstanding_balance(self, loan: LoanRecord) -> str:
        balance = max(
            0.0, loan.principal_amount if loan.principal_amount else loan.loan_amount
        )
        return f"Your outstanding balance is ₹{balance:,.0f}."

    def get_remaining_tenure(self, loan: LoanRecord) -> str:
        remaining = self.compute_remaining_tenure(loan)
        return f"You have {remaining} months of repayment remaining."

    def get_interest_rate(self, loan: LoanRecord) -> str:
        return f"Your annual interest rate is {loan.interest_rate * 100:.2f}%."

    def get_loan_status(self, loan: LoanRecord) -> str:
        return f"Your loan status is {loan.loan_status}."

    def get_loan_amount(self, loan: LoanRecord) -> str:
        return f"Your sanctioned loan amount is ₹{loan.loan_amount:,.0f}."

    def get_disbursement_date(self, loan: LoanRecord) -> str:
        if not loan.disbursement_date:
            return "Disbursement date not available."
        return f"Your loan was disbursed on {loan.disbursement_date}."

    def get_dpd(self, loan: LoanRecord) -> str:
        if loan.dpd_30 or loan.dpd_90:
            return (
                "Your loan has days past due (DPD) markers: "
                f"DPD30={loan.dpd_30 or 'none'}, DPD90={loan.dpd_90 or 'none'}."
            )
        return "Your loan has no overdue (DPD) markers."

    def get_payment_summary(self, customer: Customer, loan: LoanRecord) -> dict:
        """Structured repayment summary (used by templates and LLM context)."""
        principal = (
            loan.principal_amount if loan.principal_amount else loan.loan_amount
        )
        paid = max(0.0, loan.loan_amount - principal)
        remaining = self.compute_remaining_tenure(loan)
        total_emi_paid = self._estimate_total_emi_paid(loan, remaining)
        return {
            "lan": loan.lan,
            "loan_amount": loan.loan_amount,
            "principal_paid": round(paid, 2),
            "remaining_principal": round(principal, 2),
            "total_emi_paid": round(total_emi_paid, 2),
            "emi_amount": loan.emi_amount,
            "tenure_months": loan.tenure_months,
            "remaining_tenure_months": remaining,
            "loan_status": loan.loan_status,
        }

    # ------------------------------------------------------------------ #
    # Calculations
    # ------------------------------------------------------------------ #
    @staticmethod
    def compute_remaining_tenure(loan: LoanRecord) -> int:
        """Estimate months remaining based on elapsed time since disbursement."""
        if loan.loan_status.lower() == "closed":
            return 0
        if not loan.disbursement_date:
            return loan.tenure_months
        try:
            disb = date.fromisoformat(loan.disbursement_date)
        except (TypeError, ValueError):
            return loan.tenure_months
        today = date.today()
        elapsed_months = (today.year - disb.year) * 12 + (today.month - disb.month)
        return max(0, loan.tenure_months - elapsed_months)

    @staticmethod
    def _estimate_total_emi_paid(loan: LoanRecord, remaining: int) -> float:
        paid_months = max(0, loan.tenure_months - remaining)
        return paid_months * loan.emi_amount

