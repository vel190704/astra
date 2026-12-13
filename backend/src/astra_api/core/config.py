"""Application settings, read from environment variables and `.env` (prefix ``ASTRA_``)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ASTRA_",
        env_file=(_REPO_ROOT / ".env", ".env"),
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://astra:astra@127.0.0.1:5433/astra"
    test_database_url: str = "postgresql+psycopg://astra:astra@127.0.0.1:5433/astra_test"
    data_dir: Path = _REPO_ROOT / "data"
    blob_dir: Path | None = None  # default <data_dir>/blobs; e2e uses a throwaway directory
    default_location: str = "chennai"
    offline: bool = True
    log_json: bool = True

    @property
    def ephemeris_dir(self) -> Path:
        return self.resolved_data_dir / "ephemeris"

    @property
    def resolved_blob_dir(self) -> Path:
        """Content-addressed file store (ADR-006); relative paths from the repository root."""
        if self.blob_dir is None:
            return self.resolved_data_dir / "blobs"
        return self.blob_dir if self.blob_dir.is_absolute() else _REPO_ROOT / self.blob_dir

    @property
    def resolved_data_dir(self) -> Path:
        """`data_dir` made absolute; relative paths are taken from the repository root."""
        return self.data_dir if self.data_dir.is_absolute() else _REPO_ROOT / self.data_dir


@lru_cache
def get_settings() -> Settings:
    return Settings()
