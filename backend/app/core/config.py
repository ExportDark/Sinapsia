"""Application settings, loaded from backend/.env (never from code)."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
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

    # API: origins allowed by CORS, comma-separated ("*" = any). Empty by default: the Android app does not need it,
    # and with "*" any web page open on the same network could call the API (a form POST needs no preflight).
    cors_origins: str = ""
    # Optional shared token: when set, every request but /health must carry `X-Api-Token` with this value.
    api_token: SecretStr | None = None
    # PDFs with more pages end the job with a clear error (thousands of pages = hours of model calls at the RPM
    # limit, holding the one processing slot).
    max_pages: int = 500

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

    @field_validator(
        "data_dir",
        "raw_dir",
        "uploads_dir",
        "llm_cache_dir",
        "sqlite_path",
        "chroma_dir",
        "datasets_dir",
        "trained_models_dir",
        "reports_dir",
    )
    @classmethod
    def _relative_to_backend(cls, value: Path) -> Path:
        """A relative path in .env (e.g. SQLITE_PATH=storage/sqlite/x.db) is relative to backend/, not to the
        folder the command runs from."""
        return value if value.is_absolute() else BACKEND_DIR / value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def api_token_value(self) -> str:
        return self.api_token.get_secret_value().strip() if self.api_token is not None else ""

    @property
    def llm_configured(self) -> bool:
        key = self.gemini_api_key
        return key is not None and bool(key.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
