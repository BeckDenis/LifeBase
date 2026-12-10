"""Every error has the one API format: {"error": {"code": ..., "details": [...]}}."""

from collections.abc import Callable

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException

import app.main as main
from app.core.errors import ApiError
from app.schemas.errors import ErrorCode

# Test-only endpoints that trigger each kind of error.
samples = APIRouter()


@samples.get("/samples/number")
def number(n: int) -> dict[str, int]:
    return {"n": n}


@samples.get("/samples/conflict")
def conflict() -> None:
    raise ApiError(409, ErrorCode.CONFLICT)


@samples.get("/samples/teapot")
def teapot() -> None:
    raise StarletteHTTPException(418)


@samples.get("/samples/crash")
def crash() -> None:
    raise RuntimeError("secret internal detail")


@pytest.fixture
def make_app(monkeypatch: pytest.MonkeyPatch) -> Callable[[], FastAPI]:
    def _make() -> FastAPI:
        monkeypatch.setattr(main, "PUBLIC_ROUTERS", [*main.PUBLIC_ROUTERS, samples])
        return main.create_app()

    return _make


@pytest.fixture
def client(make_app: Callable[[], FastAPI]) -> TestClient:
    # Return 500 responses instead of re-raising server errors in the test.
    return TestClient(make_app(), raise_server_exceptions=False)


def test_unknown_path_is_not_found(client: TestClient) -> None:
    response = client.get("/api/v1/no-such-path")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found"}}


def test_wrong_method_is_method_not_allowed(client: TestClient) -> None:
    response = client.post("/api/v1/health")

    assert response.status_code == 405
    assert response.json() == {"error": {"code": "method_not_allowed"}}


def test_validation_error_lists_problems_without_values(client: TestClient) -> None:
    response = client.get("/api/v1/samples/number", params={"n": "private-value"})

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "validation_error",
            "details": [{"loc": ["query", "n"], "type": "int_parsing"}],
        }
    }
    assert "private-value" not in response.text


def test_api_error_keeps_status_and_code(client: TestClient) -> None:
    response = client.get("/api/v1/samples/conflict")

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "conflict"}}


def test_other_http_errors_get_generic_code(client: TestClient) -> None:
    response = client.get("/api/v1/samples/teapot")

    assert response.status_code == 418
    assert response.json() == {"error": {"code": "http_error"}}


def test_unexpected_error_hides_internals(client: TestClient) -> None:
    response = client.get("/api/v1/samples/crash")

    assert response.status_code == 500
    assert response.json() == {"error": {"code": "internal_error"}}
    assert "secret internal detail" not in response.text


def test_error_format_is_in_openapi(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    assert "ErrorResponse" in schema["components"]["schemas"]
    responses = schema["paths"]["/api/v1/samples/number"]["get"]["responses"]
    assert responses["422"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ErrorResponse"
    }
