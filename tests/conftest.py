"""Shared pytest fixtures."""
from __future__ import annotations

import pytest


@pytest.fixture
def sample_loan():
    from app.models.entities import LoanRecord

    return LoanRecord(
        lan="LAN20251602120",
        loan_amount=24730000,
        interest_rate=0.0986,
        tenure_months=20,
        principal_amount=5274969,
        loan_type="Loan against securities",
        loan_status="Active",
        disbursement_date="2025-04-01",
        emi_amount=1345942,
    )


@pytest.fixture
def sample_customer(sample_loan):
    from app.models.entities import Customer

    return Customer(
        customer_id="C123",
        mobile_no="9625095466",
        name="Karthik Reddy",
        loans=[sample_loan],
    )
