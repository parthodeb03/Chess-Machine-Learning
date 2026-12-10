"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Adaptive Chess Intelligence Platform"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "dev-only-change-me"
    access_token_expire_minutes: int = 60 * 24 * 7

    database_url: str = f"sqlite:///{(ROOT_DIR / 'chess_intelligence.db').as_posix()}"

    stockfish_path: str = str(ROOT_DIR / "stockfish" / "stockfish.exe")
    stockfish_time_limit: float = 0.8
    stockfish_depth: int = 12

    cors_origins: str = (
        "http://localhost:8000,http://127.0.0.1:8000,"
        "http://localhost:5500,http://127.0.0.1:5500"
    )
    model_dir: str = str(ROOT_DIR / "trained_models")
    warm_models: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
