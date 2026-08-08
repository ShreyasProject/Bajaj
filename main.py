"""Bajaj Finserv GenAI Assessment - Part 1: Authenticated Loan Assistant.

FastAPI entrypoint. Loads the CSV into SQLite at startup and wires middleware,
routers, and dependencies.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import auth_routes, customer_routes, loan_routes, system_routes
from app.config import get_settings
from app.database import database
from app.database.loader import load_csv_to_sqlite
from app.middleware.security import (
    CorrelationMiddleware,
    ErrorHandlingMiddleware,
    PIILoggingMiddleware,
    RateLimitMiddleware,
    RequestLoggingMiddleware,
)
from app.observability.logging_setup import get_logger, setup_logging

settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the source-of-truth CSV into SQLite (single source of truth).
    # The pipeline validates + cleans the data before writing.
    report = load_csv_to_sqlite(settings.csv_path, settings.sqlite_path)
    logger.info(
        "startup",
        loans_loaded=report.get("loaded", 0),
        customers=report.get("customers", 0),
        quality_errors=report.get("quality", {}).get("error_count", 0),
        quality_warnings=report.get("quality", {}).get("warning_count", 0),
        version=__version__,
    )
    yield
    database.close()
    logger.info("shutdown")


def create_app() -> FastAPI:
    setup_logging(settings.debug)
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Authenticated AI loan assistant for Bajaj Finserv. Answers are "
            "grounded deterministically in the customer's loan data. The LLM is "
            "used only for conversational explanations."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(ErrorHandlingMiddleware)
    app.add_middleware(PIILoggingMiddleware)
    app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(CorrelationMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_routes.router)
    app.include_router(customer_routes.router)
    app.include_router(loan_routes.router)
    app.include_router(system_routes.router)

    return app


app = create_app()
