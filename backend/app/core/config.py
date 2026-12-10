"""Application settings.

All values come from environment variables (or the .env file in the repository root).
The code holds no secrets or addresses: only safe defaults for local development.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

# Repository root: backend/app/core/config.py -> three levels up.
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application name: shown in /docs and returned by /health.
    app_name: str = "LifeBase"
    # Environment: development locally, production on the server.
    app_env: Literal["development", "test", "production"] = "development"
    # Database URL in SQLAlchemy format. Switching to PostgreSQL changes only this value.
    database_url: str = "sqlite:///data/lifebase.db"

    @field_validator("database_url")
    @classmethod
    def _resolve_relative_sqlite_path(cls, value: str) -> str:
        """Resolve a relative SQLite file path from the repository root,
        not from the directory the command was started in."""
        url = make_url(value)
        database = url.database
        if (
            url.get_backend_name() == "sqlite"
            and database
            and database != ":memory:"
            and not Path(database).is_absolute()
        ):
            # Substitute the path in the original string: re-rendering the URL with
            # SQLAlchemy would escape the Windows drive colon (C: -> C%3A).
            return value.replace(database, (REPO_ROOT / database).as_posix(), 1)
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the settings (read once and reused)."""
    return Settings()
