"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load .env from ml-backend directory if present
_BASE_DIR = Path(__file__).resolve().parent
load_dotenv(_BASE_DIR / ".env")


class Settings:
    """Central configuration for the FlowSenseAI backend."""

    def __init__(self) -> None:
        self.app_env: str = os.getenv("APP_ENV", "development").strip().lower()
        self.mongodb_uri: str = os.getenv("MONGODB_URI", "").strip()
        self.mongodb_database: str = os.getenv("MONGODB_DATABASE", "flowsense").strip() or "flowsense"
        self.use_mongomock: bool = os.getenv("FLOWSENSE_USE_MONGOMOCK", "false").strip().lower() in {
            "1",
            "true",
            "yes",
        }

        raw_secret = os.getenv("JWT_SECRET_KEY", "").strip()
        if not raw_secret or raw_secret == "replace-with-a-long-random-secret-key-at-least-32-chars":
            if self.app_env == "production":
                raise RuntimeError("JWT_SECRET_KEY must be set to a strong secret in production.")
            # Ephemeral strong secret for local dev when .env is not yet customized
            raw_secret = os.getenv("_FLOWSENSE_DEV_SECRET") or secrets.token_urlsafe(48)
            os.environ["_FLOWSENSE_DEV_SECRET"] = raw_secret

        self.jwt_secret_key: str = raw_secret
        self.jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256"
        self.access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
        self.refresh_token_expire_days: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "14"))

        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:5500,http://localhost:5500",
        )
        self.cors_origins: list[str] = [o.strip() for o in raw_origins.split(",") if o.strip()]

        self.api_host: str = os.getenv("API_HOST", "127.0.0.1")
        self.api_port: int = int(os.getenv("API_PORT", "8000"))
        self.model_dir: Path = _BASE_DIR / "model"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
