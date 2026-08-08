"""Deterministic template response engine.

Maps an intent + structured loan data to a final natural-language answer with
zero token usage. This is the layer that guarantees deterministic intents never
reach the LLM.
"""
from __future__ import annotations

from app.intent.detector import Intent
from app.loan.service import LoanService
from app.models.entities import Customer, LoanRecord


def build_template_answer(
    intent: Intent,
    customer: Customer,
    loan: LoanRecord | None,
    service: LoanService,
) -> str:
    if loan is None:
        return "No active loan account found for this customer."

    if intent == Intent.EMI:
        return service.get_emi(loan)
    if intent == Intent.BALANCE:
        return service.get_outstanding_balance(loan)
    if intent == Intent.TENURE:
        return service.get_remaining_tenure(loan)
    if intent == Intent.STATUS:
        return service.get_loan_status(loan)
    if intent == Intent.INTEREST:
        return service.get_interest_rate(loan)
    if intent == Intent.LOAN_AMOUNT:
        return service.get_loan_amount(loan)
    if intent == Intent.DISBURSEMENT:
        return service.get_disbursement_date(loan)
    if intent == Intent.DPD:
        return service.get_dpd(loan)
    if intent == Intent.PAYMENT_HISTORY:
        summary = service.get_payment_summary(customer, loan)
        return (
            f"Your loan of ₹{summary['loan_amount']:,.0f} has ₹"
            f"{summary['remaining_principal']:,.0f} outstanding. You have paid off "
            f"₹{summary['principal_paid']:,.0f} of principal. "
            f"Your monthly EMI is ₹{loan.emi_amount:,.0f}."
        )
    if intent == Intent.PROFILE:
        return f"You are {customer.name}. Your registered mobile number is {customer.mobile_no}."
    # SUMMARY and others fall back to deterministic local summary.
    if intent in (Intent.SUMMARY, Intent.COMPLEX):
        summary = service.get_payment_summary(customer, loan)
        return (
            f"Your {loan.loan_type} loan (LAN {loan.lan}) of ₹{loan.loan_amount:,.0f} "
            f"is currently {loan.loan_status}. Monthly EMI is ₹{loan.emi_amount:,.0f}, "
            f"interest rate is {loan.interest_rate*100:.2f}% over {loan.tenure_months} months. "
            f"Outstanding principal is ₹{summary['remaining_principal']:,.0f}."
        )

    return "I'm not sure how to answer that yet."
