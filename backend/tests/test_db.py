"""Database connection and Alembic migrations."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from app.core.config import REPO_ROOT, Settings
from app.core.db import create_db_engine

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


def current_revision(db_url: str) -> str | None:
    engine = create_db_engine(db_url)
    try:
        with engine.connect() as conn:
            if not inspect(conn).has_table("alembic_version"):
                return None
            return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    finally:
        engine.dispose()


def test_alembic_ini_is_ascii() -> None:
    """On Windows Alembic reads alembic.ini in the system locale encoding; non-ASCII breaks it."""
    ALEMBIC_INI.read_bytes().decode("ascii")


def test_migrations_upgrade_to_head_and_downgrade_to_base(
    alembic_config: Config, db_url: str
) -> None:
    head = ScriptDirectory.from_config(alembic_config).get_current_head()
    assert head is not None

    command.upgrade(alembic_config, "head")
    assert current_revision(db_url) == head

    command.downgrade(alembic_config, "base")
    assert current_revision(db_url) is None


def test_models_match_migrations(alembic_config: Config) -> None:
    """Fails if a model was changed without a matching migration."""
    command.upgrade(alembic_config, "head")

    command.check(alembic_config)


def test_sqlite_foreign_keys_are_enabled(db_url: str) -> None:
    engine = create_db_engine(db_url)
    try:
        with engine.connect() as conn:
            assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
    finally:
        engine.dispose()


def test_relative_sqlite_path_is_resolved_from_repo_root() -> None:
    settings = Settings(_env_file=None, database_url="sqlite:///data/demo.db")

    assert settings.database_url == f"sqlite:///{(REPO_ROOT / 'data' / 'demo.db').as_posix()}"


def test_non_sqlite_url_is_kept_as_is() -> None:
    url = "postgresql+psycopg://demo_user:demo_pass@db.example.test:5432/lifebase"

    assert Settings(_env_file=None, database_url=url).database_url == url
