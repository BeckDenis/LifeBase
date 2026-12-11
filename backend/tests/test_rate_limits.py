"""Rate limiting: counters in the database, limits from settings. Made-up data only."""

import io
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.cli.manage_users import main as manage_users
from app.core.config import Settings, get_settings
from app.core.limits import Limit, parse_limit
from app.models import RateLimitCounter
from app.services.rate_limits import RateLimitedError, client_subject, hit, purge_expired
from tests.conftest import SignedInUser

START = "/api/v1/auth/google/start"
CALLBACK = "/api/v1/auth/google/callback"
AVATAR = "/api/v1/auth/me/avatar"
USERNAME_CHECK = "/api/v1/auth/username-availability"
NOON = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def set_limit(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    get_settings.cache_clear()


def png() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (32, 32)).save(output, format="PNG")
    return output.getvalue()


def counters(db_session: Session) -> int:
    db_session.expire_all()
    return db_session.scalar(select(func.count()).select_from(RateLimitCounter)) or 0


# --- Limit values ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "limit"),
    [
        ("30/15m", Limit(30, timedelta(minutes=15))),
        (" 1 / 1s ", Limit(1, timedelta(seconds=1))),
        ("20/1h", Limit(20, timedelta(hours=1))),
        ("5/1d", Limit(5, timedelta(days=1))),
    ],
)
def test_limits_are_read_from_text(text: str, limit: Limit) -> None:
    assert parse_limit(text) == limit


@pytest.mark.parametrize("text", ["30", "30/15", "0/1m", "5/2d", "5/0s", "x/1m", "5/1w"])
def test_invalid_limits_are_rejected(text: str) -> None:
    with pytest.raises(ValueError):
        parse_limit(text)


def test_limits_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_UPLOADS", "3/10m")

    assert Settings().rate_limit_uploads == Limit(3, timedelta(minutes=10))
    assert str(Settings().rate_limit_uploads) == "3/600s"
    monkeypatch.setenv("RATE_LIMIT_UPLOADS", "lots")
    with pytest.raises(ValidationError):
        Settings()


# --- Counting --------------------------------------------------------------------------


def test_requests_over_the_limit_are_refused_until_the_window_ends(db_session: Session) -> None:
    limit = Limit(2, timedelta(minutes=1))

    hit(db_session, "test:a", limit, now=NOON)
    hit(db_session, "test:a", limit, now=NOON + timedelta(seconds=10))
    with pytest.raises(RateLimitedError) as refused:
        hit(db_session, "test:a", limit, now=NOON + timedelta(seconds=15))

    # 45 seconds remain in the minute that started at noon.
    assert refused.value.retry_after == 45
    # Another key has its own counter; the next window starts again.
    hit(db_session, "test:b", limit, now=NOON + timedelta(seconds=15))
    hit(db_session, "test:a", limit, now=NOON + timedelta(minutes=1))
    hit(db_session, "test:a", limit, now=NOON + timedelta(minutes=1, seconds=1))


def test_expired_counters_are_purged(db_session: Session) -> None:
    hourly = Limit(10, timedelta(hours=1))
    hit(db_session, "test:old", hourly, now=NOON - timedelta(days=2))
    hit(db_session, "test:current", hourly, now=NOON)

    assert purge_expired(db_session, now=NOON) == 1
    db_session.commit()

    assert db_session.scalars(select(RateLimitCounter.key)).all() == ["test:current"]


def test_client_addresses_are_stored_only_as_keyed_hashes() -> None:
    subject = client_subject("203.0.113.7", "secret-one")

    assert "203.0.113.7" not in subject
    assert subject == client_subject("203.0.113.7", "secret-one")
    assert subject != client_subject("203.0.113.7", "secret-two")
    assert subject != client_subject("203.0.113.8", "secret-one")


def test_daily_purge_command_also_clears_expired_counters(db_session: Session) -> None:
    hit(db_session, "test:old", Limit(1, timedelta(hours=1)), now=NOON - timedelta(days=30))
    db_session.commit()
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)

    assert manage_users(["purge-deleted"], session_factory=sessionmaker(bind=engine)) == 0

    assert counters(db_session) == 0


# --- Limited endpoints -----------------------------------------------------------------


def test_avatar_uploads_are_limited_per_user(
    client: TestClient,
    user_a: SignedInUser,
    user_b: SignedInUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_limit(monkeypatch, "RATE_LIMIT_UPLOADS", "2/1h")
    upload = {"file": ("a.png", png(), "image/png")}

    statuses = [client.put(AVATAR, files=upload, headers=user_a.headers).status_code for _ in "12"]
    refused = client.put(AVATAR, files=upload, headers=user_a.headers)

    assert statuses == [200, 200]
    assert refused.status_code == 429
    assert refused.json() == {"error": {"code": "rate_limited"}}
    assert 1 <= int(refused.headers["Retry-After"]) <= 3600
    # Another user is not affected.
    assert client.put(AVATAR, files=upload, headers=user_b.headers).status_code == 200


def test_username_checks_are_limited_per_user(
    client: TestClient, user_a: SignedInUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_limit(monkeypatch, "RATE_LIMIT_USERNAME_CHECKS", "1/1m")
    params = {"username": "free_name"}

    assert client.get(USERNAME_CHECK, params=params, headers=user_a.headers).status_code == 200
    assert client.get(USERNAME_CHECK, params=params, headers=user_a.headers).status_code == 429


def test_sign_in_attempts_are_limited_per_address(
    client: TestClient,
    db_session: Session,
    auth_settings: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_limit(monkeypatch, "RATE_LIMIT_SIGN_IN", "2/15m")

    first = client.get(START, follow_redirects=False)
    # The callback counts in the same bucket: this is the second request.
    callback = client.get(CALLBACK, params={"error": "access_denied"}, follow_redirects=False)
    refused = client.get(START, follow_redirects=False)
    refused_callback = client.get(CALLBACK, follow_redirects=False)

    assert first.headers["location"].startswith("https://accounts.google.com/")
    assert "sign_in_error=sign_in_cancelled" in callback.headers["location"]
    for response in (refused, refused_callback):
        # Browser navigation: back to the site with an error code the site translates.
        assert response.status_code == 302
        query = parse_qs(urlsplit(response.headers["location"]).query)
        assert query == {"sign_in_error": ["rate_limited"]}
    # Only a hash of the address is stored.
    keys = db_session.scalars(select(RateLimitCounter.key)).all()
    assert keys and all(key.startswith("sign_in:ip:") for key in keys)
    assert not any("testclient" in key for key in keys)
