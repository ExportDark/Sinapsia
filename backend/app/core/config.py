"""Application settings, loaded from backend/.env (never from code)."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM (DECISIONS §5). The key stays in the backend only; SecretStr hides it in repr/logs.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"  # default for the other tasks
    gemini_model_label: str = "gemini-3.5-flash"  # labeling and guide validation
    gemini_model_generate: str = "gemini-3.5-flash-lite"  # synthetic sentences
    gemini_rpm: int = 10

    # Reproducibility (CLAUDE.md: fixed seeds in ML).
    seed: int = 42

    # Paths, relative to backend/ (DECISIONS §15.7).
    data_dir: Path = BACKEND_DIR / "data"
    raw_dir: Path = BACKEND_DIR / "data" / "raw"
    uploads_dir: Path = BACKEND_DIR / "data" / "uploads"
    llm_cache_dir: Path = BACKEND_DIR / "data" / "cache" / "llm"
    sqlite_path: Path = BACKEND_DIR / "storage" / "sqlite" / "sinapsia.db"
    chroma_dir: Path = BACKEND_DIR / "storage" / "chroma"
    datasets_dir: Path = BACKEND_DIR / "datasets"
    trained_models_dir: Path = BACKEND_DIR / "trained_models"
    reports_dir: Path = BACKEND_DIR / "reports"

    @property
    def llm_configured(self) -> bool:
        key = self.gemini_api_key
        return key is not None and bool(key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
