"""Data quality report structures."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ValidationIssue:
    """A single data-quality issue found during validation/cleaning."""

    row_index: int | None
    column: str | None
    code: str  # e.g. "missing_required", "duplicate_lan", "out_of_range"
    message: str
    severity: str = "error"  # error | warning | info

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_index": self.row_index,
            "column": self.column,
            "code": self.code,
            "message": self.message,
            "severity": self.severity,
        }


@dataclass
class DataQualityReport:
    """Aggregated report for a single load run."""

    total_rows: int = 0
    valid_rows: int = 0
    rejected_rows: int = 0
    duplicates_removed: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)
    cleaned_columns: dict[str, int] = field(default_factory=dict)

    def add_issue(self, issue: ValidationIssue) -> None:
        self.issues.append(issue)

    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "rejected_rows": self.rejected_rows,
            "duplicates_removed": self.duplicates_removed,
            "error_count": self.error_count(),
            "warning_count": self.warning_count(),
            "cleaned_columns": self.cleaned_columns,
            "issues": [i.to_dict() for i in self.issues],
        }
