"""Secure by default: every endpoint requires sign-in unless it is explicitly public.

Checked through public interfaces only: the OpenAPI schema (which endpoints declare
authentication) and real requests without credentials.
"""

import re
import uuid
from typing import Any

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

import app.main as main

# The only endpoints reachable without sign-in. Adding one here is a security decision.
PUBLIC_ENDPOINTS = {
    ("GET", "/api/v1/health"),
    # Google sign-in: how a visitor signs in (agreed in roadmap stage 3, step 7).
    ("GET", "/api/v1/auth/google/start"),
    ("GET", "/api/v1/auth/google/callback"),
    # Session refresh and sign-out: the refresh token is the credential (stage 3, step 8).
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
    # Uploaded avatars by unguessable address (stage 4, step 8).
    ("GET", "/api/v1/avatars/{token}"),
}
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def _operations(client: TestClient) -> dict[tuple[str, str], dict[str, Any]]:
    paths: dict[str, dict[str, Any]] = client.get("/openapi.json").json()["paths"]
    return {
        (method.upper(), path): operation
        for path, item in paths.items()
        for method, operation in item.items()
        if method in HTTP_METHODS
    }


def _fill_path(path: str) -> str:
    # Any value for path parameters: the request must be rejected before it is used.
    return re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)


@pytest.fixture
def client() -> TestClient:
    return TestClient(main.create_app())


def test_only_listed_endpoints_are_public(client: TestClient) -> None:
    public = {
        key for key, operation in _operations(client).items() if not operation.get("security")
    }

    assert public == PUBLIC_ENDPOINTS


def test_every_protected_endpoint_rejects_anonymous_requests(client: TestClient) -> None:
    for method, path in set(_operations(client)) - PUBLIC_ENDPOINTS:
        response = client.request(method, _fill_path(path))

        assert response.status_code == 401, (method, path)
        assert response.json() == {"error": {"code": "not_authenticated"}}, (method, path)


@pytest.fixture
def client_with_private_router(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    private = APIRouter()

    @private.get("/samples/private/{item_id}")
    def private_endpoint(item_id: uuid.UUID) -> dict[str, str]:
        return {"data": "secret"}

    @private.post("/samples/private")
    def private_create(payload: dict[str, str]) -> dict[str, str]:
        return payload

    monkeypatch.setattr(main, "PROTECTED_ROUTERS", [private])
    return TestClient(main.create_app())


def test_protected_router_is_marked_in_openapi(client_with_private_router: TestClient) -> None:
    operations = _operations(client_with_private_router)

    for key in [("GET", "/api/v1/samples/private/{item_id}"), ("POST", "/api/v1/samples/private")]:
        assert operations[key]["security"] == [{"APIKeyCookie": []}, {"HTTPBearer": []}]
        assert "401" in operations[key]["responses"]


def test_protected_router_rejects_anonymous_requests(
    client_with_private_router: TestClient,
) -> None:
    # Rejected before the body or path parameters are even validated.
    get = client_with_private_router.get(f"/api/v1/samples/private/{uuid.uuid4()}")
    post = client_with_private_router.post("/api/v1/samples/private")

    for response in (get, post):
        assert response.status_code == 401
        assert response.json() == {"error": {"code": "not_authenticated"}}
        assert "secret" not in response.text


def test_credentials_are_not_accepted_before_sign_in_exists(
    client_with_private_router: TestClient,
) -> None:
    headers = {"Authorization": "Bearer made-up-token"}
    cookies = {"access_token": "made-up-token"}
    path = f"/api/v1/samples/private/{uuid.uuid4()}"

    assert client_with_private_router.get(path, headers=headers).status_code == 401
    client_with_private_router.cookies.update(cookies)
    assert client_with_private_router.get(path).status_code == 401
