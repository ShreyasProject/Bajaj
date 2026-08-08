"""Tests for loan business logic."""
from __future__ import annotations

from app.loan.service import LoanService
from app.repositories.customer_repository import CustomerRepository


class _FakeRepo(CustomerRepository):
    def __init__(self, customer):
        self._c = customer

    def get_by_mobile(self, mobile_no):
        return self._c if self._c.mobile_no == mobile_no else None

    def get_by_customer_id(self, customer_id):
        return self._c if self._c.customer_id == customer_id else None

    def exists(self, mobile_no):
        return self._c.mobile_no == mobile_no


def test_emi(sample_customer):
    svc = LoanService(_FakeRepo(sample_customer))
    loan = sample_customer.primary_loan()
    assert "₹1,345,942" in svc.get_emi(loan)


def test_interest_rate(sample_customer):
    svc = LoanService(_FakeRepo(sample_customer))
    loan = sample_customer.primary_loan()
    assert "9.86%" in svc.get_interest_rate(loan)


def test_status(sample_customer):
    svc = LoanService(_FakeRepo(sample_customer))
    loan = sample_customer.primary_loan()
    assert "Active" in svc.get_loan_status(loan)


def test_remaining_tenure_closed(sample_customer):
    sample_customer.loans[0].loan_status = "Closed"
    svc = LoanService(_FakeRepo(sample_customer))
    loan = sample_customer.primary_loan()
    assert LoanService.compute_remaining_tenure(loan) == 0


def test_payment_summary(sample_customer):
    svc = LoanService(_FakeRepo(sample_customer))
    loan = sample_customer.primary_loan()
    summary = svc.get_payment_summary(sample_customer, loan)
    assert summary["lan"] == "LAN20251602120"
    assert summary["remaining_principal"] > 0
