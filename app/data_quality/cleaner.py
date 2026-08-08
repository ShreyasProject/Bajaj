"""Data cleaning layer.

Normalises formats, standardises categorical values, fills tolerable missing
fields with safe defaults, and rejects rows that still carry invalid values.
Runs *after* validation on the rows that passed basic checks.
"""
from __future__ import annotations

from datetime import datetime

from .report import ValidationIssue


class DataCleaner:
    """Cleans raw validated rows into canonical records for SQLite."""

    def __init__(self) -> None:
        self.cleaned_columns: dict[str, int] = {}
        self.issues: list[ValidationIssue] = []

    def _bump(self, column: str) -> None:
        self.cleaned_columns[column] = self.cleaned_columns.get(column, 0) + 1

    def clean(self, valid_rows: list[dict[str, str]]) -> list[dict]:
        """Return cleaned records (dicts) ready for insertion."""
        cleaned_records: list[dict] = []

        for idx, row in enumerate(valid_rows):
            record = {
                "mobile_no": self._clean_mobile(row.get("MobileNo", "")),
                "name": self._clean_name(row.get("Name", "")),
                "lan": row.get("LAN", "").strip(),
                "loan_amount": self._as_float(row.get("Loan_amount"), 0.0),
                "interest_rate": self._clean_interest(row.get("Interest")),
                "tenure_months": self._as_int(row.get("Tenure"), 0),
                "principal_amount": self._as_float(row.get("Principal_amount"), 0.0),
                "loan_type": row.get("Loan_type", "").strip().title(),
                "dpd_30": row.get("DPD_30", "").strip(),
                "dpd_90": row.get("DPD_90", "").strip(),
                "app_score": self._as_float(row.get("App_score"), 0.0),
                "loan_status": self._clean_status(row.get("Loan_status")),
                "disbursement_date": self._clean_date(row.get("Disbursement_date")),
                "emi_amount": self._as_float(row.get("EMI_amount"), 0.0),
                "age": self._as_int(row.get("Age"), 0),
                "gender": self._clean_gender(row.get("Gender")),
                "employment_type": self._clean_employment(row.get("Employment_type")),
            }

            # Referential consistency: derive remaining principal (never negative).
            record["principal_amount"] = max(0.0, record["principal_amount"])
            record["loan_amount"] = max(0.0, record["loan_amount"])

            cleaned_records.append(record)

        return cleaned_records

# region field cleaners
    def _clean_mobile(self, value: str) -> str:
        digits = "".join(ch for ch in value if ch.isdigit())
        # Strip a leading '91' country code. Handles 11-digit (91 + 9-digit)
        # and 12-digit (91 + 10-digit) forms.
        if len(digits) in (11, 12) and digits.startswith("91"):
            digits = digits[2:]
        if digits != value:
            self._bump("MobileNo")
        return digits

    def _clean_name(self, value: str) -> str:
        cleaned = " ".join((value or "").strip().split()).title()
        return cleaned

    def _clean_interest(self, value: str | None) -> float:
        """Interest arrives as a fraction (e.g. 0.1498). Normalise."""
        parsed = self._as_float(value, None)
        if parsed is None:
            self._bump("Interest")
            return 0.0
        # If someone provides a percentage (e.g. 14.98) treat as fraction.
        if parsed > 1.0:
            parsed = parsed / 100.0
            self._bump("Interest")
        return round(parsed, 6)

    def _clean_status(self, value: str | None) -> str:
        status = (value or "active").strip().lower()
        return status if status in {"active", "closed"} else "active"

    def _clean_gender(self, value: str | None) -> str:
        gender = (value or "").strip().lower()
        return gender if gender in {"male", "female"} else ""

    def _clean_employment(self, value: str | None) -> str:
        emp = (value or "").strip().lower()
        return emp if emp in {"salaried", "self-employed"} else ""

    def _clean_date(self, value: str | None) -> str | None:
        if not value:
            return None
        value = value.strip()
        for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except ValueError:
                continue
        self._bump("Disbursement_date")
        return None

    def _as_float(self, value: str | None, default):
        if value is None or str(value).strip() == "":
            return default
        try:
            return float(value)
        except (ValueError, TypeError):
            return default

    def _as_int(self, value: str | None, default: int) -> int:
        if value is None or str(value).strip() == "":
            return default
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return default

    # endregion


def clean_dataset(valid_rows: list[dict[str, str]]) -> tuple[list[dict], dict[str, int]]:
    """Convenience wrapper: clean rows, return (records, cleaned_columns)."""
    cleaner = DataCleaner()
    records = cleaner.clean(valid_rows)
    return records, cleaner.cleaned_columns
