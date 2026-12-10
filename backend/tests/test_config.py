"""Settings for sign-in and the production safety check. Made-up values only."""

from typing import Any

import pytest
from pydantic import ValidationError

from app.core.config import Settings

MADE_UP_SECRET = "x" * 32
PRODUCTION = {
    "app_env": "production",
    "public_url": "https://lifebase.example.test",
    "secret_key": MADE_UP_SECRET,
    "google_client_id": "made-up-client-id.apps.googleusercontent.com",
    "google_client_secret": "made-up-client-secret",
}


def make(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)


def test_development_defaults() -> None:
    settings = make()

    assert settings.app_env == "development"
    assert settings.public_url == "http://localhost:5173"
    assert settings.registration_mode == "allowlist"
    assert settings.secret_key is None
    assert settings.google_client_id is None
    assert settings.google_client_secret is None


def test_empty_values_mean_not_set() -> None:
    settings = make(secret_key="", google_client_id="", google_client_secret="")

    assert settings.secret_key is None
    assert settings.google_client_id is None
    assert settings.google_client_secret is None


def test_public_url_trailing_slash_is_removed() -> None:
    assert make(public_url="https://lifebase.example.test/").public_url == (
        "https://lifebase.example.test"
    )


def test_unknown_registration_mode_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make(registration_mode="everyone")


def test_secrets_are_hidden_in_output() -> None:
    settings = make(**PRODUCTION)

    assert MADE_UP_SECRET not in repr(settings)
    assert "made-up-client-secret" not in str(settings.model_dump())


def test_complete_production_settings_are_accepted() -> None:
    assert make(**PRODUCTION).app_env == "production"


@pytest.mark.parametrize(
    ("override", "problem"),
    [
        ({"secret_key": None}, "SECRET_KEY"),
        ({"secret_key": "too-short"}, "SECRET_KEY"),
        ({"google_client_id": None}, "GOOGLE_CLIENT_ID"),
        ({"google_client_secret": ""}, "GOOGLE_CLIENT_SECRET"),
        ({"public_url": "http://lifebase.example.test"}, "PUBLIC_URL"),
    ],
)
def test_production_refuses_missing_or_weak_settings(
    override: dict[str, Any], problem: str
) -> None:
    with pytest.raises(ValidationError, match=problem) as error:
        make(**{**PRODUCTION, **override})

    # Only names are reported, never secret values.
    assert MADE_UP_SECRET not in str(error.value)


def test_production_lists_all_problems_at_once() -> None:
    with pytest.raises(ValidationError) as error:
        make(app_env="production")

    message = str(error.value)
    for name in ["SECRET_KEY", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "PUBLIC_URL"]:
        assert name in message
