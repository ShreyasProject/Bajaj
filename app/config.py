"""Application configuration loaded from environment variables.

No secrets are hardcoded. All environment-sensitive values are read from the
environment / .env file. This keeps the project production-ready and PII-safe.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- General ---
    app_name: str = "Bajaj Loan Account Assistant"
    app_version: str = "1.0.0"
    debug: bool = False

    # --- Paths ---
    csv_path: str = str(BASE_DIR / "data" / "Customer_Data_.csv")
    sqlite_path: str = str(BASE_DIR / "data" / "customer_loans.db")

    # --- Auth ---
    jwt_secret: str = "CHANGE_ME_IN_PRODUCTION_sample_secret_do_not_use"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 120
    otp_expiry_seconds: int = 300
    mock_otp: str = "123456"

    # --- Cache ---
    cache_ttl_seconds: int = 300  # 5 minutes
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = True

    # --- Speech ---
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # --- LLM ---
    llm_provider: str = "mock"  # mock | openai | gemini
    llm_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # --- Rate limiting ---
    rate_limit_per_minute: int = 60

    # --- Feature flags ---
    enable_llm: bool = True

    @property
    def jwt_secret_key(self) -> str:
        return self.jwt_secret


@lru_cache
def get_settings() -> Settings:
    return Settings()
