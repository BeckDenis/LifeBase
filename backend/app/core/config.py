"""Настройки приложения.

Все значения приходят из переменных окружения (или файла .env в корне репозитория).
В коде нет секретов и адресов: только безопасные значения по умолчанию для разработки.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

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


@lru_cache
def get_settings() -> Settings:
    """Возвращает настройки (читаются один раз и переиспользуются)."""
    return Settings()
