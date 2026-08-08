"""API route modules."""
from app.api import auth_routes, customer_routes, loan_routes, system_routes  # noqa: F401

__all__ = ["auth_routes", "customer_routes", "loan_routes", "system_routes"]
