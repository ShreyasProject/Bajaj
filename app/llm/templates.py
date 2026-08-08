"""Prompt builders for LLM fallback.

Only minimal, required loan fields are ever passed to the LLM. The full
customer record is never sent.
"""
from __future__ import annotations

import json
from datetime import datetime

from app.loan.service import LoanService
from app.models.entities import Customer, LoanRecord

SYSTEM_PROMPT = (
    "You are Bajaj Finserv's trustworthy loan assistant. Answer only based on the "
    "structured customer context provided. Do not invent figures. Be concise, "
    "friendly and accurate. You can also respond in the user's requested language."
)


def _format_date(value) -> str | None:
    if not value:
        return None
    if isinstance(value, datetime) or hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def build_llm_context(
    customer: Customer,
    loan: LoanRecord | None,
    service: LoanService,
) -> dict:
    """Return the minimal structured context used in prompts."""
    ctx = {
        "customer_name": customer.name,
        "number_of_loans": len(customer.loans),
    }
    if loan:
        summary = service.get_payment_summary(customer, loan)
        ctx["loan"] = {
            "lan": loan.lan,
            "loan_amount": loan.loan_amount,
            "principal_amount": loan.principal_amount,
            "interest_rate_percent": round(loan.interest_rate * 100, 2),
            "tenure_months": loan.tenure_months,
            "emi_amount": loan.emi_amount,
            "loan_status": loan.loan_status,
            "loan_type": loan.loan_type,
            "disbursement_date": _format_date(loan.disbursement_date),
            "outstanding_balance": summary["remaining_principal"],
            "remaining_tenure_months": summary["remaining_tenure_months"],
            "paid_principal": summary["principal_paid"],
        }
    return ctx


def build_user_prompt(query: str, context: dict, language: str = "en") -> str:
    payload = {
        "user_question": query,
        "customer_context": context,
        "language": language,
    }
    return json.dumps(payload, ensure_ascii=False)
