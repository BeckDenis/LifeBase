"""PATCH /auth/me: the user changes their own profile. Made-up demo values only."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Role, User
from tests.conftest import SignedInUser

ME = "/api/v1/auth/me"


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def reload(db_session: Session, signed_in: SignedInUser) -> User:
    db_session.expire_all()
    return db_session.get_one(User, signed_in.user.id)


def test_change_language_and_name(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    before = reload(db_session, user_a).updated_at

    response = client.patch(
        ME, json={"locale": "ru", "display_name": "  New Name  "}, headers=user_a.headers
    )

    assert response.status_code == 200
    assert response.json()["locale"] == "ru"
    assert response.json()["display_name"] == "New Name"
    user = reload(db_session, user_a)
    assert (user.locale.value, user.display_name) == ("ru", "New Name")
    assert user.updated_at > before
    assert client.get(ME, headers=user_a.headers).json()["locale"] == "ru"


def test_only_sent_fields_change(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    client.patch(ME, json={"locale": "ru"}, headers=user_a.headers)

    assert reload(db_session, user_a).display_name == "User A"


def test_empty_update_changes_nothing(client: TestClient, user_a: SignedInUser) -> None:
    response = client.patch(ME, json={}, headers=user_a.headers)

    assert response.status_code == 200
    assert response.json()["display_name"] == "User A"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"display_name": ""}, "display_name"),
        ({"display_name": "   "}, "display_name"),
        ({"display_name": "N" * 101}, "display_name"),
        ({"display_name": None}, "display_name"),
        ({"locale": "de"}, "locale"),
        ({"locale": None}, "locale"),
        # Not editable by the user: email comes from Google, roles from administrators.
        ({"role": "admin"}, "role"),
        ({"email": "other@example.test"}, "email"),
        ({"is_active": False}, "is_active"),
    ],
)
def test_invalid_or_forbidden_changes_are_rejected(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    body: dict[str, Any],
    field: str,
) -> None:
    response = client.patch(ME, json=body, headers=user_a.headers)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["loc"] == ["body", field]
    user = reload(db_session, user_a)
    assert (user.display_name, user.role, user.email) == ("User A", Role.USER, user_a.user.email)


def test_users_change_only_their_own_profile(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    client.patch(ME, json={"display_name": "Changed", "locale": "ru"}, headers=user_a.headers)

    b = reload(db_session, user_b)
    assert (b.display_name, b.locale.value) == ("User B", "en")
    assert client.get(ME, headers=user_b.headers).json()["display_name"] == "User B"
    assert client.get(ME, headers=user_a.headers).json()["display_name"] == "Changed"


def test_each_user_sees_only_their_own_profile(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    assert client.get(ME, headers=user_a.headers).json()["email"] == "user-a@example.test"
    assert client.get(ME, headers=user_b.headers).json()["email"] == "user-b@example.test"


def test_anonymous_update_is_rejected(client: TestClient, user_a: SignedInUser) -> None:
    response = client.patch(ME, json={"display_name": "Hacker"})

    assert response.status_code == 401


def test_cookie_update_from_another_site_is_rejected(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    client.cookies.set("access_token", user_a.tokens.access_token, path="/api")

    foreign = client.patch(
        ME, json={"display_name": "Hacked"}, headers={"Origin": "https://evil.example.test"}
    )
    own = client.patch(ME, json={"locale": "ru"}, headers={"Origin": "http://localhost:8000"})

    assert foreign.status_code == 403
    assert own.status_code == 200
    assert reload(db_session, user_a).display_name == "User A"


def test_openapi_documents_the_update(client: TestClient) -> None:
    operation = client.get("/openapi.json").json()["paths"][ME]["patch"]

    assert operation["operationId"] == "update_current_user"
    assert {"200", "401", "422"} <= set(operation["responses"])
