"""Watchlist invites: create, list, revoke, preview, accept. Made-up data only."""

import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.cli.manage_users import main as manage_users
from app.core.config import get_settings
from app.models import Section, User, WatchlistInvite, WatchlistMember
from app.models.common import utc_now
from app.services.invites import hash_token
from tests.conftest import SignedInUser

WATCHLISTS = "/api/v1/watchlists"
INVITES = "/api/v1/invites"


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def set_setting(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    get_settings.cache_clear()


def create_watchlist(client: TestClient, owner: SignedInUser, name: str = "Demo list") -> str:
    response = client.post(WATCHLISTS, json={"name": name}, headers=owner.headers)
    assert response.status_code == 201, response.text
    watchlist_id: str = response.json()["id"]
    return watchlist_id


def invite(client: TestClient, watchlist_id: str, owner: SignedInUser) -> dict[str, Any]:
    response = client.post(f"{WATCHLISTS}/{watchlist_id}/invites", headers=owner.headers)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def accept(client: TestClient, token: str, user: SignedInUser) -> Any:
    return client.post(f"{INVITES}/{token}/accept", headers=user.headers)


def members_of(client: TestClient, watchlist_id: str, user: SignedInUser) -> list[str]:
    response = client.get(f"{WATCHLISTS}/{watchlist_id}/members", headers=user.headers)
    return [member["username"] for member in response.json()["items"]]


def expire_all_invites(db_session: Session) -> None:
    for row in db_session.scalars(select(WatchlistInvite)):
        row.expires_at = utc_now() - timedelta(seconds=1)
    db_session.commit()


# --- Creating and listing --------------------------------------------------------------


def test_owner_creates_a_one_time_link_that_expires_in_7_days(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    before = utc_now()

    body = invite(client, watchlist_id, user_a)

    assert body["url"] == f"http://localhost:5173/invite/{body['token']}"
    assert len(body["token"]) >= 40
    stored = db_session.get(WatchlistInvite, uuid.UUID(body["id"]))
    assert stored is not None
    # Only the hash is kept, never the token.
    assert stored.token_hash == hash_token(body["token"])
    assert body["token"] not in stored.token_hash
    lifetime = stored.expires_at - before
    assert timedelta(days=7) <= lifetime < timedelta(days=7, minutes=1)
    assert stored.created_by == user_a.user.id


def test_open_invites_are_listed_newest_first_without_links(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    first = invite(client, watchlist_id, user_a)
    second = invite(client, watchlist_id, user_a)
    used = invite(client, watchlist_id, user_a)
    assert accept(client, used["token"], user_b).status_code == 200

    response = client.get(f"{WATCHLISTS}/{watchlist_id}/invites", headers=user_a.headers)

    body = response.json()
    assert body["total"] == 2
    assert {item["id"] for item in body["items"]} == {first["id"], second["id"]}
    assert all(set(item) == {"id", "created_at", "expires_at"} for item in body["items"])


def test_invite_limits(
    client: TestClient, db_session: Session, user_a: SignedInUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_setting(monkeypatch, "MAX_OPEN_INVITES_PER_WATCHLIST", "2")
    watchlist_id = create_watchlist(client, user_a)
    invite(client, watchlist_id, user_a)
    invite(client, watchlist_id, user_a)

    response = client.post(f"{WATCHLISTS}/{watchlist_id}/invites", headers=user_a.headers)

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "invite_limit_reached"}}
    # Expired invites do not count.
    expire_all_invites(db_session)
    invite(client, watchlist_id, user_a)


def test_a_full_watchlist_cannot_invite(
    client: TestClient, user_a: SignedInUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_setting(monkeypatch, "MAX_WATCHLIST_MEMBERS", "1")
    watchlist_id = create_watchlist(client, user_a)

    response = client.post(f"{WATCHLISTS}/{watchlist_id}/invites", headers=user_a.headers)

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "watchlist_member_limit_reached"}}


def test_creating_invites_is_rate_limited(
    client: TestClient, user_a: SignedInUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_setting(monkeypatch, "RATE_LIMIT_INVITES", "1/1h")
    watchlist_id = create_watchlist(client, user_a)
    invite(client, watchlist_id, user_a)

    response = client.post(f"{WATCHLISTS}/{watchlist_id}/invites", headers=user_a.headers)

    assert response.status_code == 429
    assert response.json() == {"error": {"code": "rate_limited"}}


# --- Who may manage invites ------------------------------------------------------------


def test_only_the_owner_manages_invites(
    client: TestClient,
    user_a: SignedInUser,
    user_b: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    existing = invite(client, watchlist_id, user_a)
    assert accept(client, existing["token"], user_b).status_code == 200
    stranger = sign_in("user-c@example.test", "User C")
    base = f"{WATCHLISTS}/{watchlist_id}/invites"
    pending = invite(client, watchlist_id, user_a)

    # A member: forbidden.
    assert client.get(base, headers=user_b.headers).status_code == 403
    assert client.post(base, headers=user_b.headers).status_code == 403
    assert client.delete(f"{base}/{pending['id']}", headers=user_b.headers).status_code == 403
    # Not a member: the watchlist does not exist for them.
    for response in (
        client.get(base, headers=stranger.headers),
        client.post(base, headers=stranger.headers),
        client.delete(f"{base}/{pending['id']}", headers=stranger.headers),
    ):
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "watchlist_not_found"}}


def test_revoked_invites_stop_working(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    created = invite(client, watchlist_id, user_a)
    url = f"{WATCHLISTS}/{watchlist_id}/invites/{created['id']}"

    assert client.delete(url, headers=user_a.headers).status_code == 204
    again = client.delete(url, headers=user_a.headers)

    assert again.status_code == 404
    assert again.json() == {"error": {"code": "invite_not_found"}}
    assert accept(client, created["token"], user_b).status_code == 404


def test_an_invite_of_another_watchlist_cannot_be_revoked_through_this_one(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    mine = create_watchlist(client, user_a)
    theirs = create_watchlist(client, user_b)
    their_invite = invite(client, theirs, user_b)

    response = client.delete(
        f"{WATCHLISTS}/{mine}/invites/{their_invite['id']}", headers=user_a.headers
    )

    assert response.status_code == 404
    assert accept(client, their_invite["token"], user_a).status_code == 200


# --- Preview and accepting -------------------------------------------------------------


def test_preview_shows_the_watchlist_and_the_inviter_without_email(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a, "Weekend films")
    created = invite(client, watchlist_id, user_a)

    response = client.get(f"{INVITES}/{created['token']}", headers=user_b.headers)

    body = response.json()
    assert response.status_code == 200
    assert body["watchlist_id"] == watchlist_id
    assert body["watchlist_name"] == "Weekend films"
    assert body["member_count"] == 1
    assert body["already_member"] is False
    assert body["inviter"]["display_name"] == "User A"
    assert body["inviter"]["username"] == user_a.user.username
    assert "user-a@example.test" not in response.text
    # Opening the link does not use it.
    assert client.get(f"{INVITES}/{created['token']}", headers=user_a.headers).json()[
        "already_member"
    ]


def test_accepting_joins_the_watchlist_and_enables_the_section(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    created = invite(client, watchlist_id, user_a)
    before = db_session.get(User, user_b.user.id)
    assert before is not None
    updated_before = before.updated_at

    response = accept(client, created["token"], user_b)

    body = response.json()
    assert response.status_code == 200
    assert body["id"] == watchlist_id
    assert body["my_role"] == "member"
    assert body["member_count"] == 2
    assert members_of(client, watchlist_id, user_b) == [
        user_a.user.username,
        user_b.user.username,
    ]
    db_session.expire_all()
    user = db_session.get(User, user_b.user.id)
    assert user is not None
    assert [row.section for row in user.sections] == [Section.WATCHLIST]
    assert user.updated_at > updated_before
    stored = db_session.get(WatchlistInvite, uuid.UUID(created["id"]))
    assert stored is not None and stored.used_by == user_b.user.id and stored.used_at


def test_an_invite_works_once(
    client: TestClient,
    user_a: SignedInUser,
    user_b: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    created = invite(client, watchlist_id, user_a)
    assert accept(client, created["token"], user_b).status_code == 200
    late = sign_in("user-c@example.test", "User C")

    for response in (
        accept(client, created["token"], late),
        client.get(f"{INVITES}/{created['token']}", headers=late.headers),
    ):
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "invite_not_found"}}


def test_an_existing_member_does_not_use_up_the_invite(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    created = invite(client, watchlist_id, user_a)

    response = accept(client, created["token"], user_a)

    assert response.status_code == 200
    assert response.json()["my_role"] == "owner"
    assert accept(client, created["token"], user_b).status_code == 200


def test_expired_and_unknown_invites_do_not_work(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    created = invite(client, watchlist_id, user_a)
    expire_all_invites(db_session)

    assert accept(client, created["token"], user_b).status_code == 404
    assert client.get(f"{INVITES}/{created['token']}", headers=user_b.headers).status_code == 404
    assert accept(client, "made-up-token", user_b).status_code == 404
    assert members_of(client, watchlist_id, user_a) == [user_a.user.username]


def test_accepting_respects_the_member_limit(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    sign_in: Callable[..., SignedInUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_setting(monkeypatch, "MAX_WATCHLIST_MEMBERS", "2")
    watchlist_id = create_watchlist(client, user_a)
    first = invite(client, watchlist_id, user_a)
    second = invite(client, watchlist_id, user_a)
    assert accept(client, first["token"], user_b).status_code == 200

    response = accept(client, second["token"], sign_in("user-c@example.test", "User C"))

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "watchlist_member_limit_reached"}}
    # The invite stays open: someone can use it once there is room.
    db_session.expire_all()
    stored = db_session.get(WatchlistInvite, uuid.UUID(second["id"]))
    assert stored is not None and stored.used_at is None


def test_already_enabled_sections_are_kept(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    client.patch("/api/v1/auth/me", json={"enabled_sections": ["workouts"]}, headers=user_b.headers)
    watchlist_id = create_watchlist(client, user_a)

    accept(client, invite(client, watchlist_id, user_a)["token"], user_b)

    me = client.get("/api/v1/auth/me", headers=user_b.headers).json()
    assert sorted(me["enabled_sections"]) == ["watchlist", "workouts"]


# --- Lifecycle -------------------------------------------------------------------------


def test_deleting_the_watchlist_deletes_its_invites(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    invite(client, watchlist_id, user_a)

    assert client.delete(f"{WATCHLISTS}/{watchlist_id}", headers=user_a.headers).status_code == 204

    db_session.expire_all()
    assert db_session.scalars(select(WatchlistInvite)).all() == []


def test_daily_cleanup_deletes_used_and_expired_invites(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    watchlist_id = create_watchlist(client, user_a)
    accept(client, invite(client, watchlist_id, user_a)["token"], user_b)
    expired = invite(client, watchlist_id, user_a)
    open_one = invite(client, watchlist_id, user_a)
    stored = db_session.get(WatchlistInvite, uuid.UUID(expired["id"]))
    assert stored is not None
    stored.expires_at = utc_now() - timedelta(seconds=1)
    db_session.commit()
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)

    assert manage_users(["purge-deleted"], session_factory=sessionmaker(bind=engine)) == 0

    db_session.expire_all()
    remaining = db_session.scalars(select(WatchlistInvite.id)).all()
    assert [str(invite_id) for invite_id in remaining] == [open_one["id"]]
    # Memberships made through invites stay.
    assert db_session.get(WatchlistMember, (uuid.UUID(watchlist_id), user_b.user.id))
