"""Application settings loaded from environment / .env file."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).parent


class Settings(BaseSettings):
    """Runtime configuration."""

    # --- Neo4j ---
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"

    # --- Redis ---
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- External data sources ---
    COMTRADE_API_KEY: str | None = None

    # --- Behaviour ---
    BOM_THRESHOLD: float = 0.35
    MAX_TRAVERSAL_DEPTH: int = 3

    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
