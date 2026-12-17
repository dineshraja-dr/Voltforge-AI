from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

# Load existing .env without overwriting already-set OS environment variables.
# Supports either backend/.env (preferred) or project root .env.
_BACKEND_ENV = BACKEND_DIR / ".env"
_ROOT_ENV = PROJECT_ROOT / ".env"

if _BACKEND_ENV.is_file():
    load_dotenv(_BACKEND_ENV, override=False)
elif _ROOT_ENV.is_file():
    load_dotenv(_ROOT_ENV, override=False)


def _detect_env_file() -> str | None:
    if _BACKEND_ENV.is_file():
        return str(_BACKEND_ENV)
    if _ROOT_ENV.is_file():
        return str(_ROOT_ENV)
    return None


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=_detect_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VoltForge Engineering Platform"
    APP_VERSION: str = "1.0.0"
    CATALOG_VERSION: str = "2026.11-v1"
    RULESET_VERSION: str = "2026.11-v1"
    CALCULATION_ENGINE_VERSION: str = "1.0.0"

    # Gemini AI configuration (never log or expose GEMINI_API_KEY)
    GEMINI_API_KEY: str = Field(default="", repr=False)
    GEMINI_MODEL: str = Field(default="gemini-3.5-flash-lite")

    # Local SQLite default; PostgreSQL-ready URL for Phase 2
    DATABASE_URL: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'voltforge.db').as_posix()}"
    )

    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def gemini_configured(self) -> bool:
        key = (self.GEMINI_API_KEY or "").strip()
        if not key:
            return False
        placeholders = {
            "your_gemini_api_key_here",
            "your_actual_key_already_configured",
            "changeme",
            "replace_me",
        }
        return key.lower() not in placeholders

    @property
    def env_source(self) -> str:
        if _BACKEND_ENV.is_file():
            return "backend/.env"
        if _ROOT_ENV.is_file():
            return ".env (project root)"
        if os.environ.get("GEMINI_API_KEY"):
            return "OS environment"
        return "not found"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
