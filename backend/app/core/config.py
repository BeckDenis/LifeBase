"""Application settings.

All values come from environment variables (or the .env file in the repository root).
The code holds no secrets or addresses: only safe defaults for local development.
"""

from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BeforeValidator, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url

from app.core.limits import Limit, parse_limit

# Repository root: backend/app/core/config.py -> three levels up.
REPO_ROOT = Path(__file__).resolve().parents[3]

# A rate limit setting: "<count>/<number><s|m|h|d>", for example "20/1h".
# NoDecode: the value is plain text, not JSON (the default for structured types).
RateLimit = Annotated[Limit, NoDecode, BeforeValidator(parse_limit)]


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

    # Address where users open the site. Sign-in redirect URLs are built from it.
    public_url: str = "http://localhost:5173"
    # Signs the session tokens. Secret; required in production (at least 32 characters).
    secret_key: SecretStr | None = None
    # Who can sign up: "allowlist" (emails added by scripts/manage_users.py),
    # "invite" (only with an invite) or "open" (anyone with a Google account).
    registration_mode: Literal["allowlist", "invite", "open"] = "allowlist"
    # OAuth client from Google Cloud (Google Auth Platform -> Clients). Required in production.
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    # TMDB API Read Access Token (themoviedb.org -> Settings -> API). Without it the
    # title search answers media_search_unavailable; everything else works.
    tmdb_api_token: SecretStr | None = None
    # Entries' TMDB data is fetched again after this many days. The TMDB API terms forbid
    # keeping it longer than 6 months, so the maximum leaves a margin for missed runs.
    tmdb_refresh_after_days: int = Field(default=120, ge=1, le=170)
    # TMDB titles refreshed per run of scripts/refresh_tmdb.py (one request each).
    tmdb_refresh_batch: int = Field(default=1000, ge=1, le=20000)
    # Days between a user's request to delete their account and the deletion itself;
    # until then they can cancel it by signing in again.
    account_deletion_grace_days: int = Field(default=30, ge=1, le=365)
    # Directory for files users upload (avatars). A relative path is resolved from the
    # repository root. Keep it inside the backed-up data directory on the server.
    storage_dir: Path = Path("data/files")
    # Per-user limits: generous for real use, they stop runaway clients and abuse.
    # Watchlists one person may own.
    max_watchlists_per_owner: int = Field(default=50, ge=1)
    # People in one watchlist, owner included.
    max_watchlist_members: int = Field(default=50, ge=1)
    # Entries in one watchlist.
    max_titles_per_watchlist: int = Field(default=5000, ge=1)
    # Labels of one watchlist.
    max_labels_per_watchlist: int = Field(default=50, ge=1)
    # Unused, unexpired invites of one watchlist at a time.
    max_open_invites_per_watchlist: int = Field(default=20, ge=1)
    # How long an invite link works.
    invite_lifetime_days: int = Field(default=7, ge=1, le=90)
    # Rate limits ("<count>/<number><s|m|h|d>"); a request over one answers 429.
    # Google sign-in per client address; one attempt makes two requests (start, callback).
    rate_limit_sign_in: RateLimit = Limit(30, timedelta(minutes=15))
    # Avatar uploads per user.
    rate_limit_uploads: RateLimit = Limit(20, timedelta(hours=1))
    # Nickname availability checks per user (the site checks while the user types).
    rate_limit_username_checks: RateLimit = Limit(60, timedelta(minutes=1))
    # Invites created per user.
    rate_limit_invites: RateLimit = Limit(30, timedelta(hours=1))
    # Title searches per user (the site searches while the user types, with a pause).
    rate_limit_media_search: RateLimit = Limit(60, timedelta(minutes=1))

    @field_validator(
        "secret_key", "google_client_id", "google_client_secret", "tmdb_api_token", mode="before"
    )
    @classmethod
    def _empty_means_unset(cls, value: object) -> object:
        """An empty line in .env (KEY=) means "not set", not an empty secret."""
        return None if value == "" else value

    @field_validator("public_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def _require_production_settings(self) -> Self:
        """Refuse to start in production with missing or weak security settings.

        Only the names of the problems are reported, never the values.
        """
        if self.app_env != "production":
            return self
        problems = []
        if self.secret_key is None or len(self.secret_key.get_secret_value()) < 32:
            problems.append("SECRET_KEY (at least 32 characters)")
        if not self.google_client_id:
            problems.append("GOOGLE_CLIENT_ID")
        if self.google_client_secret is None:
            problems.append("GOOGLE_CLIENT_SECRET")
        if not self.public_url.startswith("https://"):
            problems.append("PUBLIC_URL (must start with https://)")
        if problems:
            raise ValueError("Production settings missing or invalid: " + ", ".join(problems))
        return self

    @field_validator("storage_dir")
    @classmethod
    def _resolve_relative_storage_dir(cls, value: Path) -> Path:
        return value if value.is_absolute() else REPO_ROOT / value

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
