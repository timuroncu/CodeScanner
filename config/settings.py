"""
Application settings module for the Agentic SAST Pipeline.

Provides centralized configuration management using Pydantic BaseSettings,
loading values from environment variables and .env files. Includes directory
auto-creation, API key validation, and cached singleton access via get_settings().
"""

import logging
import os
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    Central configuration for the Agentic SAST Pipeline.

    All fields can be overridden via environment variables or a .env file
    located in the project root. Directory paths are automatically created
    on initialisation if they do not already exist.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # ── API Keys ────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""

    # ── Model Selection ─────────────────────────────────────────────────
    OPENAI_MODEL: str = "gpt-4.1-mini"
    ANTHROPIC_MODEL: str = "claude-sonnet-4-20250514"
    OPENROUTER_MODEL: str = "openai/gpt-oss-20b:free"

    # ── Paths ───────────────────────────────────────────────────────────
    TEMP_DIR: str = "./temp"
    REPORT_DIR: str = "./reports"

    # ── Limits ──────────────────────────────────────────────────────────
    MAX_FILES: int = 150
    MAX_FILE_SIZE_KB: int = 300
    MAX_CONCURRENT_AGENTS: int = 5
    SEMGREP_TIMEOUT: int = 300

    # ── Thresholds ──────────────────────────────────────────────────────
    CONFIDENCE_THRESHOLD: int = 75
    SEVERITY_THRESHOLD: str = "MEDIUM"

    # ── Feature Flags ───────────────────────────────────────────────────
    ENABLE_AUTO_FIX: bool = True
    ENABLE_VERIFICATION: bool = True

    # ── Logging ─────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"

    # ── Validators ──────────────────────────────────────────────────────

    @model_validator(mode="after")
    def _ensure_directories_exist(self) -> "Settings":
        """Create TEMP_DIR and REPORT_DIR if they do not already exist."""
        for directory in (self.TEMP_DIR, self.REPORT_DIR):
            os.makedirs(directory, exist_ok=True)
        return self

    # ── Helpers ─────────────────────────────────────────────────────────

    def validate_api_keys(self) -> None:
        """
        Emit warnings for any API keys that are empty or unset.

        This intentionally does **not** raise an exception so the
        application can still start in limited / offline mode.
        """
        if not self.OPENAI_API_KEY:
            logger.warning(
                "OPENAI_API_KEY is not set. OpenAI-based agents will be unavailable."
            )
        if not self.ANTHROPIC_API_KEY:
            logger.warning(
                "ANTHROPIC_API_KEY is not set. Anthropic-based agents will be unavailable."
            )
        if not self.OPENROUTER_API_KEY:
            logger.warning(
                "OPENROUTER_API_KEY is not set. OpenRouter-based agents will be unavailable."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return a cached singleton instance of :class:`Settings`.

    Subsequent calls return the same object without re-reading the
    environment or .env file.
    """
    return Settings()
