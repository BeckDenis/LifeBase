"""GET /auth/me: who is signed in. Made-up demo values only."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.security import ACCESS_TOKEN_COOKIE
from app.models import ClientType, User
from app.services.auth_sessions import IssuedTokens, create_session
from tests.conftest import TEST_SECRET_KEY

ME = "/api/v1/auth/me"


@pytest.fixture
def signed_in(db_session: Session, auth_settings: None) -> tuple[User, IssuedTokens]:
    user = User(email="demo@example.test", display_name="Demo User")
    db_session.add(user)
    db_session.flush()
    tokens = create_session(db_session, user, ClientType.WEB, SecretStr(TEST_SECRET_KEY))
    db_session.commit()
    return user, tokens


def test_me_with_bearer_token(
    make_client: Callable[[], TestClient], signed_in: tuple[User, IssuedTokens]
) -> None:
    user, tokens = signed_in

    response = make_client().get(ME, headers={"Authorization": f"Bearer {tokens.access_token}"})

    assert response.status_code == 200
    body = response.json()
    assert body.pop("updated_at").endswith("Z")
    assert body == {
        "id": str(user.id),
        "email": "demo@example.test",
        "display_name": "Demo User",
        "username": user.username,
        "username_change_available_at": None,
        "locale": "en",
        "role": "user",
        "theme": "system",
        "default_avatar": None,
        "avatar_url": None,
        "enabled_sections": [],
        "onboarding_completed_at": None,
        "deletion_scheduled_at": None,
    }


def test_me_with_cookie(
    make_client: Callable[[], TestClient], signed_in: tuple[User, IssuedTokens]
) -> None:
    client = make_client()
    client.cookies.set(ACCESS_TOKEN_COOKIE, signed_in[1].access_token)

    assert client.get(ME).json()["email"] == "demo@example.test"


def test_me_with_invalid_token(
    make_client: Callable[[], TestClient], signed_in: tuple[User, IssuedTokens]
) -> None:
    response = make_client().get(ME, headers={"Authorization": "Bearer forged"})

    assert response.status_code == 401
    assert response.json() == {"error": {"code": "not_authenticated"}}


def test_me_rejects_all_tokens_without_a_secret_key(
    make_client: Callable[[], TestClient],
    signed_in: tuple[User, IssuedTokens],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Sign-in not configured: nothing can be verified, so nobody is signed in.
    monkeypatch.delenv("SECRET_KEY")

    response = make_client().get(
        ME, headers={"Authorization": f"Bearer {signed_in[1].access_token}"}
    )

    assert response.status_code == 401


def test_openapi_documents_me(make_client: Callable[[], TestClient]) -> None:
    operation = make_client().get("/openapi.json").json()["paths"][ME]["get"]

    assert operation["operationId"] == "get_current_user"
    assert set(operation["responses"]) >= {"200", "401"}
