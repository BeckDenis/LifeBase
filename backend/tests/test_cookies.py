"""Cookie names and attributes over HTTPS: the __Host- prefix.

Other projects live on sibling subdomains of the same domain. A __Host- cookie is
accepted by browsers only from this exact host, Secure and with Path=/, so a sibling
cannot plant or overwrite our session. Plain HTTP (local development) keeps bare names;
the other test modules cover that mode. Made-up demo values only.
"""

from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import cookie_name
from app.main import create_app
from tests.conftest import SignedInUser

SITE_URL = "https://portal.example.test"
SITE = {"Origin": SITE_URL}
ME = "/api/v1/auth/me"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"


@pytest.fixture
def https_site(monkeypatch: pytest.MonkeyPatch, auth_settings: None) -> None:
    monkeypatch.setenv("PUBLIC_URL", SITE_URL)
    get_settings.cache_clear()


@pytest.fixture
def client(https_site: None) -> Iterator[TestClient]:
    # An https base URL, so the test client keeps and sends Secure cookies like a browser.
    with TestClient(create_app(), base_url="https://testserver") as test_client:
        yield test_client


@pytest.fixture
def browser(
    client: TestClient,
) -> Callable[[SignedInUser], TestClient]:
    def _browser(user: SignedInUser) -> TestClient:
        client.cookies.set("__Host-access_token", user.tokens.access_token)
        client.cookies.set("__Host-refresh_token", user.tokens.refresh_token)
        return client

    return _browser


def set_cookies(response: Response) -> dict[str, str]:
    return {c.split("=", 1)[0]: c for c in response.headers.get_list("set-cookie")}


def test_names_get_the_prefix_only_over_https(
    monkeypatch: pytest.MonkeyPatch, https_site: None
) -> None:
    assert cookie_name("access_token", get_settings()) == "__Host-access_token"
    monkeypatch.setenv("PUBLIC_URL", "http://localhost:5173")
    get_settings.cache_clear()
    assert cookie_name("access_token", get_settings()) == "access_token"


def test_prefixed_cookie_authenticates(
    browser: Callable[[SignedInUser], TestClient], user_a: SignedInUser
) -> None:
    response = browser(user_a).get(ME)

    assert response.status_code == 200
    assert response.json()["email"] == "user-a@example.test"


def test_bare_cookie_is_ignored_over_https(client: TestClient, user_a: SignedInUser) -> None:
    # A cookie without the prefix may come from a sibling subdomain: it is not ours.
    client.cookies.set("access_token", user_a.tokens.access_token)

    assert client.get(ME).status_code == 401


def test_refresh_sets_host_only_cookies(
    browser: Callable[[SignedInUser], TestClient], user_a: SignedInUser
) -> None:
    response = browser(user_a).post(REFRESH, headers=SITE)

    assert response.status_code == 200
    cookies = set_cookies(response)
    assert set(cookies) == {"__Host-access_token", "__Host-refresh_token"}
    for cookie in cookies.values():
        assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
        assert "Path=/;" in cookie or cookie.endswith("Path=/")
        assert "Domain" not in cookie


def test_logout_removes_host_only_cookies(
    browser: Callable[[SignedInUser], TestClient], user_a: SignedInUser
) -> None:
    response = browser(user_a).post(LOGOUT, headers=SITE)

    assert response.status_code == 204
    cookies = set_cookies(response)
    assert set(cookies) == {"__Host-access_token", "__Host-refresh_token"}
    for cookie in cookies.values():
        # Browsers remove a __Host- cookie only with the same Secure and Path attributes.
        assert "Secure" in cookie and ("Path=/;" in cookie or cookie.endswith("Path=/"))
        assert "Max-Age=0" in cookie or "expires=" in cookie.lower()


def test_csrf_check_sees_prefixed_cookies(
    browser: Callable[[SignedInUser], TestClient], user_a: SignedInUser
) -> None:
    response = browser(user_a).post(LOGOUT, headers={"Origin": "https://other.example.test"})

    assert response.status_code == 403
    assert response.json() == {"error": {"code": "csrf_failed"}}


def test_google_flow_cookie_is_host_only(client: TestClient, db_session: Session) -> None:
    response = client.get("/api/v1/auth/google/start", follow_redirects=False)

    assert response.status_code == 302
    cookie = set_cookies(response)["__Host-google_sign_in"]
    assert "Secure" in cookie and "HttpOnly" in cookie
    assert "Path=/;" in cookie or cookie.endswith("Path=/")
