"""Data validation & cleaning layer for the loan dataset.

Applied *before* loading Customer_Data_.csv into SQLite. Ensures schema
conformance, no missing required fields, no duplicates, correct types and
ranges, and standardised values — so the deterministic loan assistant never
reads malformed records.
"""
from .cleaner import DataCleaner, clean_dataset  # noqa: F401
from .report import DataQualityReport, ValidationIssue  # noqa: F401
from .validator import DataValidator, ValidationResult, validate_dataset  # noqa: F401

__all__ = [
    "DataValidator",
    "DataCleaner",
    "ValidationResult",
    "ValidationIssue",
    "DataQualityReport",
    "validate_dataset",
    "clean_dataset",
]
