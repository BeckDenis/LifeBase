"""Watchlists: create, list, rename, delete; access only for members. Made-up data only."""

import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import get_storage
from app.models import Watchlist, WatchlistMember, WatchlistRole
from app.models.common import utc_now
from app.services.account_deletion import purge_due_accounts
from app.services.watchlists import leave_watchlist
from tests.conftest import SignedInUser

WATCHLISTS = "/api/v1/watchlists"


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def create(client: TestClient, signed_in: SignedInUser, name: str = "Demo list") -> dict[str, Any]:
    response = client.post(WATCHLISTS, json={"name": name}, headers=signed_in.headers)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def add_member(
    db_session: Session, watchlist_id: str, signed_in: SignedInUser, joined_days_ago: int = 0
) -> None:
    """Invites come in step 6.5; until then members are added directly."""
    db_session.add(
        WatchlistMember(
            watchlist_id=uuid.UUID(watchlist_id),
            user_id=signed_in.user.id,
            role=WatchlistRole.MEMBER,
            created_at=utc_now() - timedelta(days=joined_days_ago),
        )
    )
    db_session.commit()


def reload_watchlist(db_session: Session, watchlist_id: str) -> Watchlist | None:
    db_session.expire_all()
    return db_session.get(Watchlist, uuid.UUID(watchlist_id))


def role_of(db_session: Session, watchlist_id: str, signed_in: SignedInUser) -> str | None:
    db_session.expire_all()
    membership = db_session.get(WatchlistMember, (uuid.UUID(watchlist_id), signed_in.user.id))
    return None if membership is None else membership.role.value


# --- Create and list -----------------------------------------------------------------


def test_creator_becomes_the_owner_and_only_member(
    client: TestClient, user_a: SignedInUser
) -> None:
    body = create(client, user_a, "  Weekend movies  ")

    assert body["name"] == "Weekend movies"
    assert body["my_role"] == "owner"
    assert body["member_count"] == 1
    assert body["created_at"] == body["updated_at"]
    assert body["created_at"].endswith("Z")


@pytest.mark.parametrize(
    "payload", [{"name": ""}, {"name": "   "}, {"name": "x" * 101}, {}, {"name": "A", "x": 1}]
)
def test_invalid_names_are_rejected(
    client: TestClient, user_a: SignedInUser, payload: dict[str, object]
) -> None:
    response = client.post(WATCHLISTS, json=payload, headers=user_a.headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_shows_only_the_users_watchlists_oldest_first(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    first = create(client, user_a, "First")
    second = create(client, user_a, "Second")
    create(client, user_b, "Not yours")

    body = client.get(WATCHLISTS, headers=user_a.headers).json()

    assert [item["id"] for item in body["items"]] == [first["id"], second["id"]]
    assert body["total"] == 2
    assert (body["limit"], body["offset"]) == (50, 0)


def test_list_includes_watchlists_the_user_is_a_member_of(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    body = client.get(WATCHLISTS, headers=user_b.headers).json()

    assert [(item["id"], item["my_role"], item["member_count"]) for item in body["items"]] == [
        (shared["id"], "member", 2)
    ]


def test_list_is_paginated(client: TestClient, user_a: SignedInUser) -> None:
    ids = [create(client, user_a, f"List {number}")["id"] for number in range(5)]

    body = client.get(WATCHLISTS, params={"limit": 2, "offset": 2}, headers=user_a.headers).json()

    assert [item["id"] for item in body["items"]] == ids[2:4]
    assert (body["total"], body["limit"], body["offset"]) == (5, 2, 2)


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_page_parameters_are_checked(
    client: TestClient, user_a: SignedInUser, params: dict[str, int]
) -> None:
    response = client.get(WATCHLISTS, params=params, headers=user_a.headers)

    assert response.status_code == 422


# --- Limit ---------------------------------------------------------------------------


def test_owner_limit_comes_from_settings(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_WATCHLISTS_PER_OWNER", "2")
    get_settings.cache_clear()
    create(client, user_a)
    create(client, user_a)
    # Being a member of someone else's watchlist does not count.
    add_member(db_session, create(client, user_b)["id"], user_a)

    response = client.post(WATCHLISTS, json={"name": "Third"}, headers=user_a.headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "watchlist_limit_reached"


# --- Read, rename, delete: who may do what -------------------------------------------


def test_member_reads_a_watchlist(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    response = client.get(f"{WATCHLISTS}/{shared['id']}", headers=user_b.headers)

    assert response.status_code == 200
    assert response.json()["my_role"] == "member"


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_non_members_get_not_found(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    method: str,
) -> None:
    watchlist = create(client, user_a, "Private")
    body = {"name": "Taken over"} if method == "PATCH" else None

    response = client.request(
        method, f"{WATCHLISTS}/{watchlist['id']}", json=body, headers=user_b.headers
    )
    missing = client.request(
        method, f"{WATCHLISTS}/{uuid.uuid4()}", json=body, headers=user_b.headers
    )

    # The same answer as for a watchlist that does not exist: nothing is revealed.
    assert response.status_code == missing.status_code == 404
    assert response.json() == missing.json()
    assert response.json()["error"]["code"] == "watchlist_not_found"
    unchanged = reload_watchlist(db_session, watchlist["id"])
    assert unchanged is not None and unchanged.name == "Private"


def test_owner_renames(client: TestClient, user_a: SignedInUser) -> None:
    watchlist = create(client, user_a)

    response = client.patch(
        f"{WATCHLISTS}/{watchlist['id']}", json={"name": " New name "}, headers=user_a.headers
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New name"
    assert response.json()["updated_at"] > watchlist["updated_at"]


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_members_may_not_rename_or_delete(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    method: str,
) -> None:
    shared = create(client, user_a, "Shared")
    add_member(db_session, shared["id"], user_b)
    body = {"name": "Renamed"} if method == "PATCH" else None

    response = client.request(
        method, f"{WATCHLISTS}/{shared['id']}", json=body, headers=user_b.headers
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "watchlist_owner_only"
    unchanged = reload_watchlist(db_session, shared["id"])
    assert unchanged is not None and unchanged.name == "Shared"


def test_owner_deletes_the_watchlist_for_everyone(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    response = client.delete(f"{WATCHLISTS}/{shared['id']}", headers=user_a.headers)

    assert response.status_code == 204
    assert reload_watchlist(db_session, shared["id"]) is None
    assert role_of(db_session, shared["id"], user_b) is None
    assert client.get(WATCHLISTS, headers=user_b.headers).json()["total"] == 0


# --- Leaving and account purge: the watchlist passes on ------------------------------


def test_when_the_owner_leaves_the_longest_standing_member_takes_over(
    client: TestClient,
    db_session: Session,
    sign_in: Callable[..., SignedInUser],
) -> None:
    owner = sign_in("owner@example.test")
    newer = sign_in("newer@example.test")
    older = sign_in("older@example.test")
    shared = create(client, owner)
    add_member(db_session, shared["id"], newer, joined_days_ago=1)
    add_member(db_session, shared["id"], older, joined_days_ago=5)
    watchlist = reload_watchlist(db_session, shared["id"])
    assert watchlist is not None

    leave_watchlist(db_session, watchlist, owner.user.id)
    db_session.commit()

    watchlist = reload_watchlist(db_session, shared["id"])
    assert watchlist is not None and watchlist.owner_id == older.user.id
    assert role_of(db_session, shared["id"], older) == "owner"
    assert role_of(db_session, shared["id"], newer) == "member"
    assert role_of(db_session, shared["id"], owner) is None


def test_a_member_leaving_changes_nothing_else(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)
    watchlist = reload_watchlist(db_session, shared["id"])
    assert watchlist is not None

    leave_watchlist(db_session, watchlist, user_b.user.id)
    # Leaving twice, or a stranger "leaving", does nothing.
    leave_watchlist(db_session, watchlist, user_b.user.id)
    db_session.commit()

    watchlist = reload_watchlist(db_session, shared["id"])
    assert watchlist is not None and watchlist.owner_id == user_a.user.id
    assert role_of(db_session, shared["id"], user_b) is None


def test_the_last_member_leaving_deletes_the_watchlist(
    client: TestClient, db_session: Session, user_a: SignedInUser
) -> None:
    alone = create(client, user_a)
    watchlist = reload_watchlist(db_session, alone["id"])
    assert watchlist is not None

    leave_watchlist(db_session, watchlist, user_a.user.id)
    db_session.commit()

    assert reload_watchlist(db_session, alone["id"]) is None


def test_purging_the_owner_passes_shared_watchlists_on_and_deletes_the_rest(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a, "Shared")
    add_member(db_session, shared["id"], user_b)
    alone = create(client, user_a, "Alone")
    others = create(client, user_b, "Belongs to B")
    add_member(db_session, others["id"], user_a)
    client.post(
        "/api/v1/auth/me/deletion",
        json={"confirm_email": user_a.user.email},
        headers=user_a.headers,
    )

    purge_due_accounts(db_session, get_storage(), now=utc_now() + timedelta(days=31))
    db_session.commit()

    passed_on = reload_watchlist(db_session, shared["id"])
    assert passed_on is not None and passed_on.owner_id == user_b.user.id
    assert role_of(db_session, shared["id"], user_b) == "owner"
    assert reload_watchlist(db_session, alone["id"]) is None
    kept = reload_watchlist(db_session, others["id"])
    assert kept is not None and kept.owner_id == user_b.user.id
    assert (
        client.get(f"{WATCHLISTS}/{others['id']}", headers=user_b.headers).json()["member_count"]
        == 1
    )


# --- Members: list, leave, remove, transfer ------------------------------------------


def members_url(watchlist_id: str) -> str:
    return f"{WATCHLISTS}/{watchlist_id}/members"


def test_members_see_each_others_name_nickname_avatar_and_role_but_not_email(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    member = sign_in(
        "member@example.test", "Member", username="demo_member", default_avatar="avatar_03"
    )
    shared = create(client, user_a)
    add_member(db_session, shared["id"], member)

    response = client.get(members_url(shared["id"]), headers=member.headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    owner, joined = body["items"]
    assert (owner["user_id"], owner["role"]) == (str(user_a.user.id), "owner")
    assert joined == {
        "user_id": str(member.user.id),
        "display_name": "Member",
        "username": "demo_member",
        "default_avatar": "avatar_03",
        "avatar_url": None,
        "role": "member",
        "joined_at": joined["joined_at"],
    }
    assert "example.test" not in response.text


def test_members_list_is_paginated(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    body = client.get(
        members_url(shared["id"]), params={"limit": 1, "offset": 1}, headers=user_a.headers
    ).json()

    assert [item["user_id"] for item in body["items"]] == [str(user_b.user.id)]
    assert body["total"] == 2


def test_a_member_leaves(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    response = client.delete(
        f"{members_url(shared['id'])}/{user_b.user.id}", headers=user_b.headers
    )

    assert response.status_code == 204
    assert role_of(db_session, shared["id"], user_b) is None
    assert client.get(f"{WATCHLISTS}/{shared['id']}", headers=user_b.headers).status_code == 404


def test_the_owner_leaving_through_the_api_passes_the_watchlist_on(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    response = client.delete(
        f"{members_url(shared['id'])}/{user_a.user.id}", headers=user_a.headers
    )

    assert response.status_code == 204
    assert role_of(db_session, shared["id"], user_b) == "owner"
    assert (
        client.get(f"{WATCHLISTS}/{shared['id']}", headers=user_b.headers).json()["my_role"]
        == "owner"
    )


def test_the_owner_removes_a_member(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    response = client.delete(
        f"{members_url(shared['id'])}/{user_b.user.id}", headers=user_a.headers
    )

    assert response.status_code == 204
    assert role_of(db_session, shared["id"], user_b) is None
    assert role_of(db_session, shared["id"], user_a) == "owner"


def test_a_member_may_not_remove_others(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    other = sign_in("other@example.test")
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)
    add_member(db_session, shared["id"], other)

    for target in (other, user_a):
        response = client.delete(
            f"{members_url(shared['id'])}/{target.user.id}", headers=user_b.headers
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "watchlist_owner_only"
    assert role_of(db_session, shared["id"], other) == "member"
    assert role_of(db_session, shared["id"], user_a) == "owner"


def test_removing_someone_who_is_not_a_member(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)

    response = client.delete(
        f"{members_url(shared['id'])}/{user_b.user.id}", headers=user_a.headers
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "watchlist_member_not_found"


@pytest.mark.parametrize("action", ["list", "leave", "remove", "transfer"])
def test_non_members_cannot_reach_the_people_of_a_watchlist(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    sign_in: Callable[..., SignedInUser],
    action: str,
) -> None:
    member = sign_in("member@example.test")
    shared = create(client, user_a)
    add_member(db_session, shared["id"], member)
    url = members_url(shared["id"])
    requests = {
        "list": lambda: client.get(url, headers=user_b.headers),
        "leave": lambda: client.delete(f"{url}/{user_b.user.id}", headers=user_b.headers),
        "remove": lambda: client.delete(f"{url}/{member.user.id}", headers=user_b.headers),
        "transfer": lambda: client.put(
            f"{WATCHLISTS}/{shared['id']}/owner",
            json={"user_id": str(user_b.user.id)},
            headers=user_b.headers,
        ),
    }

    response = requests[action]()

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "watchlist_not_found"
    assert role_of(db_session, shared["id"], member) == "member"
    assert role_of(db_session, shared["id"], user_a) == "owner"


def test_the_owner_transfers_ownership_and_stays_as_a_member(
    client: TestClient, db_session: Session, user_a: SignedInUser, user_b: SignedInUser
) -> None:
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)

    response = client.put(
        f"{WATCHLISTS}/{shared['id']}/owner",
        json={"user_id": str(user_b.user.id)},
        headers=user_a.headers,
    )

    assert response.status_code == 200
    assert response.json()["my_role"] == "member"
    watchlist = reload_watchlist(db_session, shared["id"])
    assert watchlist is not None and watchlist.owner_id == user_b.user.id
    assert role_of(db_session, shared["id"], user_b) == "owner"
    assert role_of(db_session, shared["id"], user_a) == "member"


def test_transfer_to_the_owner_themselves_changes_nothing(
    client: TestClient, user_a: SignedInUser
) -> None:
    shared = create(client, user_a)

    response = client.put(
        f"{WATCHLISTS}/{shared['id']}/owner",
        json={"user_id": str(user_a.user.id)},
        headers=user_a.headers,
    )

    assert response.status_code == 200
    assert response.json()["my_role"] == "owner"


def test_transfer_only_by_the_owner_and_only_to_a_member(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    sign_in: Callable[..., SignedInUser],
) -> None:
    stranger = sign_in("stranger@example.test")
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)
    url = f"{WATCHLISTS}/{shared['id']}/owner"

    by_member = client.put(url, json={"user_id": str(user_b.user.id)}, headers=user_b.headers)
    to_stranger = client.put(url, json={"user_id": str(stranger.user.id)}, headers=user_a.headers)

    assert by_member.status_code == 403
    assert by_member.json()["error"]["code"] == "watchlist_owner_only"
    assert to_stranger.status_code == 404
    assert to_stranger.json()["error"]["code"] == "watchlist_member_not_found"
    assert role_of(db_session, shared["id"], user_a) == "owner"


def test_transfer_respects_the_new_owners_limit(
    client: TestClient,
    db_session: Session,
    user_a: SignedInUser,
    user_b: SignedInUser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_WATCHLISTS_PER_OWNER", "1")
    get_settings.cache_clear()
    shared = create(client, user_a)
    add_member(db_session, shared["id"], user_b)
    create(client, user_b, "B's own")

    response = client.put(
        f"{WATCHLISTS}/{shared['id']}/owner",
        json={"user_id": str(user_b.user.id)},
        headers=user_a.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "watchlist_limit_reached"
    assert role_of(db_session, shared["id"], user_a) == "owner"
