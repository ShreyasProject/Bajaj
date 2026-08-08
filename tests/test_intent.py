"""Tests for the deterministic intent classifier."""
from __future__ import annotations

import pytest

from app.intent.detector import Intent, IntentDetector

detector = IntentDetector()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("What is my EMI?", Intent.EMI),
        ("How much is my monthly installment?", Intent.EMI),
        ("What is my outstanding balance?", Intent.BALANCE),
        ("How much balance is remaining?", Intent.BALANCE),
        ("What is my loan status?", Intent.STATUS),
        ("Is my loan active?", Intent.STATUS),
        ("How many months are remaining?", Intent.TENURE),
        ("What is my interest rate?", Intent.INTEREST),
        ("What is my loan amount?", Intent.LOAN_AMOUNT),
        ("When was my loan disbursed?", Intent.DISBURSEMENT),
        ("Do I have any DPD?", Intent.DPD),
        ("Show my payment history", Intent.PAYMENT_HISTORY),
        ("Can I prepay my loan?", Intent.PREPAYMENT),
        ("Summarize my loan", Intent.SUMMARY),
        ("Who am I?", Intent.PROFILE),
        ("Tell me a joke", Intent.COMPLEX),
    ],
)
def test_intent_detection(text, expected):
    assert detector.detect(text) == expected
