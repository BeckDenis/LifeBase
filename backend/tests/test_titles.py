"""Watchlist entries through the API: list with filters, add, edit, delete; access only
for members. Made-up data only."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.conftest import SignedInUser

WATCHLISTS = "/api/v1/watchlists"
TITLES = "/api/v1/titles"
# A Russian title, to check search in a non-Latin alphabet (code stays free of Cyrillic).
HEDGEHOG = "\u0401\u0436\u0438\u043a \u0432 \u0442\u0443\u043c\u0430\u043d\u0435"


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


@pytest.fixture
def watchlist_id(client: TestClient, user_a: SignedInUser) -> str:
    response = client.post(WATCHLISTS, json={"name": "Demo list"}, headers=user_a.headers)
    assert response.status_code == 201
    value: str = response.json()["id"]
    return value


def genre_ids(client: TestClient, user: SignedInUser, *tmdb_ids: int) -> list[str]:
    genres = client.get("/api/v1/genres", headers=user.headers).json()
    by_tmdb = {genre["tmdb_id"]: genre["id"] for genre in genres}
    return [by_tmdb[tmdb_id] for tmdb_id in tmdb_ids]


def add(client: TestClient, user: SignedInUser, watchlist_id: str, **values: Any) -> dict[str, Any]:
    body = {"watchlist_id": watchlist_id, "title": "Demo film", "kind": "movie", **values}
    response = client.post(TITLES, json=body, headers=user.headers)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def titles_of(client: TestClient, user: SignedInUser, watchlist_id: str, **params: Any) -> Any:
    response = client.get(
        TITLES, params={"watchlist_id": watchlist_id, **params}, headers=user.headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def names(page: dict[str, Any]) -> list[str]:
    return [item["title"] for item in page["items"]]


def join(client: TestClient, owner: SignedInUser, member: SignedInUser, watchlist_id: str) -> None:
    link = client.post(f"{WATCHLISTS}/{watchlist_id}/invites", headers=owner.headers).json()
    assert (
        client.post(f"/api/v1/invites/{link['token']}/accept", headers=member.headers).status_code
        == 200
    )


# --- Genres ----------------------------------------------------------------------------


def test_genres_are_listed_in_both_languages(client: TestClient, user_a: SignedInUser) -> None:
    genres = client.get("/api/v1/genres", headers=user_a.headers).json()

    assert len(genres) == 27
    assert set(genres[0]) == {"id", "tmdb_id", "name_en", "name_ru"}
    assert [genre["tmdb_id"] for genre in genres] == sorted(genre["tmdb_id"] for genre in genres)


# --- Adding ----------------------------------------------------------------------------


def test_a_member_adds_an_entry_from_tmdb(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    created = add(
        client,
        user_a,
        watchlist_id,
        title="Spirited Away",
        original_title="Sen to Chihiro no kamikakushi",
        kind="anime",
        year=2001,
        tmdb_type="movie",
        tmdb_id=129,
        poster_path="/demo-poster.jpg",
        genre_ids=genre_ids(client, user_a, 16, 14),
        note="  Watch with subtitles.  ",
    )

    assert created["status"] == "want"
    assert created["note"] == "Watch with subtitles."
    assert [genre["tmdb_id"] for genre in created["genres"]] == [14, 16]
    assert created["watched_on"] is None
    assert client.get(f"{TITLES}/{created['id']}", headers=user_a.headers).json() == created


def test_the_same_tmdb_title_is_refused_but_manual_entries_are_not(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    add(client, user_a, watchlist_id, tmdb_type="movie", tmdb_id=603)
    add(client, user_a, watchlist_id, tmdb_type="tv", tmdb_id=603)
    add(client, user_a, watchlist_id)
    add(client, user_a, watchlist_id)

    response = client.post(
        TITLES,
        json={
            "watchlist_id": watchlist_id,
            "title": "Again",
            "kind": "movie",
            "tmdb_type": "movie",
            "tmdb_id": 603,
        },
        headers=user_a.headers,
    )

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "title_already_in_watchlist"}}


def test_a_watched_entry_gets_todays_date_unless_given(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    today = datetime.now(UTC).date().isoformat()

    assert add(client, user_a, watchlist_id, status="done")["watched_on"] == today
    given = add(client, user_a, watchlist_id, status="done", watched_on="2025-12-31")
    assert given["watched_on"] == "2025-12-31"


@pytest.mark.parametrize(
    "values",
    [
        {"title": "   "},
        {"kind": "documentary"},
        {"year": 1500},
        {"season": 0},
        {"tmdb_id": 603},
        {"tmdb_type": "movie"},
        {"poster_path": "https://elsewhere.example/poster.jpg"},
        {"note": "x" * 2001},
        {"unknown_field": 1},
    ],
)
def test_invalid_entries_are_refused(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, values: dict[str, Any]
) -> None:
    body = {"watchlist_id": watchlist_id, "title": "Demo", "kind": "movie", **values}

    response = client.post(TITLES, json=body, headers=user_a.headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_an_unknown_genre_is_refused(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    body = {
        "watchlist_id": watchlist_id,
        "title": "Demo",
        "kind": "movie",
        "genre_ids": ["00000000-0000-4000-8000-000000000000"],
    }

    response = client.post(TITLES, json=body, headers=user_a.headers)

    assert response.status_code == 422
    assert response.json() == {"error": {"code": "genre_not_found"}}


def test_the_entry_limit(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAX_TITLES_PER_WATCHLIST", "1")
    get_settings.cache_clear()
    add(client, user_a, watchlist_id)

    response = client.post(
        TITLES,
        json={"watchlist_id": watchlist_id, "title": "One more", "kind": "movie"},
        headers=user_a.headers,
    )

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "title_limit_reached"}}


# --- Listing ---------------------------------------------------------------------------


def test_entries_are_filtered_searched_and_sorted(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    animation, drama = genre_ids(client, user_a, 16, 18)
    add(
        client,
        user_a,
        watchlist_id,
        title="Breaking Bad",
        kind="series",
        year=2008,
        status="now",
        genre_ids=[drama],
    )
    add(
        client,
        user_a,
        watchlist_id,
        title="Toy Story",
        kind="cartoon",
        year=1995,
        status="done",
        genre_ids=[animation],
        watched_on="2026-01-10",
    )
    add(
        client,
        user_a,
        watchlist_id,
        title=HEDGEHOG,
        original_title="Hedgehog in the Fog",
        kind="cartoon",
        year=1975,
        status="done",
        genre_ids=[animation],
        watched_on="2026-03-01",
    )
    add(client, user_a, watchlist_id, title="Untitled idea", status="want")

    assert names(titles_of(client, user_a, watchlist_id)) == [
        "Untitled idea",
        HEDGEHOG,
        "Toy Story",
        "Breaking Bad",
    ]
    assert names(titles_of(client, user_a, watchlist_id, status=["now", "want"], sort="title")) == [
        "Breaking Bad",
        "Untitled idea",
    ]
    assert names(titles_of(client, user_a, watchlist_id, kind="cartoon", sort="year_oldest")) == [
        HEDGEHOG,
        "Toy Story",
    ]
    assert names(
        titles_of(client, user_a, watchlist_id, genre_id=animation, sort="watched_recently")
    ) == [HEDGEHOG, "Toy Story"]
    # Search ignores letter case in every alphabet and looks at the original title too.
    assert names(titles_of(client, user_a, watchlist_id, q=HEDGEHOG.split()[0].upper())) == [
        HEDGEHOG
    ]
    assert names(titles_of(client, user_a, watchlist_id, q="hedgehog")) == [HEDGEHOG]
    # Wildcards are plain characters.
    assert titles_of(client, user_a, watchlist_id, q="%")["total"] == 0
    assert names(titles_of(client, user_a, watchlist_id, sort="year_newest"))[-1] == "Untitled idea"


def test_entries_are_paginated(client: TestClient, user_a: SignedInUser, watchlist_id: str) -> None:
    for number in range(5):
        add(client, user_a, watchlist_id, title=f"Film {number}")

    first = titles_of(client, user_a, watchlist_id, sort="title", limit=2)
    last = titles_of(client, user_a, watchlist_id, sort="title", limit=2, offset=4)

    assert first["total"] == 5 and names(first) == ["Film 0", "Film 1"]
    assert names(last) == ["Film 4"]


# --- Editing and deleting --------------------------------------------------------------


def test_a_member_edits_an_entry(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    created = add(
        client,
        user_a,
        watchlist_id,
        kind="series",
        note="Old note",
        genre_ids=genre_ids(client, user_a, 18),
    )
    url = f"{TITLES}/{created['id']}"

    response = client.patch(
        url,
        json={"status": "now", "season": 2, "episode": 5, "note": None, "genre_ids": []},
        headers=user_b.headers,
    )

    body = response.json()
    assert response.status_code == 200
    assert (body["status"], body["season"], body["episode"], body["note"]) == ("now", 2, 5, None)
    assert body["genres"] == []
    assert body["title"] == "Demo film"
    assert body["updated_at"] > created["updated_at"]
    # Marking it watched records the day once; the date can be corrected.
    done = client.patch(url, json={"status": "done"}, headers=user_b.headers).json()
    assert done["watched_on"] == datetime.now(UTC).date().isoformat()
    fixed = client.patch(url, json={"watched_on": "2026-02-01"}, headers=user_b.headers).json()
    assert fixed["watched_on"] == "2026-02-01"


@pytest.mark.parametrize("field", ["title", "kind", "status"])
def test_required_fields_cannot_be_cleared(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, field: str
) -> None:
    created = add(client, user_a, watchlist_id)

    response = client.patch(f"{TITLES}/{created['id']}", json={field: None}, headers=user_a.headers)

    assert response.status_code == 422


def test_the_tmdb_link_cannot_be_changed(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    created = add(client, user_a, watchlist_id)

    response = client.patch(
        f"{TITLES}/{created['id']}", json={"tmdb_id": 5}, headers=user_a.headers
    )

    assert response.status_code == 422


def test_a_member_deletes_an_entry(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    created = add(client, user_a, watchlist_id)

    assert client.delete(f"{TITLES}/{created['id']}", headers=user_b.headers).status_code == 204
    assert client.get(f"{TITLES}/{created['id']}", headers=user_a.headers).status_code == 404


# --- Isolation -------------------------------------------------------------------------


def test_people_outside_the_watchlist_cannot_reach_its_entries(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    created = add(client, user_a, watchlist_id)
    url = f"{TITLES}/{created['id']}"

    listing = client.get(TITLES, params={"watchlist_id": watchlist_id}, headers=user_b.headers)
    adding = client.post(
        TITLES,
        json={"watchlist_id": watchlist_id, "title": "X", "kind": "movie"},
        headers=user_b.headers,
    )
    assert (
        listing.json() == {"error": {"code": "watchlist_not_found"}} and listing.status_code == 404
    )
    assert adding.status_code == 404
    for response in (
        client.get(url, headers=user_b.headers),
        client.patch(url, json={"status": "done"}, headers=user_b.headers),
        client.delete(url, headers=user_b.headers),
    ):
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "title_not_found"}}
    # Nothing changed.
    assert client.get(url, headers=user_a.headers).json() == created


def test_a_member_who_left_loses_access(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    created = add(client, user_b, watchlist_id)
    client.delete(f"{WATCHLISTS}/{watchlist_id}/members/{user_b.user.id}", headers=user_b.headers)

    assert client.get(f"{TITLES}/{created['id']}", headers=user_b.headers).status_code == 404
    # The entry stays in the watchlist.
    assert client.get(f"{TITLES}/{created['id']}", headers=user_a.headers).status_code == 200


def test_oldest_first_and_an_unknown_genre_on_edit(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    first = add(client, user_a, watchlist_id, title="First")
    add(client, user_a, watchlist_id, title="Second")

    assert names(titles_of(client, user_a, watchlist_id, sort="oldest")) == ["First", "Second"]
    response = client.patch(
        f"{TITLES}/{first['id']}",
        json={"genre_ids": ["00000000-0000-4000-8000-000000000000"]},
        headers=user_a.headers,
    )
    assert response.status_code == 422
    assert response.json() == {"error": {"code": "genre_not_found"}}
