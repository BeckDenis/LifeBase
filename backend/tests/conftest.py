"""Shared test fixtures.

Tests must not depend on a developer's local .env file,
so the application gets settings that are read without .env.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture
def make_client() -> Callable[[], TestClient]:
    def _make() -> TestClient:
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
        return TestClient(app)

    return _make
