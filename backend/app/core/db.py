"""Подключение к базе данных.

Код приложения работает с БД только через SQLAlchemy и не зависит от конкретной СУБД.
Особенности SQLite собраны здесь, в create_db_engine.
"""

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def create_db_engine(url: str) -> Engine:
    """Создаёт движок SQLAlchemy по адресу из настроек."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite":
        # PostgreSQL и другие серверные СУБД: проверяем соединение перед использованием.
        return create_engine(url, pool_pre_ping=True)

    # SQLite: создаём папку под файл базы.
    if parsed.database and parsed.database != ":memory:":
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)
    # FastAPI обслуживает запросы в разных потоках, SQLite по умолчанию это запрещает.
    engine = create_engine(url, connect_args={"check_same_thread": False})
    # SQLite по умолчанию не проверяет внешние ключи, включаем для каждого соединения.
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Зависимость FastAPI: сессия БД на время одного запроса."""
    with get_session_factory()() as session:
        yield session
