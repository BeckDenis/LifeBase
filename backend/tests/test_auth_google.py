"""Google sign-in, end to end through the API. Google is replaced by a fake.

Made-up demo values only (example.test addresses, fake client and tokens).
"""

import base64
import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx2
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.http import get_http_client
from app.main import create_app
from app.models import (
    AllowedEmail,
    AuthSession,
    Provider,
    Role,
    Section,
    User,
    UserIdentity,
    WatchlistInvite,
    WatchlistMember,
)
from app.models.common import utc_now
from app.services import google_oidc
from app.services.google_oidc import TOKEN_ENDPOINT
from app.services.invites import create_invite
from app.services.watchlists import create_watchlist

CLIENT_ID = "made-up-client-id.apps.googleusercontent.com"
START = "/api/v1/auth/google/start"
CALLBACK = "/api/v1/auth/google/callback"
SITE = "http://localhost:5173/"
EMAIL = "demo@example.test"


@dataclass
class FakeGoogle:
    """Answers the token endpoint with an ID token built from `claims`."""

    claims: dict[str, Any] = field(default_factory=dict)
    status_code: int = 200
    fail_network: bool = False
    # Replaces the whole JSON answer when set.
    body: dict[str, Any] | None = None
    requests: list[dict[str, list[str]]] = field(default_factory=list)
    nonce: str = ""

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        assert str(request.url) == TOKEN_ENDPOINT
        self.requests.append(parse_qs(request.content.decode()))
        if self.fail_network:
            raise httpx2.ConnectError("unreachable")
        now = int(utc_now().timestamp())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT_ID,
            "sub": "google-subject-1",
            "email": EMAIL,
            "email_verified": True,
            "name": "Demo User",
            "nonce": self.nonce,
            "iat": now,
            "exp": now + 3600,
            **self.claims,
        }
        claims = {key: value for key, value in claims.items() if value is not None}
        # Any signing key: the backend does not check the signature (see google_oidc).
        id_token = jwt.encode(claims, "fake-google-key-0123456789abcdef", algorithm="HS256")
        return httpx2.Response(self.status_code, json=self.body or {"id_token": id_token})


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def client(db_session: Session, auth_settings: None, google: FakeGoogle) -> Iterator[TestClient]:
    app = create_app()

    def fake_http_client() -> Iterator[httpx2.Client]:
        with httpx2.Client(transport=httpx2.MockTransport(google.handle)) as http:
            yield http

    app.dependency_overrides[get_http_client] = fake_http_client
    with TestClient(app) as test_client:
        yield test_client


def start(client: TestClient, google: FakeGoogle) -> dict[str, str]:
    response = client.get(START, follow_redirects=False)
    assert response.status_code == 302
    query = {
        key: values[0]
        for key, values in parse_qs(urlparse(response.headers["location"]).query).items()
    }
    google.nonce = query["nonce"]
    return query


def sign_in(client: TestClient, google: FakeGoogle, **params: str) -> httpx2.Response:
    query = start(client, google)
    response: httpx2.Response = client.get(
        CALLBACK,
        params={"code": "made-up-code", "state": query["state"], **params},
        follow_redirects=False,
    )
    return response


def error_of(response: httpx2.Response) -> str | None:
    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == SITE
    return parse_qs(location.query).get("sign_in_error", [None])[0]


def count(db_session: Session, model: type[Any]) -> int:
    db_session.expire_all()
    return db_session.scalar(select(func.count()).select_from(model)) or 0


def set_setting(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    get_settings.cache_clear()


@pytest.fixture
def allowed(db_session: Session) -> None:
    db_session.add(AllowedEmail(email=EMAIL))
    db_session.commit()


# --- start --------------------------------------------------------------------------


def test_start_redirects_to_google_with_pkce(client: TestClient, google: FakeGoogle) -> None:
    response = client.get(START, follow_redirects=False)

    location = urlparse(response.headers["location"])
    query = {key: values[0] for key, values in parse_qs(location.query).items()}
    assert f"{location.scheme}://{location.netloc}{location.path}" == (
        google_oidc.AUTHORIZATION_ENDPOINT
    )
    assert query["client_id"] == CLIENT_ID
    assert query["redirect_uri"] == "http://localhost:5173/api/v1/auth/google/callback"
    assert query["response_type"] == "code"
    assert query["scope"] == "openid email profile"
    assert query["code_challenge_method"] == "S256"
    assert len(query["state"]) >= 32 and len(query["nonce"]) >= 32
    cookie = response.headers["set-cookie"]
    assert "google_sign_in=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_every_start_uses_new_secrets(client: TestClient, google: FakeGoogle) -> None:
    first, second = start(client, google), start(client, google)

    for key in ("state", "nonce", "code_challenge"):
        assert first[key] != second[key]


def test_start_without_configuration_is_unavailable(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = TestClient(create_app()).get(START, follow_redirects=False)

    assert response.status_code == 503
    assert response.json() == {"error": {"code": "sign_in_unavailable"}}


def test_callback_without_configuration_returns_to_site(db_session: Session) -> None:
    response = TestClient(create_app()).get(
        CALLBACK, params={"code": "c", "state": "s"}, follow_redirects=False
    )

    assert error_of(response) == "sign_in_unavailable"


# --- successful sign-in -------------------------------------------------------------


def test_allowed_email_signs_up_and_is_signed_in(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    response = sign_in(client, google)

    assert error_of(response) is None
    cookies = response.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith("access_token="))
    refresh = next(c for c in cookies if c.startswith("refresh_token="))
    for cookie in (access, refresh):
        assert "HttpOnly" in cookie and "SameSite=lax" in cookie
        assert "Secure" not in cookie  # http://localhost in development
        assert "Path=/;" in cookie or cookie.endswith("Path=/")

    me = client.get("/api/v1/auth/me").json()
    assert me["email"] == EMAIL and me["display_name"] == "Demo User" and me["role"] == "user"
    identity = db_session.scalars(select(UserIdentity)).one()
    assert (identity.provider, identity.subject) == (Provider.GOOGLE, "google-subject-1")


def test_token_request_proves_pkce_and_sends_the_secret(
    client: TestClient, google: FakeGoogle, allowed: None
) -> None:
    query = start(client, google)
    client.get(CALLBACK, params={"code": "made-up-code", "state": query["state"]})

    sent = google.requests[0]
    verifier = sent["code_verifier"][0]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=")
    assert challenge.decode() == query["code_challenge"]
    assert sent["code"] == ["made-up-code"]
    assert sent["client_secret"] == ["made-up-client-secret"]
    assert sent["redirect_uri"] == ["http://localhost:5173/api/v1/auth/google/callback"]


def test_existing_admin_is_linked_by_email(
    client: TestClient, google: FakeGoogle, db_session: Session
) -> None:
    db_session.add(User(email=EMAIL, display_name="Admin", role=Role.ADMIN))
    db_session.commit()
    google.claims = {"email": "Demo@Example.TEST"}

    assert error_of(sign_in(client, google)) is None

    me = client.get("/api/v1/auth/me").json()
    assert me["role"] == "admin" and me["display_name"] == "Admin"
    assert count(db_session, User) == 1


def test_known_google_account_signs_in_even_after_its_email_changes(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    assert error_of(sign_in(client, google)) is None
    google.claims = {"email": "renamed@example.test"}

    assert error_of(sign_in(client, google)) is None
    assert count(db_session, User) == 1
    assert count(db_session, AuthSession) == 2


def test_open_mode_lets_anyone_sign_up(
    client: TestClient, google: FakeGoogle, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_setting(monkeypatch, "REGISTRATION_MODE", "open")

    assert error_of(sign_in(client, google)) is None
    assert count(db_session, User) == 1


@pytest.mark.parametrize(
    ("name", "expected"),
    [(None, "demo"), ("   ", "demo"), ("N" * 150, "N" * 100)],
)
def test_display_name_fallbacks(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    allowed: None,
    name: str | None,
    expected: str,
) -> None:
    google.claims = {"name": name}

    assert error_of(sign_in(client, google)) is None
    assert client.get("/api/v1/auth/me").json()["display_name"] == expected


# --- refused sign-in ----------------------------------------------------------------


def assert_refused(response: httpx2.Response, code: str, db_session: Session) -> None:
    assert error_of(response) == code
    assert not any(c.startswith("access_token=") for c in response.headers.get_list("set-cookie"))
    assert count(db_session, AuthSession) == 0


def test_email_not_on_the_allow_list_is_refused(
    client: TestClient, google: FakeGoogle, db_session: Session
) -> None:
    assert_refused(sign_in(client, google), "registration_closed", db_session)
    assert count(db_session, User) == 0


def test_invite_mode_refuses_new_people_without_an_invite(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    allowed: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_setting(monkeypatch, "REGISTRATION_MODE", "invite")

    assert_refused(sign_in(client, google), "registration_closed", db_session)


def test_disabled_user_is_refused(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    assert error_of(sign_in(client, google)) is None
    user = db_session.scalars(select(User)).one()
    user.is_active = False
    db_session.query(AuthSession).delete()
    db_session.commit()

    assert_refused(sign_in(client, google), "account_disabled", db_session)


def test_disabled_user_is_refused_before_linking(
    client: TestClient, google: FakeGoogle, db_session: Session
) -> None:
    db_session.add(User(email=EMAIL, display_name="Demo", is_active=False))
    db_session.commit()

    assert_refused(sign_in(client, google), "account_disabled", db_session)
    assert count(db_session, UserIdentity) == 0


def test_email_linked_to_another_google_account_is_refused(
    client: TestClient, google: FakeGoogle, db_session: Session
) -> None:
    user = User(email=EMAIL, display_name="Demo")
    user.identities.append(UserIdentity(provider=Provider.GOOGLE, subject="other-subject"))
    db_session.add(user)
    db_session.commit()

    assert_refused(sign_in(client, google), "account_conflict", db_session)


@pytest.mark.parametrize(
    "claims",
    [{"email_verified": False}, {"email_verified": None}, {"email": None}],
)
def test_unverified_email_is_refused(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    allowed: None,
    claims: dict[str, Any],
) -> None:
    google.claims = claims

    assert_refused(sign_in(client, google), "email_not_verified", db_session)


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "someone-elses-client"},
        {"iss": "https://evil.example.test"},
        {"nonce": "replayed-nonce"},
        {"exp": 1},
        {"sub": None},
    ],
)
def test_untrustworthy_id_token_is_refused(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    allowed: None,
    claims: dict[str, Any],
) -> None:
    google.claims = claims

    assert_refused(sign_in(client, google), "sign_in_failed", db_session)


def test_forged_state_is_refused(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    assert_refused(sign_in(client, google, state="forged"), "sign_in_failed", db_session)
    assert google.requests == []  # The code is never sent to Google.


def test_callback_without_a_started_flow_is_refused(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    response = client.get(
        CALLBACK, params={"code": "made-up-code", "state": "s"}, follow_redirects=False
    )

    assert_refused(response, "sign_in_failed", db_session)


def test_tampered_flow_cookie_is_refused(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    query = start(client, google)
    # Replace the real flow cookie (set by start) with a forged one.
    client.cookies.clear()
    client.cookies.set("google_sign_in", "tampered", path="/api/v1/auth/google")

    response = client.get(
        CALLBACK, params={"code": "c", "state": query["state"]}, follow_redirects=False
    )

    assert_refused(response, "sign_in_failed", db_session)


@pytest.mark.parametrize("body", [{"id_token": 123}, {"access_token": "no-id-token"}])
def test_malformed_token_response_is_refused(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    allowed: None,
    body: dict[str, Any],
) -> None:
    google.body = body

    assert_refused(sign_in(client, google), "sign_in_failed", db_session)


@pytest.mark.parametrize(("status", "network"), [(400, False), (200, True)])
def test_google_errors_are_refused(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    allowed: None,
    status: int,
    network: bool,
) -> None:
    google.status_code, google.fail_network = status, network

    assert_refused(sign_in(client, google), "sign_in_failed", db_session)


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"error": "access_denied"}, "sign_in_cancelled"),
        ({"error": "server_error"}, "sign_in_failed"),
        ({"state": ""}, "sign_in_failed"),
    ],
)
def test_callback_errors_from_google(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    params: dict[str, str],
    code: str,
) -> None:
    assert_refused(sign_in(client, google, **params), code, db_session)


# --- pieces -------------------------------------------------------------------------


def test_cookies_are_secure_on_https(
    client: TestClient, google: FakeGoogle, allowed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_setting(monkeypatch, "PUBLIC_URL", "https://lifebase.example.test")

    response = client.get(START, follow_redirects=False)

    assert "Secure" in response.headers["set-cookie"]


def test_http_client_dependency_yields_a_client() -> None:
    dependency = get_http_client()
    http = next(dependency)
    assert isinstance(http, httpx2.Client)
    http.close()


# --- Signing in with an invite ------------------------------------------------------


@dataclass
class Invite:
    watchlist_id: Any
    invite_id: Any
    token: str


@pytest.fixture
def owner_invite(db_session: Session) -> Invite:
    """A watchlist of another person with one open invite."""
    owner = User(email="owner@example.test", display_name="Owner", username="list_owner")
    db_session.add(owner)
    db_session.flush()
    view = create_watchlist(db_session, owner, "Demo list", max_owned=50)
    created = create_invite(
        db_session,
        view.watchlist,
        owner,
        lifetime=timedelta(days=7),
        max_open=20,
        max_members=50,
    )
    db_session.commit()
    return Invite(view.watchlist.id, created.invite.id, created.token)


def sign_in_with_invite(client: TestClient, google: FakeGoogle, token: str) -> httpx2.Response:
    response = client.get(START, params={"invite": token}, follow_redirects=False)
    assert response.status_code == 302
    query = parse_qs(urlparse(response.headers["location"]).query)
    google.nonce = query["nonce"][0]
    result: httpx2.Response = client.get(
        CALLBACK,
        params={"code": "made-up-code", "state": query["state"][0]},
        follow_redirects=False,
    )
    return result


def landing(response: httpx2.Response) -> str:
    assert response.status_code == 302
    location = urlparse(response.headers["location"])
    return location.path + (f"?{location.query}" if location.query else "")


def new_user(db_session: Session) -> User | None:
    db_session.expire_all()
    return db_session.scalars(select(User).where(User.email == EMAIL)).one_or_none()


def test_invite_mode_signs_up_a_new_person_who_joins_the_watchlist(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    owner_invite: Invite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_setting(monkeypatch, "REGISTRATION_MODE", "invite")

    response = sign_in_with_invite(client, google, owner_invite.token)

    # Straight to the site: the invite is already accepted (onboarding comes next).
    assert landing(response) == "/"
    user = new_user(db_session)
    assert user is not None
    assert db_session.get(WatchlistMember, (owner_invite.watchlist_id, user.id)) is not None
    assert [row.section for row in user.sections] == [Section.WATCHLIST]
    invite = db_session.get(WatchlistInvite, owner_invite.invite_id)
    assert invite is not None and invite.used_by == user.id
    # The pending invite does not stay in the browser.
    cookies = response.headers.get_list("set-cookie")
    assert any(c.startswith("pending_invite=") and "Max-Age=0" in c for c in cookies)


def test_invite_mode_refuses_a_used_or_expired_invite(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    owner_invite: Invite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_setting(monkeypatch, "REGISTRATION_MODE", "invite")
    invite = db_session.get(WatchlistInvite, owner_invite.invite_id)
    assert invite is not None
    invite.expires_at = utc_now() - timedelta(seconds=1)
    db_session.commit()

    assert_refused(
        sign_in_with_invite(client, google, owner_invite.token), "registration_closed", db_session
    )
    assert new_user(db_session) is None


def test_invite_mode_refuses_sign_up_into_a_full_watchlist(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    owner_invite: Invite,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_setting(monkeypatch, "REGISTRATION_MODE", "invite")
    set_setting(monkeypatch, "MAX_WATCHLIST_MEMBERS", "1")

    response = sign_in_with_invite(client, google, owner_invite.token)

    assert_refused(response, "watchlist_member_limit_reached", db_session)
    # Nothing is left half-done: no account, the invite stays open.
    assert new_user(db_session) is None
    invite = db_session.get(WatchlistInvite, owner_invite.invite_id)
    assert invite is not None and invite.used_at is None


def test_an_existing_user_with_an_invite_lands_on_the_invite_page(
    client: TestClient,
    google: FakeGoogle,
    db_session: Session,
    owner_invite: Invite,
    allowed: None,
) -> None:
    response = sign_in_with_invite(client, google, owner_invite.token)

    # They see where the invite leads and accept it there.
    assert landing(response) == f"/invite/{owner_invite.token}"
    user = new_user(db_session)
    assert user is not None
    assert db_session.get(WatchlistMember, (owner_invite.watchlist_id, user.id)) is None


def test_a_malformed_invite_is_not_kept(
    client: TestClient, google: FakeGoogle, db_session: Session, allowed: None
) -> None:
    response = client.get(START, params={"invite": "bad token!"}, follow_redirects=False)

    cookies = response.headers.get_list("set-cookie")
    assert not any(c.startswith("pending_invite=") and "Max-Age=0" not in c for c in cookies)
    assert landing(sign_in(client, google)) == "/"
