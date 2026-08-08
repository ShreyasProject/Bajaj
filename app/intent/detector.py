"""Deterministic, rule-based intent classifier.

Designed to run in microseconds and never call the LLM. Supported intents map
onto the deterministic loan service functions. Anything not matched falls back
to a COMPLEX intent that may (optionally) use the LLM.
"""
from __future__ import annotations

import re
from enum import Enum


class Intent(str, Enum):
    EMI = "EMI"
    BALANCE = "BALANCE"
    TENURE = "TENURE"
    STATUS = "STATUS"
    INTEREST = "INTEREST"
    LOAN_AMOUNT = "LOAN_AMOUNT"
    DISBURSEMENT = "DISBURSEMENT"
    PAYMENT_HISTORY = "PAYMENT_HISTORY"
    DPD = "DPD"
    SUMMARY = "SUMMARY"
    PREPAYMENT = "PREPAYMENT"
    PROFILE = "PROFILE"
    COMPLEX = "COMPLEX"


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())


# Priority order: lower index = higher precedence.
PRIORITY = [
    Intent.STATUS,
    Intent.EMI,
    Intent.BALANCE,
    Intent.TENURE,
    Intent.INTEREST,
    Intent.LOAN_AMOUNT,
    Intent.DISBURSEMENT,
    Intent.PAYMENT_HISTORY,
    Intent.DPD,
    Intent.PREPAYMENT,
    Intent.SUMMARY,
    Intent.PROFILE,
]


class IntentDetector:
    """Regex/bag-of-words intent classifier keyed by priority."""

    # Intent -> list of regex patterns (any match counts).
    RULES: dict[Intent, list[re.Pattern]] = {
        Intent.STATUS: [
            re.compile(r"\b(status|is my loan active|active|closed)\b"),
        ],
        Intent.EMI: [
            re.compile(r"\b(emi|monthly installment|monthly instalment|installment|instalment|monthly pay)\b"),
        ],
        Intent.BALANCE: [
            re.compile(r"\b(outstanding balance|balance|amount remaining|left to pay|how much.*(pay|owe))\b"),
        ],
        Intent.TENURE: [
            re.compile(r"\b(tenure|remaining (months|period)|months? (left|remaining)|how (many|much).*(months|tenure|left|remaining))\b"),
        ],
        Intent.INTEREST: [
            re.compile(r"\b(interest|roi|annual rate|interest rate)\b"),
        ],
        Intent.LOAN_AMOUNT: [
            re.compile(r"\b(loan amount|principal|sanctioned|how much did i (borrow|take))\b"),
        ],
        Intent.DISBURSEMENT: [
            re.compile(r"disburs"),
            re.compile(r"\b(start date|when.*(loan )?(taken|started|disbursed))\b"),
        ],
        Intent.PAYMENT_HISTORY: [
            re.compile(r"\b(payment history|repayment history|paid so far|track record|missed payment|repay)\b"),
        ],
        Intent.DPD: [
            re.compile(r"\b(dpd|days past due|delinquen|overdue|default)\b"),
        ],
        Intent.PREPAYMENT: [
            re.compile(r"\b(prepay|pre[- ]pay|early settlement|foreclose|partial payment)\b"),
        ],
        Intent.SUMMARY: [
            re.compile(r"summari"),
            re.compile(r"\b(overview|explain|tell me about my loan|full details|summarize)\b"),
        ],
        Intent.PROFILE: [
            re.compile(r"\b(profile|who am i|my details|my name)\b"),
        ],
    }

    def detect(self, text: str) -> Intent:
        n = _norm(text)
        matched: list[Intent] = []
        for intent in PRIORITY:
            for pattern in self.RULES.get(intent, []):
                if pattern.search(n):
                    matched.append(intent)
                    break
        if not matched:
            return Intent.COMPLEX
        # First match in PRIORITY order wins.
        for intent in PRIORITY:
            if intent in matched:
                return intent
        return Intent.COMPLEX


def detect_intent(text: str) -> Intent:
    return IntentDetector().detect(text)
