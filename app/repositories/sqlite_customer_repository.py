"""SQLite implementation of the CustomerRepository.

Uses indexed queries (by mobile number and customer id) for fast, deterministic
retrieval. Never scans the CSV at request time.
"""
from __future__ import annotations

from app.database.db import Database
from app.models.entities import Customer, LoanRecord
from app.repositories.customer_repository import CustomerRepository
from app.utils.pii import mask_lan


class SQLiteCustomerRepository(CustomerRepository):
    def __init__(self, db: Database) -> None:
        self.db = db

    def _hydrate_loans(self, rows) -> list[LoanRecord]:
        loans: list[LoanRecord] = []
        for row in rows:
            loans.append(
                LoanRecord(
                    lan=row["lan"],
                    loan_amount=float(row["loan_amount"] or 0.0),
                    interest_rate=float(row["interest_rate"] or 0.0),
                    tenure_months=int(row["tenure_months"] or 0),
                    principal_amount=float(row["principal_amount"] or 0.0),
                    loan_type=row["loan_type"] or "",
                    dpd_30=row["dpd_30"] or "",
                    dpd_90=row["dpd_90"] or "",
                    app_score=float(row["app_score"] or 0.0),
                    loan_status=row["loan_status"] or "Active",
                    disbursement_date=row["disbursement_date"],
                    emi_amount=float(row["emi_amount"] or 0.0),
                    age=int(row["age"] or 0),
                    gender=row["gender"] or "",
                    employment_type=row["employment_type"] or "",
                )
            )
        return loans

    def _get_customer(self, cid: str, mobile: str | None = None) -> Customer | None:
        if mobile:
            customer_row = self.db.query_one(
                "SELECT customer_id, mobile_no, name FROM customers WHERE mobile_no = ?",
                (mobile,),
            )
        else:
            customer_row = self.db.query_one(
                "SELECT customer_id, mobile_no, name FROM customers WHERE customer_id = ?",
                (cid,),
            )
        if not customer_row:
            return None

        loan_rows = self.db.execute(
            "SELECT * FROM loans WHERE customer_id = ? ORDER BY disbursement_date DESC",
            (customer_row["customer_id"],),
        )
        return Customer(
            customer_id=customer_row["customer_id"],
            mobile_no=customer_row["mobile_no"],
            name=customer_row["name"],
            loans=self._hydrate_loans(loan_rows),
        )

    def get_by_mobile(self, mobile_no: str) -> Customer | None:
        return self._get_customer(mobile_no, mobile=mobile_no)

    def get_by_customer_id(self, customer_id: str) -> Customer | None:
        return self._get_customer(customer_id)

    def exists(self, mobile_no: str) -> bool:
        row = self.db.query_one(
            "SELECT 1 FROM customers WHERE mobile_no = ?", (mobile_no,)
        )
        return row is not None

