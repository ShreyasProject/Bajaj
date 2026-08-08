"""Load the source-of-truth CSV into SQLite on application startup.

The CSV file is the single source of truth. Before any write, the data passes
through a validation + cleaning pipeline (app/data_quality) that enforces
schema conformance, required fields, no malformed/duplicate records, and
standardised values. Only valid, cleaned rows are grouped by mobile number to
form customers and their loan accounts. Loading happens once at startup so
request-time lookups always go through indexed SQL, never a scan.
"""
from __future__ import annotations

import csv
import hashlib
import sqlite3
from pathlib import Path

import structlog

from app.data_quality import DataCleaner, DataValidator

logger = structlog.get_logger(__name__)

# Column positions in Customer_Data_.csv (0-indexed from header)
COL_MOBILE = 0
COL_NAME = 1
COL_LAN = 5
COL_LOAN_AMOUNT = 6
COL_INTEREST = 7
COL_TENURE = 8
COL_PRINCIPAL = 9
COL_LOAN_TYPE = 10
COL_DPD30 = 11
COL_DPD90 = 12
COL_APP_SCORE = 13
COL_STATUS = 16
COL_DISBURSEMENT = 17
COL_EMI = 18
COL_AGE = 19
COL_GENDER = 20
COL_EMPLOYMENT = 21


def _read_rows(csv_path: str) -> list[list[str]]:
    """Read the CSV into a list of raw rows, skipping the header."""
    rows: list[list[str]] = []
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        next(reader, None)  # skip header
        for raw in reader:
            if raw:
                rows.append(raw)
    return rows


def _customer_id(mobile: str) -> str:
    """Deterministic, non-reversible customer id derived from the mobile."""
    digest = hashlib.sha256(mobile.encode()).hexdigest()[:12].upper()
    return "C" + digest


def _insert_customer_and_loans(conn, customers, loans) -> None:
    customer_rows = [
        (c["customer_id"], c["mobile_no"], c["name"]) for c in customers.values()
    ]
    conn.executemany(
        "INSERT OR REPLACE INTO customers(customer_id, mobile_no, name)"
        " VALUES(?, ?, ?)",
        customer_rows,
    )
    conn.executemany(
        """INSERT OR REPLACE INTO loans(
            lan, customer_id, loan_amount, interest_rate, tenure_months,
            principal_amount, loan_type, dpd_30, dpd_90, app_score,
            loan_status, disbursement_date, emi_amount, age, gender,
            employment_type
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        loans,
    )


def _records_to_loan_tuple(rec: dict, cid: str) -> tuple:
    return (
        rec["lan"],
        cid,
        rec["loan_amount"],
        rec["interest_rate"],
        rec["tenure_months"],
        rec["principal_amount"],
        rec["loan_type"],
        rec["dpd_30"],
        rec["dpd_90"],
        rec["app_score"],
        rec["loan_status"],
        rec["disbursement_date"],
        rec["emi_amount"],
        rec["age"],
        rec["gender"],
        rec["employment_type"],
    )


def load_csv_to_sqlite(csv_path: str, db_path: str):
    """Validate + clean the CSV and load it into SQLite.

    Returns a dict report with load counts and a serialisable data-quality
    report for observability.
    """
    path = Path(csv_path)
    if not path.exists():
        logger.warning("csv_not_found", path=str(path))
        return {"loaded": 0, "quality": {"error": "csv_not_found"}}

    # ---- Step 1: validation ----
    rows = _read_rows(csv_path)
    validation = DataValidator().validate(rows)
    valid_rows = validation.valid_rows
    dq_report = validation.report

    # ---- Step 2: cleaning ----
    cleaner = DataCleaner()
    clean_records = cleaner.clean(valid_rows)
    dq_report.cleaned_columns = cleaner.cleaned_columns

    # ---- Step 3: group customers + build loan tuples ----
    customers: dict[str, dict] = {}
    loan_tuples: list[tuple] = []
    for rec in clean_records:
        mobile = rec["mobile_no"]
        if not mobile:
            continue
        cid = _customer_id(mobile)
        customers.setdefault(
            cid,
            {"customer_id": cid, "mobile_no": mobile, "name": rec["name"]},
        )
        loan_tuples.append(_records_to_loan_tuple(rec, cid))

    # ---- Step 4: persist ----
    with sqlite3.connect(db_path) as conn:
        conn.executescript("DELETE FROM loans; DELETE FROM customers;")
        _insert_customer_and_loans(conn, customers, loan_tuples)
        conn.commit()

    logger.info(
        "csv_loaded",
        customers=len(customers),
        loans=len(loan_tuples),
        rejected=dq_report.rejected_rows,
        errors=dq_report.error_count(),
        warnings=dq_report.warning_count(),
    )

    return {
        "loaded": len(loan_tuples),
        "customers": len(customers),
        "quality": dq_report.to_dict(),
    }

