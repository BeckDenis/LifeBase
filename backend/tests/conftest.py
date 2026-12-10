"""Shared test fixtures.

Every test runs isolated from the developer's machine: the local .env file (which may
hold real secrets) is never read, and the database is a temporary file per test.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core import db
from app.core.config import Settings, get_settings
from app.core.db import create_db_engine
from app.core.storage import get_storage
from app.main import create_app
from app.models import ClientType, User
from app.services.auth_sessions import IssuedTokens, create_session

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
# Made-up test value, long enough for the production check.
TEST_SECRET_KEY = "test-secret-key-made-up-for-tests-only-0123456789"


def _reset_cached_settings_and_engine() -> None:
    if db.get_engine.cache_info().currsize:
        db.get_engine().dispose()
    db.get_engine.cache_clear()
    db.get_session_factory.cache_clear()
    get_settings.cache_clear()
    get_storage.cache_clear()


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    """A temporary database in the test folder: the real data/lifebase.db is untouched."""
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture(autouse=True)
def isolated_settings(
    monkeypatch: pytest.MonkeyPatch, db_url: str, tmp_path: Path
) -> Iterator[None]:
    """Settings come only from the test's environment, never from .env."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setenv("DATABASE_URL", db_url)
    # Uploaded files go to the test's folder: the real data/files is untouched.
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "files"))
    _reset_cached_settings_and_engine()
    yield
    _reset_cached_settings_and_engine()


@pytest.fixture
def auth_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sign-in is configured with made-up values."""
    monkeypatch.setenv("SECRET_KEY", TEST_SECRET_KEY)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "made-up-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "made-up-client-secret")
    get_settings.cache_clear()


@pytest.fixture
def alembic_config(db_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = db_url
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture
def db_session(alembic_config: Config, db_url: str) -> Iterator[Session]:
    """A session on a fresh database built by the real migrations.

    The application (get_db) uses the same database, so API tests see the same data.
    """
    command.upgrade(alembic_config, "head")
    engine = create_db_engine(db_url)
    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


@pytest.fixture
def make_client() -> Callable[[], TestClient]:
    def _make() -> TestClient:
        get_settings.cache_clear()
        return TestClient(create_app())

    return _make


@dataclass(frozen=True)
class SignedInUser:
    """A user with an open session. `headers` authenticate API requests as this user."""

    user: User
    tokens: IssuedTokens

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.tokens.access_token}"}


@pytest.fixture
def sign_in(db_session: Session, auth_settings: None) -> Callable[..., SignedInUser]:
    """Create a user and sign them in. Call it twice for isolation tests (user A, user B)."""

    def _sign_in(email: str, display_name: str = "Demo User", **values: Any) -> SignedInUser:
        user = User(email=email, display_name=display_name, **values)
        db_session.add(user)
        db_session.flush()
        tokens = create_session(db_session, user, ClientType.WEB, SecretStr(TEST_SECRET_KEY))
        db_session.commit()
        return SignedInUser(user, tokens)

    return _sign_in


@pytest.fixture
def user_a(sign_in: Callable[..., SignedInUser]) -> SignedInUser:
    return sign_in("user-a@example.test", "User A")


@pytest.fixture
def user_b(sign_in: Callable[..., SignedInUser]) -> SignedInUser:
    return sign_in("user-b@example.test", "User B")
