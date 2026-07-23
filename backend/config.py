"""
config.py
---------
Centralized application configuration.

Loads environment variables (from a .env file or the real environment) and
exposes a single `settings` object that the rest of the backend imports.
Keeping configuration in one place makes it easy to switch LLM providers
(Gemini <-> OpenAI) without touching business logic anywhere else.
"""

import os
import logging
from functools import lru_cache
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

# Load variables from a .env file (if present) into os.environ
load_dotenv()


class Settings(BaseSettings):
    """
    Application settings.

    Values are read from environment variables first; sensible defaults are
    provided so the app can still boot (with reduced functionality) if a key
    is missing, rather than crashing at import time.
    """

    # --- LLM provider selection -------------------------------------------------
    # "gemini" (default) or "openai"
    llm_provider: Literal["gemini", "openai"] = Field(
        default=os.getenv("LLM_PROVIDER", "gemini"), alias="LLM_PROVIDER"
    )

    # --- API keys ----------------------------------------------------------------
    gemini_api_key: str = Field(default=os.getenv("GEMINI_API_KEY", ""), alias="GEMINI_API_KEY")
    openai_api_key: str = Field(default=os.getenv("OPENAI_API_KEY", ""), alias="OPENAI_API_KEY")

    # --- Model names ---------------------------------------------------------------
    gemini_model: str = Field(default=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"), alias="GEMINI_MODEL")
    openai_model: str = Field(default=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), alias="OPENAI_MODEL")

    # --- Networking ----------------------------------------------------------------
    api_url: str = Field(default=os.getenv("API_URL", "http://localhost:8000"), alias="API_URL")
    host: str = Field(default=os.getenv("HOST", "0.0.0.0"), alias="HOST")
    port: int = Field(default=int(os.getenv("PORT", "8000")), alias="PORT")

    # --- File handling ---------------------------------------------------------------
    upload_dir: str = Field(default=os.getenv("UPLOAD_DIR", "uploads"), alias="UPLOAD_DIR")
    max_upload_mb: int = Field(default=int(os.getenv("MAX_UPLOAD_MB", "20")), alias="MAX_UPLOAD_MB")

    # --- Rate limiting -----------------------------------------------------------------
    rate_limit_per_minute: int = Field(
        default=int(os.getenv("RATE_LIMIT_PER_MINUTE", "30")), alias="RATE_LIMIT_PER_MINUTE"
    )

    # --- Memory --------------------------------------------------------------------------
    max_memory_turns: int = Field(default=int(os.getenv("MAX_MEMORY_TURNS", "10")), alias="MAX_MEMORY_TURNS")

    # --- Logging -----------------------------------------------------------------------
    log_level: str = Field(default=os.getenv("LOG_LEVEL", "INFO"), alias="LOG_LEVEL")

    class Config:
        env_file = ".env"
        populate_by_name = True
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached singleton Settings instance."""
    return Settings()


settings = get_settings()

# Ensure the upload directory exists at import time.
os.makedirs(settings.upload_dir, exist_ok=True)


def configure_logging() -> logging.Logger:
    """Configure and return the application-wide logger."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    return logging.getLogger("ai_application")


logger = configure_logging()
