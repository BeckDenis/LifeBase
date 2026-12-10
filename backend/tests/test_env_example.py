"""Шаблон .env.example должен совпадать с настройками в коде."""

from dotenv import dotenv_values

from app.core.config import REPO_ROOT, Settings

ENV_EXAMPLE = REPO_ROOT / ".env.example"


def test_env_example_lists_exactly_the_settings_fields() -> None:
    keys = {key.lower() for key in dotenv_values(ENV_EXAMPLE)}

    assert keys == set(Settings.model_fields)


def test_settings_load_from_env_example() -> None:
    Settings(_env_file=ENV_EXAMPLE)
