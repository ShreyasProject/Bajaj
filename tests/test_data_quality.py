"""Tests for the data validation & cleaning layer."""
from __future__ import annotations

from app.data_quality import DataCleaner, DataValidator, clean_dataset


def _row(**overrides):
    """Build a valid 22-column raw CSV row."""
    base = {
        "mobile": "9625095466",
        "name": "Karthik Reddy",
        "lan": "LAN20251602120",
        "loan_amount": "24730000",
        "interest": "0.0986",
        "tenure": "20",
        "principal": "5274969",
        "loan_type": "Loan against securities",
        "dpd30": "",
        "dpd90": "",
        "app_score": "7",
        "status": "Active",
        "disbursement": "01-04-2025",
        "emi": "1345942",
        "age": "44",
        "gender": "Female",
        "employment": "Salaried",
    }
    base.update(overrides)
    return [
        base["mobile"],
        base["name"],
        "Acquiring", "Attr", "Type",
        base["lan"],
        base["loan_amount"],
        base["interest"],
        base["tenure"],
        base["principal"],
        base["loan_type"],
        base["dpd30"],
        base["dpd90"],
        base["app_score"],
        "PIncode",
        "Loan_status_col",
        base["status"],
        base["disbursement"],
        base["emi"],
        base["age"],
        base["gender"],
        base["employment"],
    ]


def test_valid_row_passes():
    result = DataValidator().validate([_row()])
    assert result.report.valid_rows == 1
    assert result.report.rejected_rows == 0
    assert result.report.error_count() == 0


def test_missing_required_field_rejects():
    result = DataValidator().validate([_row(mobile="")])
    assert result.report.rejected_rows == 1
    assert result.report.valid_rows == 0
    assert any(i.code == "missing_required" for i in result.report.issues)


def test_duplicate_lan_removed():
    rows = [_row(lan="LAN20251602120"), _row(lan="LAN20251602120")]
    result = DataValidator().validate(rows)
    assert result.report.rejected_rows == 1
    assert result.report.duplicates_removed == 1
    assert result.report.valid_rows == 1
    assert any(i.code == "duplicate_lan" for i in result.report.issues)


def test_type_error_rejected():
    result = DataValidator().validate([_row(tenure="abc")])
    assert result.report.rejected_rows == 1
    assert any(i.code == "type_error" for i in result.report.issues)


def test_out_of_range_rejected():
    result = DataValidator().validate([_row(age="150")])
    assert result.report.rejected_rows == 1
    assert any(i.code == "out_of_range" for i in result.report.issues)


def test_invalid_status_rejected():
    result = DataValidator().validate([_row(status="Banana")])
    assert result.report.rejected_rows == 1
    assert any(i.code == "invalid_value" for i in result.report.issues)


def test_schema_width_rejected():
    short_row = _row()[:10]
    result = DataValidator().validate([short_row])
    assert result.report.rejected_rows == 1
    assert any(i.code == "schema_width" for i in result.report.issues)


def test_cleaner_normalizes_values():
    valid = DataValidator().validate([_row()]).valid_rows
    records, cleaned = clean_dataset(valid)
    rec = records[0]
    assert rec["mobile_no"] == "9625095466"
    assert rec["interest_rate"] == 0.0986
    assert rec["loan_status"] == "active"
    assert rec["gender"] == "female"
    assert rec["employment_type"] == "salaried"
    assert rec["disbursement_date"] == "2025-04-01"


def test_cleaner_handles_percentage_interest():
    valid = DataValidator().validate([_row(interest="9.86")]).valid_rows
    records, _ = clean_dataset(valid)
    assert records[0]["interest_rate"] == 0.0986


def test_cleaner_title_cases_name():
    valid = DataValidator().validate([_row(name="KARTHIK REDDY")]).valid_rows
    records, _ = clean_dataset(valid)
    assert records[0]["name"] == "Karthik Reddy"


def test_cleaner_normalizes_91_prefix_mobile():
    valid = DataValidator().validate([_row(mobile="919625095466")]).valid_rows
    records, _ = clean_dataset(valid)
    assert records[0]["mobile_no"] == "9625095466"
