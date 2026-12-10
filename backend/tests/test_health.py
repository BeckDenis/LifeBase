from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient


def test_health_returns_ok(make_client: Callable[[], TestClient]) -> None:
    response = make_client().get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "LifeBase"}


def test_health_uses_settings_from_environment(
    make_client: Callable[[], TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_NAME", "DemoPortal")

    response = make_client().get("/api/v1/health")

    assert response.json()["app"] == "DemoPortal"


def test_health_is_only_under_api_v1(make_client: Callable[[], TestClient]) -> None:
    assert make_client().get("/health").status_code == 404
