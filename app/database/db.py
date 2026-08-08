"""SQLite database connection and schema management.

The repository abstraction (see app/repositories) sits above this so the
concrete SQLite implementation can be swapped for PostgreSQL without touching
business logic.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from app.config import get_settings
from app.observability.metrics import metrics

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    mobile_no TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS loans (
    lan TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    loan_amount REAL,
    interest_rate REAL,
    tenure_months INTEGER,
    principal_amount REAL,
    loan_type TEXT,
    dpd_30 TEXT,
    dpd_90 TEXT,
    app_score REAL,
    loan_status TEXT,
    disbursement_date TEXT,
    emi_amount REAL,
    age INTEGER,
    gender TEXT,
    employment_type TEXT
);

CREATE INDEX IF NOT EXISTS idx_loans_customer ON loans(customer_id);
CREATE INDEX IF NOT EXISTS idx_customers_mobile ON customers(mobile_no);
"""


class Database:
    """Thin wrapper around a SQLite connection."""

    def __init__(self, path: str) -> None:
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def execute(self, query: str, params: tuple = ()) -> list[sqlite3.Row]:
        metrics.db_query()
        with self.connect() as conn:
            cur = conn.execute(query, params)
            rows = cur.fetchall()
            return rows

    def query_one(self, query: str, params: tuple = ()) -> sqlite3.Row | None:
        metrics.db_query()
        with self.connect() as conn:
            cur = conn.execute(query, params)
            return cur.fetchone()

    def close(self) -> None:
        # Connections are opened per-call; nothing to persist.
        pass


database = Database(get_settings().sqlite_path)
