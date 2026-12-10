""".env.example and docker-compose.yml must match the settings defined in code."""

from dotenv import dotenv_values

from app.core.config import REPO_ROOT, Settings

ENV_EXAMPLE = REPO_ROOT / ".env.example"
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"
# Read by docker-compose.yml only (Caddy and the website build), not by the backend.
COMPOSE_ONLY_KEYS = {
    "CADDY_HSTS_MAX_AGE",
    "VITE_DEFAULT_LOCALE",
    "VITE_PRIVACY_CONTACT_EMAIL",
    "LIFEBASE_BACKEND_IMAGE",
    "LIFEBASE_WEB_IMAGE",
    "LIFEBASE_TAG",
}


def test_env_example_lists_exactly_the_settings_fields() -> None:
    keys = set(dotenv_values(ENV_EXAMPLE)) - COMPOSE_ONLY_KEYS

    assert {key.lower() for key in keys} == set(Settings.model_fields)


def test_env_example_lists_the_compose_only_keys() -> None:
    assert set(dotenv_values(ENV_EXAMPLE)) >= COMPOSE_ONLY_KEYS


def test_settings_load_from_env_example() -> None:
    Settings(_env_file=ENV_EXAMPLE)


def test_compose_passes_every_setting_to_the_backend() -> None:
    """docker-compose.yml names each backend setting; a new setting must be added there."""
    compose = COMPOSE_FILE.read_text(encoding="utf-8")

    missing = [name for name in Settings.model_fields if f"  {name.upper()}: " not in compose]
    assert missing == []
