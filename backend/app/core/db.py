"""Database connection.

Application code talks to the database only through SQLAlchemy and does not depend on
a particular DBMS. SQLite specifics are kept here, in create_db_engine.
"""

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry

from app.core.config import get_settings


def create_db_engine(url: str) -> Engine:
    """Create a SQLAlchemy engine for the given database URL."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite":
        # PostgreSQL and other server databases: check the connection before use.
        return create_engine(url, pool_pre_ping=True)

    # SQLite: make sure the directory for the database file exists.
    if parsed.database and parsed.database != ":memory:":
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
    # FastAPI serves requests in several threads; SQLite forbids that by default.
    engine = create_engine(url, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def _configure_sqlite_connection(
    dbapi_connection: DBAPIConnection, _connection_record: ConnectionPoolEntry
) -> None:
    cursor = dbapi_connection.cursor()
    # SQLite does not enforce foreign keys by default; enable them on every connection.
    cursor.execute("PRAGMA foreign_keys=ON")
    # Write-ahead log: readers do not wait for a writer, and a backup can copy the
    # database while the server runs. The mode is stored in the file; an in-memory
    # database keeps its own mode. The file must be on a local disk (WAL uses shared
    # memory), so in Docker the data directory is a volume, not a Windows folder.
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()
    # SQLite's own lower() changes only ASCII letters, so a search for a Russian word
    # would be case-sensitive. Replace it with Python's, which knows every alphabet,
    # as PostgreSQL's lower() does.
    create_function = getattr(dbapi_connection, "create_function")  # noqa: B009  # sqlite3 only
    create_function("lower", 1, _unicode_lower, deterministic=True)


def _unicode_lower(value: object) -> object:
    return value.lower() if isinstance(value, str) else value


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: a database session for the duration of one request."""
    with get_session_factory()() as session:
        yield session
