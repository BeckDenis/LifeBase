"""Refresh with rotation, sign-out and CSRF protection. Made-up demo values only."""

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.main import create_app
from app.models import AuthSession, ClientType, User
from app.models.common import utc_now
from app.services.auth_sessions import IssuedTokens, create_session
from tests.conftest import TEST_SECRET_KEY

REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/auth/me"
SITE = {"Origin": "http://localhost:5173"}


@pytest.fixture
def user(db_session: Session, auth_settings: None) -> User:
    user = User(email="demo@example.test", display_name="Demo User")
    db_session.add(user)
    db_session.commit()
    return user


def new_session(db_session: Session, user: User, client: ClientType) -> IssuedTokens:
    tokens = create_session(db_session, user, client, SecretStr(TEST_SECRET_KEY))
    db_session.commit()
    return tokens


@pytest.fixture
def client(user: User) -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def browser(client: TestClient, tokens: IssuedTokens) -> TestClient:
    client.cookies.set("access_token", tokens.access_token, path="/api")
    client.cookies.set("refresh_token", tokens.refresh_token, path="/api/v1/auth")
    return client


def stored(db_session: Session, tokens: IssuedTokens) -> AuthSession:
    db_session.expire_all()
    return db_session.get_one(AuthSession, tokens.session_id)


def set_cookies(response: Response) -> dict[str, str]:
    return {c.split("=", 1)[0]: c for c in response.headers.get_list("set-cookie")}


def assert_cookies_cleared(response: Response) -> None:
    cookies = set_cookies(response)
    for name in ("access_token", "refresh_token"):
        assert "Max-Age=0" in cookies[name] or "expires=" in cookies[name].lower()


# --- refresh ------------------------------------------------------------------------


def test_web_refresh_rotates_tokens_in_cookies(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)

    response = browser(client, tokens).post(REFRESH, headers=SITE)

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] is None and body["refresh_token"] is None
    cookies = set_cookies(response)
    assert tokens.refresh_token not in cookies["refresh_token"]
    assert "HttpOnly" in cookies["access_token"] and "HttpOnly" in cookies["refresh_token"]
    # The new cookies work.
    assert client.get(ME).json()["email"] == "demo@example.test"
    assert client.post(REFRESH, headers=SITE).status_code == 200


def test_refresh_extends_the_session(client: TestClient, db_session: Session, user: User) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)
    stored(db_session, tokens).expires_at = utc_now() + timedelta(days=1)
    db_session.commit()

    browser(client, tokens).post(REFRESH, headers=SITE)

    assert stored(db_session, tokens).expires_at > utc_now() + timedelta(days=29)


def test_mobile_refresh_returns_tokens_in_the_body(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.MOBILE)

    response = client.post(REFRESH, json={"refresh_token": tokens.refresh_token})

    body = response.json()
    assert response.status_code == 200
    assert body["refresh_token"] and body["refresh_token"] != tokens.refresh_token
    assert "set-cookie" not in response.headers
    me = client.get(ME, headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200


def test_reusing_a_replaced_refresh_token_revokes_the_session(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.MOBILE)
    first = client.post(REFRESH, json={"refresh_token": tokens.refresh_token}).json()

    # Someone replays the old token (e.g. a stolen copy).
    replay = client.post(REFRESH, json={"refresh_token": tokens.refresh_token})

    assert replay.status_code == 401
    assert stored(db_session, tokens).revoked_at is not None
    # The legitimate holder of the newest tokens is signed out too.
    assert client.post(REFRESH, json={"refresh_token": first["refresh_token"]}).status_code == 401
    bearer = {"Authorization": f"Bearer {first['access_token']}"}
    assert client.get(ME, headers=bearer).status_code == 401


@pytest.mark.parametrize("problem", ["revoked", "expired", "disabled"])
def test_refresh_of_an_ended_session_fails(
    client: TestClient, db_session: Session, user: User, problem: str
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)
    auth_session = stored(db_session, tokens)
    if problem == "revoked":
        auth_session.revoked_at = utc_now()
    elif problem == "expired":
        auth_session.expires_at = utc_now() - timedelta(seconds=1)
    else:
        user.is_active = False
    db_session.commit()

    response = browser(client, tokens).post(REFRESH, headers=SITE)

    assert response.status_code == 401
    assert response.json() == {"error": {"code": "not_authenticated"}}
    assert_cookies_cleared(response)


@pytest.mark.parametrize("body", [None, {"refresh_token": "unknown-token"}])
def test_refresh_without_a_valid_token_fails(client: TestClient, body: object) -> None:
    response = client.post(REFRESH, json=body)

    assert response.status_code == 401
    assert_cookies_cleared(response)


def test_refresh_fails_without_a_secret_key(
    client: TestClient, db_session: Session, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    tokens = new_session(db_session, user, ClientType.MOBILE)
    monkeypatch.delenv("SECRET_KEY")
    get_settings.cache_clear()

    assert client.post(REFRESH, json={"refresh_token": tokens.refresh_token}).status_code == 401


# --- sign-out -----------------------------------------------------------------------


def test_logout_ends_the_session_and_clears_cookies(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)
    bearer = {"Authorization": f"Bearer {tokens.access_token}"}

    response = browser(client, tokens).post(LOGOUT, headers=SITE)

    assert response.status_code == 204
    assert_cookies_cleared(response)
    assert stored(db_session, tokens).revoked_at is not None
    # The access token stops working at once, not after 15 minutes.
    assert client.get(ME, headers=bearer).status_code == 401


def test_mobile_logout_with_the_token_in_the_body(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.MOBILE)

    response = client.post(LOGOUT, json={"refresh_token": tokens.refresh_token})

    assert response.status_code == 204
    assert stored(db_session, tokens).revoked_at is not None


@pytest.mark.parametrize("body", [None, {"refresh_token": "unknown-token"}])
def test_logout_always_succeeds(client: TestClient, body: object) -> None:
    assert client.post(LOGOUT, json=body).status_code == 204


def test_logout_twice_keeps_the_first_revocation_time(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.MOBILE)
    client.post(LOGOUT, json={"refresh_token": tokens.refresh_token})
    first = stored(db_session, tokens).revoked_at

    assert client.post(LOGOUT, json={"refresh_token": tokens.refresh_token}).status_code == 204
    assert stored(db_session, tokens).revoked_at == first


# --- CSRF ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": "https://evil.example.test"},
        {"Origin": "null"},
        {"Referer": "https://evil.example.test/page"},
        {"Referer": "not-a-url"},
    ],
)
def test_cookie_requests_from_other_sites_are_rejected(
    client: TestClient, db_session: Session, user: User, headers: dict[str, str]
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)

    for path in (REFRESH, LOGOUT):
        response = browser(client, tokens).post(path, headers=headers)

        assert response.status_code == 403, path
        assert response.json() == {"error": {"code": "csrf_failed"}}
    # Nothing happened: the session is still open.
    assert stored(db_session, tokens).revoked_at is None


def test_referer_from_our_site_is_accepted_without_origin(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)

    response = browser(client, tokens).post(
        REFRESH, headers={"Referer": "http://localhost:5173/watchlists"}
    )

    assert response.status_code == 200


def test_requests_with_an_authorization_header_are_not_checked(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)

    response = browser(client, tokens).post(
        LOGOUT, headers={"Authorization": f"Bearer {tokens.access_token}"}
    )

    assert response.status_code == 204


def test_reading_data_with_cookies_needs_no_origin(
    client: TestClient, db_session: Session, user: User
) -> None:
    tokens = new_session(db_session, user, ClientType.WEB)

    assert browser(client, tokens).get(ME).status_code == 200


def test_openapi_documents_refresh_and_logout(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert paths[REFRESH]["post"]["operationId"] == "refresh_session"
    assert "401" in paths[REFRESH]["post"]["responses"]
    assert paths[LOGOUT]["post"]["operationId"] == "sign_out"
