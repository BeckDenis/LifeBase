"""Shared test fixtures.

Tests must not depend on a developer's local .env file,
so the application gets settings that are read without .env.
"""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import create_db_engine
from app.main import create_app

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    """A temporary database in the test folder: the real data/lifebase.db is untouched."""
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def alembic_config(db_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = db_url
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture
def db_session(alembic_config: Config, db_url: str) -> Iterator[Session]:
    """A session on a fresh database built by the real migrations."""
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
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
        return TestClient(app)

    return _make
