"""Настройки приложения.

Все значения приходят из переменных окружения (или файла .env в корне репозитория).
В коде нет секретов и адресов: только безопасные значения по умолчанию для разработки.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

# Корень репозитория: backend/app/core/config.py -> три уровня вверх.
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Название приложения: показывается в /docs и в ответе /health.
    app_name: str = "LifeBase"
    # Окружение: development локально, production на сервере.
    app_env: Literal["development", "test", "production"] = "development"
    # Адрес БД в формате SQLAlchemy. Для перехода на PostgreSQL меняется только он.
    database_url: str = "sqlite:///data/lifebase.db"

    @field_validator("database_url")
    @classmethod
    def _resolve_relative_sqlite_path(cls, value: str) -> str:
        """Относительный путь к файлу SQLite считается от корня репозитория,
        а не от папки, из которой запущена команда."""
        url = make_url(value)
        database = url.database
        if (
            url.get_backend_name() == "sqlite"
            and database
            and database != ":memory:"
            and not Path(database).is_absolute()
        ):
            # Подставляем путь в исходную строку: при пересборке URL SQLAlchemy
            # экранировала бы двоеточие диска Windows (C: -> C%3A).
            return value.replace(database, (REPO_ROOT / database).as_posix(), 1)
        return value


@lru_cache
def get_settings() -> Settings:
    """Возвращает настройки (читаются один раз и переиспользуются)."""
    return Settings()
