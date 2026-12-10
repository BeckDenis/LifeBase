"""The committed OpenAPI schema is the contract for generated clients."""

from pathlib import Path

import pytest

from app.cli import export_openapi
from app.main import create_app


def test_committed_schema_is_current() -> None:
    saved = export_openapi.SCHEMA_PATH.read_text(encoding="utf-8")
    assert saved == export_openapi.schema_text(), (
        "docs/api/openapi.json is out of date: run scripts/export_openapi.py"
    )


def test_schema_does_not_depend_on_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    before = export_openapi.schema_text()
    monkeypatch.setenv("APP_NAME", "AnotherPortal")
    monkeypatch.setenv("PUBLIC_URL", "https://portal.example.test")
    assert export_openapi.schema_text() == before


def test_every_operation_has_a_clear_name() -> None:
    """Generated clients name their functions after operation IDs."""
    schema = create_app().openapi()
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            operation_id = operation["operationId"]
            assert "api_v1" not in operation_id, f"{method.upper()} {path} needs operation_id"


def test_check_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "openapi.json"
    monkeypatch.setattr(export_openapi, "SCHEMA_PATH", target)
    assert export_openapi.main(["--check"]) == 1
    assert export_openapi.main([]) == 0
    assert export_openapi.main(["--check"]) == 0
    target.write_text("{}", encoding="utf-8")
    assert export_openapi.main(["--check"]) == 1
