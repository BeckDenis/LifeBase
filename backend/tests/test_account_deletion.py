"""Account deletion with a grace period. Made-up demo values only."""

import io
import uuid
from collections.abc import Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.cli.manage_users import main as manage_users
from app.core.storage import LocalFileStorage, get_storage
from app.models import (
    AuthSession,
    Base,
    Provider,
    Title,
    TitleKind,
    TitleRating,
    User,
    UserIdentity,
)
from app.models.common import utc_now
from app.services.account_deletion import purge_due_accounts
from tests.conftest import SignedInUser

ME = "/api/v1/auth/me"
DELETION = "/api/v1/auth/me/deletion"
WEB_ORIGIN = {"Origin": "http://localhost:5173"}


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def reload(db_session: Session, user_id: object) -> User | None:
    db_session.expire_all()
    return db_session.get(User, user_id)


def request_deletion(client: TestClient, signed_in: SignedInUser) -> dict[str, str]:
    response = client.post(
        DELETION, json={"confirm_email": signed_in.user.email}, headers=signed_in.headers
    )
    assert response.status_code == 200
    body: dict[str, str] = response.json()
    return body


def png() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (64, 64)).save(output, format="PNG")
    return output.getvalue()


def rows_of(db_session: Session, user_id: object) -> dict[str, int]:
    """Rows that reference the user in every table with a foreign key to users.

    Generic on purpose: a table added later is checked without changing this test.
    """
    counts: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if any(fk.column.table.name == "users" for fk in column.foreign_keys):
                counts[f"{table.name}.{column.name}"] = (
                    db_session.scalar(
                        select(func.count()).select_from(table).where(column == user_id)
                    )
                    or 0
                )
    return counts


def test_deletion_is_scheduled_in_30_days_and_signs_out(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    before = utc_now()
    body = request_deletion(client, user_a)

    user = reload(db_session, user_a.user.id)
    assert user is not None and user.deletion_scheduled_at is not None
    assert timedelta(days=30) <= user.deletion_scheduled_at - before < timedelta(days=30, minutes=1)
    assert body["deletion_scheduled_at"].endswith("Z")
    # Every session ends at once, so the old token no longer works.
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        )
        == 0
    )
    assert client.get(ME, headers=user_a.headers).status_code == 401


def test_deletion_clears_the_browser_session(client: TestClient, user_a: SignedInUser) -> None:
    client.cookies.set("access_token", user_a.tokens.access_token, path="/api")

    response = client.post(DELETION, json={"confirm_email": user_a.user.email}, headers=WEB_ORIGIN)

    assert response.status_code == 200
    assert 'access_token=""' in response.headers["set-cookie"]


def test_grace_period_comes_from_settings(
    client: TestClient, db_session: Session, user_a: SignedInUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACCOUNT_DELETION_GRACE_DAYS", "7")
    from app.core.config import get_settings

    get_settings.cache_clear()
    before = utc_now()
    request_deletion(client, user_a)

    user = reload(db_session, user_a.user.id)
    assert user is not None and user.deletion_scheduled_at is not None
    assert user.deletion_scheduled_at - before < timedelta(days=7, minutes=1)


@pytest.mark.parametrize("typed", ["USER-A@example.test", "  user-a@example.test "])
def test_email_is_compared_like_at_sign_in(
    client: TestClient, user_a: SignedInUser, typed: str
) -> None:
    response = client.post(DELETION, json={"confirm_email": typed}, headers=user_a.headers)

    assert response.status_code == 200


def test_wrong_email_changes_nothing(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    response = client.post(
        DELETION, json={"confirm_email": user_b.user.email}, headers=user_a.headers
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "email_mismatch"
    user = reload(db_session, user_a.user.id)
    assert user is not None and user.deletion_scheduled_at is None
    assert client.get(ME, headers=user_a.headers).status_code == 200


def test_signing_in_again_allows_only_the_profile_and_cancelling(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    request_deletion(client, user_a)
    # A new session, as after signing in with Google again.
    from pydantic import SecretStr

    from app.models import ClientType
    from app.services.auth_sessions import create_session
    from tests.conftest import TEST_SECRET_KEY

    user = reload(db_session, user_a.user.id)
    assert user is not None
    again = SignedInUser(
        user, create_session(db_session, user, ClientType.WEB, SecretStr(TEST_SECRET_KEY))
    )
    db_session.commit()

    me = client.get(ME, headers=again.headers)
    assert me.status_code == 200
    assert me.json()["deletion_scheduled_at"] is not None

    blocked = client.patch(ME, json={"theme": "dark"}, headers=again.headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "account_pending_deletion"

    cancelled = client.delete(DELETION, headers=again.headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["deletion_scheduled_at"] is None
    assert client.patch(ME, json={"theme": "dark"}, headers=again.headers).status_code == 200


def test_asking_again_keeps_the_first_date(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    user = reload(db_session, user_a.user.id)
    assert user is not None
    first = utc_now() + timedelta(days=3)
    user.deletion_scheduled_at = first
    db_session.commit()
    # The account is pending, so the API refuses a second request; the service keeps it.
    from app.services.account_deletion import request_deletion as schedule

    assert schedule(db_session, user, confirm_email=user.email, grace_days=30) == first


def test_cancelling_without_a_request_does_nothing(
    client: TestClient, user_a: SignedInUser
) -> None:
    response = client.delete(DELETION, headers=user_a.headers)

    assert response.status_code == 200
    assert response.json()["deletion_scheduled_at"] is None


def test_one_user_cannot_affect_another(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    request_deletion(client, user_a)
    client.delete(DELETION, headers=user_b.headers)

    a = reload(db_session, user_a.user.id)
    b = reload(db_session, user_b.user.id)
    assert a is not None and a.deletion_scheduled_at is not None
    assert b is not None and b.deletion_scheduled_at is None
    assert client.get(ME, headers=user_b.headers).status_code == 200


def test_anonymous_requests_are_rejected(client: TestClient) -> None:
    assert client.post(DELETION, json={"confirm_email": "x@example.test"}).status_code == 401
    assert client.delete(DELETION).status_code == 401


def test_purge_removes_all_of_the_users_data(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    # Give user A data in every kind of table that exists so far.
    client.patch(ME, json={"enabled_sections": ["workouts", "watchlist"]}, headers=user_a.headers)
    db_session.add(UserIdentity(user_id=user_a.user.id, provider=Provider.GOOGLE, subject="a-1"))
    db_session.commit()
    own = client.post("/api/v1/watchlists", json={"name": "Demo list"}, headers=user_a.headers)
    client.post(f"/api/v1/watchlists/{own.json()['id']}/invites", headers=user_a.headers)
    # User A joins user B's watchlist by an invite (used_by).
    theirs = client.post("/api/v1/watchlists", json={"name": "B list"}, headers=user_b.headers)
    link = client.post(f"/api/v1/watchlists/{theirs.json()['id']}/invites", headers=user_b.headers)
    client.post(f"/api/v1/invites/{link.json()['token']}/accept", headers=user_a.headers)
    # User A rates an entry in user B's watchlist (the entry stays after the purge).
    entry = Title(watchlist_id=uuid.UUID(theirs.json()["id"]), title="Demo", kind=TitleKind.MOVIE)
    entry.ratings = [TitleRating(user_id=user_a.user.id, rating=7)]
    db_session.add(entry)
    db_session.commit()
    client.put(
        "/api/v1/auth/me/avatar",
        files={"file": ("a.png", png(), "image/png")},
        headers=user_a.headers,
    )
    client.put(
        "/api/v1/auth/me/avatar",
        files={"file": ("b.png", png(), "image/png")},
        headers=user_b.headers,
    )
    files = get_storage()
    assert isinstance(files, LocalFileStorage)
    assert len(list(files.root.rglob("*.webp"))) == 2
    a_id, b_id = user_a.user.id, user_b.user.id
    assert all(count > 0 for count in rows_of(db_session, a_id).values())
    b_rows = rows_of(db_session, b_id)

    request_deletion(client, user_a)
    assert purge_due_accounts(db_session, get_storage()) == []  # not due yet
    deleted = purge_due_accounts(db_session, get_storage(), now=utc_now() + timedelta(days=31))
    db_session.commit()

    assert deleted == ["user-a@example.test"]
    assert reload(db_session, a_id) is None
    assert all(count == 0 for count in rows_of(db_session, a_id).values())
    # User A's rating went with the account; the entry in user B's watchlist stays.
    assert db_session.scalar(select(func.count()).select_from(Title)) == 1
    # Other users keep everything.
    assert reload(db_session, b_id) is not None
    assert rows_of(db_session, b_id) == b_rows
    # The purged user's files are gone too; user B's picture stays.
    assert len(list(files.root.rglob("*.webp"))) == 1


def test_purge_command(
    db_session: Session, user_a: SignedInUser, capsys: pytest.CaptureFixture[str]
) -> None:
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)
    factory = sessionmaker(bind=engine)
    user = reload(db_session, user_a.user.id)
    assert user is not None
    user.deletion_scheduled_at = utc_now() - timedelta(seconds=1)
    db_session.commit()
    db_session.expunge_all()

    assert manage_users(["list"], session_factory=factory) == 0
    assert "(deletion " in capsys.readouterr().out
    assert manage_users(["purge-deleted"], session_factory=factory) == 0
    output = capsys.readouterr().out

    assert "Deleted user-a@example.test." in output
    assert "1 account(s) deleted." in output
    # Another session deleted the row: ask the database, not this session's cache.
    assert db_session.scalar(select(func.count()).select_from(User)) == 0
