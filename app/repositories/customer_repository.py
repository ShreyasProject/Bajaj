"""Abstract repository interface for customer data.

Business logic depends only on this interface. The SQLite implementation is
the current concrete strategy; swapping to PostgreSQL only requires a new
implementation without touching LoanService or the API layer.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.entities import Customer


class CustomerRepository(ABC):
    @abstractmethod
    def get_by_mobile(self, mobile_no: str) -> Customer | None:
        """Fetch a customer (with loans) by mobile number."""

    @abstractmethod
    def get_by_customer_id(self, customer_id: str) -> Customer | None:
        """Fetch a customer (with loans) by internal customer id."""

    @abstractmethod
    def exists(self, mobile_no: str) -> bool:
        """Return True if the mobile number belongs to a known customer."""
