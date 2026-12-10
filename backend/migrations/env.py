"""Окружение Alembic: откуда брать адрес БД и описание моделей."""

from logging.config import fileConfig

from alembic import context

from app.core.config import get_settings
from app.core.db import create_db_engine
from app.models import Base

config = context.config

# Тесты отключают настройку логов, чтобы не мешать логированию pytest.
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

# Описание всех моделей: по нему Alembic автоматически генерирует миграции.
target_metadata = Base.metadata

# Адрес БД: из параметра (так делают тесты) или из настроек приложения.
database_url = config.attributes.get("database_url") or get_settings().database_url


def run_migrations_offline() -> None:
    """Генерация SQL-скрипта без подключения к БД (alembic upgrade --sql)."""
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Применение миграций к БД."""
    engine = create_db_engine(database_url)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                # SQLite не умеет менять столбцы через ALTER, Alembic пересоздаёт таблицу.
                render_as_batch=connection.dialect.name == "sqlite",
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
