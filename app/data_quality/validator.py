"""Data validation layer.

Checks schema conformance, missing values, duplicates, types, ranges and
required fields before any data is written to SQLite. Invalid rows are flagged
and rejected; valid rows proceed to the cleaning step.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .report import DataQualityReport, ValidationIssue

# Canonical schema: column name -> (position, type, required)
SCHEMA = {
    "MobileNo": (0, "mobile", True),
    "Name": (1, "str", True),
    "LAN": (5, "string_id", True),
    "Loan_amount": (6, "float", True),
    "Interest": (7, "float", True),
    "Tenure": (8, "int", True),
    "Principal_amount": (9, "float", False),
    "Loan_type": (10, "str", False),
    "DPD_30": (11, "str", False),
    "DPD_90": (12, "str", False),
    "App_score": (13, "float", False),
    "Loan_status": (16, "str", True),
    "Disbursement_date": (17, "date", True),
    "EMI_amount": (18, "float", True),
    "Age": (19, "int", False),
    "Gender": (20, "str", False),
    "Employment_type": (21, "str", False),
}

# Business ranges (fintech-sensible bounds)
RANGES = {
    "Loan_amount": (0, 1_000_000_000),
    "Principal_amount": (0, 1_000_000_000),
    # Interest stored as fraction (e.g. 0.1498); allow percentages up to 100
    # during validation because the cleaner normalises >1.0 to a fraction.
    "Interest": (0.0, 100.0),
    "Tenure": (1, 600),  # months
    "EMI_amount": (0, 1_000_000_000),
    "App_score": (0.0, 100.0),
    "Age": (18, 100),
}

VALID_STATUSES = {"active", "closed"}
VALID_GENDERS = {"male", "female", ""}
VALID_EMPLOYMENT = {"salaried", "self-employed", ""}


@dataclass
class ValidationResult:
    """Outcome of validating a dataset."""

    valid_rows: list[dict[str, str]] = field(default_factory=list)
    report: DataQualityReport = field(default_factory=DataQualityReport)


def _parse_int(value: str) -> int | None:
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def _parse_float(value: str) -> float | None:
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _parse_date(value: str) -> str | None:
    if not value:
        return None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _issue(row_idx, col, code, message, severity="error") -> ValidationIssue:
    return ValidationIssue(
        row_index=row_idx,
        column=col,
        code=code,
        message=message,
        severity=severity,
    )


class DataValidator:
    """Validates a list of raw CSV rows (each as a list of strings)."""

    def __init__(self, schema: dict | None = None, ranges: dict | None = None):
        self.schema = schema or SCHEMA
        self.ranges = ranges or RANGES

    def validate(self, rows: list[list[str]]) -> ValidationResult:
        result = ValidationResult()
        report = result.report
        report.total_rows = len(rows)

        seen_lans: set[str] = set()

        for idx, raw in enumerate(rows):
            row_issues: list[ValidationIssue] = []
            row: dict[str, str] = {}

            # -- schema / width check --
            if len(raw) < 22:
                row_issues.append(
                    _issue(
                        idx,
                        None,
                        "schema_width",
                        f"Row has {len(raw)} columns; expected at least 22.",
                    )
                )
                report.add_issue(row_issues[-1])
                report.rejected_rows += 1
                continue

            # -- required fields + type/range checks --
            skip = False
            for col, (pos, typ, required) in self.schema.items():
                value = raw[pos].strip() if pos < len(raw) else ""
                row[col] = value

                if required and value == "":
                    row_issues.append(
                        _issue(
                            idx,
                            col,
                            "missing_required",
                            f"Required field '{col}' is empty.",
                        )
                    )
                    skip = True
                    continue

                if value == "":
                    continue  # optional field missing -> no type check

                # type + range validation
                if typ == "mobile":
                    digits = "".join(ch for ch in value if ch.isdigit())
                    # Accept 10 digits, or 11/12 digits with a 91 India prefix
                    # (cleaned later); anything else is invalid.
                    if not (len(digits) == 10 or
                            (len(digits) in (11, 12) and digits.startswith("91"))):
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "out_of_range",
                                f"'{col}' must be a valid 10-digit mobile, got '{value}'.",
                            )
                        )
                        skip = True
                elif typ == "int":
                    parsed = _parse_int(value)
                    if parsed is None:
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "type_error",
                                f"'{col}' expected integer, got '{value}'.",
                            )
                        )
                        skip = True
                    elif col in self.ranges:
                        lo, hi = self.ranges[col]
                        if not (lo <= parsed <= hi):
                            row_issues.append(
                                _issue(
                                    idx,
                                    col,
                                    "out_of_range",
                                    f"'{col}'={parsed} out of range [{lo}, {hi}].",
                                )
                            )
                            skip = True
                elif typ == "float":
                    parsed = _parse_float(value)
                    if parsed is None:
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "type_error",
                                f"'{col}' expected number, got '{value}'.",
                            )
                        )
                        skip = True
                    elif col in self.ranges:
                        lo, hi = self.ranges[col]
                        if not (lo <= parsed <= hi):
                            row_issues.append(
                                _issue(
                                    idx,
                                    col,
                                    "out_of_range",
                                    f"'{col}'={parsed} out of range [{lo}, {hi}].",
                                )
                            )
                            skip = True
                elif typ == "date":
                    if _parse_date(value) is None:
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "type_error",
                                f"'{col}' has invalid date format '{value}'.",
                            )
                        )
                        skip = True
                elif typ == "string_id":
                    if not value.startswith("LAN"):
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "format_error",
                                f"LAN '{value}' must start with 'LAN'.",
                            )
                        )
                elif typ == "str":
                    lowered = value.lower()
                    if col == "Loan_status" and lowered not in VALID_STATUSES:
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "invalid_value",
                                f"Loan_status '{value}' not in {sorted(VALID_STATUSES)}.",
                            )
                        )
                        skip = True
                    elif col == "Gender" and lowered not in VALID_GENDERS:
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "invalid_value",
                                f"Gender '{value}' not in {sorted(VALID_GENDERS)}.",
                            )
                        )
                    elif col == "Employment_type" and lowered not in VALID_EMPLOYMENT:
                        row_issues.append(
                            _issue(
                                idx,
                                col,
                                "invalid_value",
                                f"Employment_type '{value}' not in "
                                f"{sorted(VALID_EMPLOYMENT)}.",
                            )
                        )

            # -- duplicate LAN check --
            lan = row.get("LAN", "")
            if lan:
                if lan in seen_lans:
                    row_issues.append(
                        _issue(
                            idx,
                            "LAN",
                            "duplicate_lan",
                            f"Duplicate LAN '{lan}' already seen.",
                        )
                    )
                    report.duplicates_removed += 1
                    skip = True
                else:
                    seen_lans.add(lan)

            for issue in row_issues:
                report.add_issue(issue)

            if skip:
                report.rejected_rows += 1
            else:
                result.valid_rows.append(row)
                report.valid_rows += 1

        return result


def validate_dataset(rows: list[list[str]]) -> ValidationResult:
    """Convenience wrapper around the validator."""
    return DataValidator().validate(rows)

