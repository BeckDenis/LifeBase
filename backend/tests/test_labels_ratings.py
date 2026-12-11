"""A watchlist's labels and members' ratings through the API. Made-up data only."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.conftest import SignedInUser

WATCHLISTS = "/api/v1/watchlists"
TITLES = "/api/v1/titles"
LABELS = "/api/v1/labels"


@pytest.fixture
def client(make_client: Callable[[], TestClient]) -> TestClient:
    return make_client()


def create_watchlist(client: TestClient, owner: SignedInUser, name: str = "Demo list") -> str:
    response = client.post(WATCHLISTS, json={"name": name}, headers=owner.headers)
    value: str = response.json()["id"]
    return value


@pytest.fixture
def watchlist_id(client: TestClient, user_a: SignedInUser) -> str:
    return create_watchlist(client, user_a)


def join(client: TestClient, owner: SignedInUser, member: SignedInUser, watchlist_id: str) -> None:
    link = client.post(f"{WATCHLISTS}/{watchlist_id}/invites", headers=owner.headers).json()
    accepted = client.post(f"/api/v1/invites/{link['token']}/accept", headers=member.headers)
    assert accepted.status_code == 200


def add_label(
    client: TestClient, user: SignedInUser, watchlist_id: str, name: str, color: str = "blue"
) -> dict[str, Any]:
    response = client.post(
        f"{WATCHLISTS}/{watchlist_id}/labels",
        json={"name": name, "color": color},
        headers=user.headers,
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def add_title(
    client: TestClient,
    user: SignedInUser,
    watchlist_id: str,
    title: str = "Demo film",
    **values: Any,
) -> dict[str, Any]:
    body = {"watchlist_id": watchlist_id, "title": title, "kind": "movie", **values}
    response = client.post(TITLES, json=body, headers=user.headers)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def rate(client: TestClient, user: SignedInUser, title_id: str, rating: int) -> Any:
    return client.put(f"{TITLES}/{title_id}/rating", json={"rating": rating}, headers=user.headers)


def listing(client: TestClient, user: SignedInUser, watchlist_id: str, **params: Any) -> list[str]:
    response = client.get(
        TITLES, params={"watchlist_id": watchlist_id, **params}, headers=user.headers
    )
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


# --- Labels ----------------------------------------------------------------------------


def test_members_manage_labels(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    add_label(client, user_a, watchlist_id, "Weekend", "green")
    created = add_label(client, user_b, watchlist_id, "  anime night ")

    labels = client.get(f"{WATCHLISTS}/{watchlist_id}/labels", headers=user_b.headers).json()
    assert labels["total"] == 2
    # Alphabetical, ignoring letter case.
    assert [label["name"] for label in labels["items"]] == ["anime night", "Weekend"]

    renamed = client.patch(
        f"{LABELS}/{created['id']}", json={"name": "Anime", "color": "pink"}, headers=user_a.headers
    )
    assert (renamed.json()["name"], renamed.json()["color"]) == ("Anime", "pink")
    assert client.delete(f"{LABELS}/{created['id']}", headers=user_b.headers).status_code == 204
    assert (
        client.get(f"{WATCHLISTS}/{watchlist_id}/labels", headers=user_a.headers).json()["total"]
        == 1
    )


def test_label_names_are_unique_ignoring_case(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    add_label(client, user_a, watchlist_id, "Weekend")
    other = add_label(client, user_a, watchlist_id, "Family")

    duplicate = client.post(
        f"{WATCHLISTS}/{watchlist_id}/labels", json={"name": "WEEKEND"}, headers=user_a.headers
    )
    renamed = client.patch(
        f"{LABELS}/{other['id']}", json={"name": "weekend"}, headers=user_a.headers
    )

    for response in (duplicate, renamed):
        assert response.status_code == 409
        assert response.json() == {"error": {"code": "label_already_exists"}}
    # Renaming to its own name in another case is fine.
    assert (
        client.patch(
            f"{LABELS}/{other['id']}", json={"name": "FAMILY"}, headers=user_a.headers
        ).status_code
        == 200
    )
    # Another watchlist may have the same name.
    add_label(client, user_a, create_watchlist(client, user_a, "Other"), "Weekend")


@pytest.mark.parametrize("body", [{"name": ""}, {"name": "x" * 51}, {"name": "A", "color": "neon"}])
def test_invalid_labels_are_refused(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, body: dict[str, Any]
) -> None:
    response = client.post(f"{WATCHLISTS}/{watchlist_id}/labels", json=body, headers=user_a.headers)

    assert response.status_code == 422


def test_label_fields_cannot_be_cleared(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    label = add_label(client, user_a, watchlist_id, "Weekend")

    response = client.patch(f"{LABELS}/{label['id']}", json={"color": None}, headers=user_a.headers)

    assert response.status_code == 422


def test_the_label_limit(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MAX_LABELS_PER_WATCHLIST", "1")
    get_settings.cache_clear()
    add_label(client, user_a, watchlist_id, "One")

    response = client.post(
        f"{WATCHLISTS}/{watchlist_id}/labels", json={"name": "Two"}, headers=user_a.headers
    )

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "label_limit_reached"}}


def test_entries_carry_labels_and_are_filtered_by_them(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    weekend = add_label(client, user_a, watchlist_id, "Weekend")
    family = add_label(client, user_a, watchlist_id, "Family", "green")
    tagged = add_title(
        client, user_a, watchlist_id, "Tagged", label_ids=[weekend["id"], family["id"]]
    )
    add_title(client, user_a, watchlist_id, "Plain")

    assert [label["name"] for label in tagged["labels"]] == ["Family", "Weekend"]
    assert set(tagged["labels"][0]) == {"id", "name", "color"}
    assert listing(client, user_a, watchlist_id, label_id=weekend["id"]) == ["Tagged"]

    changed = client.patch(
        f"{TITLES}/{tagged['id']}", json={"label_ids": [family["id"]]}, headers=user_a.headers
    )
    assert [label["name"] for label in changed.json()["labels"]] == ["Family"]
    # Deleting a label takes it off every entry.
    client.delete(f"{LABELS}/{family['id']}", headers=user_a.headers)
    assert client.get(f"{TITLES}/{tagged['id']}", headers=user_a.headers).json()["labels"] == []


def test_a_label_of_another_watchlist_cannot_be_put_on_an_entry(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    foreign = add_label(client, user_b, create_watchlist(client, user_b, "B list"), "Theirs")
    entry = add_title(client, user_a, watchlist_id)

    created = client.post(
        TITLES,
        json={
            "watchlist_id": watchlist_id,
            "title": "X",
            "kind": "movie",
            "label_ids": [foreign["id"]],
        },
        headers=user_a.headers,
    )
    changed = client.patch(
        f"{TITLES}/{entry['id']}", json={"label_ids": [foreign["id"]]}, headers=user_a.headers
    )

    for response in (created, changed):
        assert response.status_code == 422
        assert response.json() == {"error": {"code": "label_not_found"}}


def test_people_outside_the_watchlist_cannot_reach_its_labels(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    label = add_label(client, user_a, watchlist_id, "Weekend")

    assert (
        client.get(f"{WATCHLISTS}/{watchlist_id}/labels", headers=user_b.headers).status_code == 404
    )
    assert (
        client.post(
            f"{WATCHLISTS}/{watchlist_id}/labels", json={"name": "X"}, headers=user_b.headers
        ).status_code
        == 404
    )
    for response in (
        client.patch(f"{LABELS}/{label['id']}", json={"name": "Mine"}, headers=user_b.headers),
        client.delete(f"{LABELS}/{label['id']}", headers=user_b.headers),
    ):
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "label_not_found"}}


# --- Ratings ---------------------------------------------------------------------------


def test_ratings_are_per_member_with_an_average(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    entry = add_title(client, user_a, watchlist_id)
    assert (entry["my_rating"], entry["average_rating"], entry["rating_count"]) == (None, None, 0)

    assert rate(client, user_a, entry["id"], 9).json()["my_rating"] == 9
    seen_by_b = rate(client, user_b, entry["id"], 6).json()

    # Each member sees their own rating; the average is shared.
    assert (seen_by_b["my_rating"], seen_by_b["average_rating"], seen_by_b["rating_count"]) == (
        6,
        7.5,
        2,
    )
    seen_by_a = client.get(f"{TITLES}/{entry['id']}", headers=user_a.headers).json()
    assert (seen_by_a["my_rating"], seen_by_a["average_rating"]) == (9, 7.5)
    # Changing one's rating replaces it.
    assert rate(client, user_a, entry["id"], 10).json()["average_rating"] == 8.0


def test_everyones_ratings_are_listed_without_email(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    entry = add_title(client, user_a, watchlist_id)
    rate(client, user_a, entry["id"], 8)
    rate(client, user_b, entry["id"], 5)

    response = client.get(f"{TITLES}/{entry['id']}/ratings", headers=user_a.headers)

    body = response.json()
    assert body["total"] == 2
    # Latest first.
    assert [(item["username"], item["rating"]) for item in body["items"]] == [
        (user_b.user.username, 5),
        (user_a.user.username, 8),
    ]
    assert "example.test" not in response.text


def test_a_rating_is_removed(client: TestClient, user_a: SignedInUser, watchlist_id: str) -> None:
    entry = add_title(client, user_a, watchlist_id)
    rate(client, user_a, entry["id"], 7)

    assert (
        client.delete(f"{TITLES}/{entry['id']}/rating", headers=user_a.headers).status_code == 204
    )
    # Removing again changes nothing.
    assert (
        client.delete(f"{TITLES}/{entry['id']}/rating", headers=user_a.headers).status_code == 204
    )
    after = client.get(f"{TITLES}/{entry['id']}", headers=user_a.headers).json()
    assert (after["my_rating"], after["rating_count"]) == (None, 0)


@pytest.mark.parametrize("rating", [0, 11, 7.5])
def test_ratings_are_whole_numbers_from_1_to_10(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, rating: float
) -> None:
    entry = add_title(client, user_a, watchlist_id)

    response = client.put(
        f"{TITLES}/{entry['id']}/rating", json={"rating": rating}, headers=user_a.headers
    )

    assert response.status_code == 422


def test_not_rated_by_me_and_top_rated(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    good = add_title(client, user_a, watchlist_id, "Good")
    great = add_title(client, user_a, watchlist_id, "Great")
    add_title(client, user_a, watchlist_id, "Unrated")
    rate(client, user_a, good["id"], 7)
    rate(client, user_b, great["id"], 10)

    # The quick rating screen: what I have not rated yet, whatever others did.
    assert listing(client, user_a, watchlist_id, not_rated_by_me=True, sort="title") == [
        "Great",
        "Unrated",
    ]
    assert listing(client, user_b, watchlist_id, not_rated_by_me=True, sort="title") == [
        "Good",
        "Unrated",
    ]
    assert listing(client, user_a, watchlist_id, sort="top_rated") == ["Great", "Good", "Unrated"]


def test_leaving_a_watchlist_removes_ones_ratings_there(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    entry = add_title(client, user_a, watchlist_id)
    rate(client, user_a, entry["id"], 9)
    rate(client, user_b, entry["id"], 3)
    # User B's ratings in another watchlist stay.
    elsewhere = create_watchlist(client, user_b, "B list")
    theirs = add_title(client, user_b, elsewhere)
    rate(client, user_b, theirs["id"], 8)

    client.delete(f"{WATCHLISTS}/{watchlist_id}/members/{user_b.user.id}", headers=user_b.headers)

    after = client.get(f"{TITLES}/{entry['id']}", headers=user_a.headers).json()
    assert (after["average_rating"], after["rating_count"]) == (9.0, 1)
    assert client.get(f"{TITLES}/{theirs['id']}", headers=user_b.headers).json()["my_rating"] == 8


def test_people_outside_the_watchlist_cannot_rate_or_see_ratings(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    entry = add_title(client, user_a, watchlist_id)
    rate(client, user_a, entry["id"], 9)

    for response in (
        rate(client, user_b, entry["id"], 1),
        client.delete(f"{TITLES}/{entry['id']}/rating", headers=user_b.headers),
        client.get(f"{TITLES}/{entry['id']}/ratings", headers=user_b.headers),
    ):
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "title_not_found"}}
    after = client.get(f"{TITLES}/{entry['id']}", headers=user_a.headers).json()
    assert (after["average_rating"], after["rating_count"]) == (9.0, 1)


def test_the_listing_carries_every_members_rating(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, watchlist_id: str
) -> None:
    join(client, user_a, user_b, watchlist_id)
    rated = add_title(client, user_a, watchlist_id, "Rated")
    add_title(client, user_a, watchlist_id, "Unrated")
    rate(client, user_a, rated["id"], 8)
    rate(client, user_b, rated["id"], 5)

    items = client.get(
        TITLES, params={"watchlist_id": watchlist_id, "sort": "title"}, headers=user_b.headers
    ).json()["items"]
    by_title = {item["title"]: item for item in items}
    assert by_title["Rated"]["ratings"] == [
        {"user_id": str(user_a.user.id), "rating": 8},
        {"user_id": str(user_b.user.id), "rating": 5},
    ]
    assert by_title["Rated"]["my_rating"] == 5
    assert by_title["Rated"]["average_rating"] == 6.5
    assert by_title["Unrated"]["ratings"] == []
    assert by_title["Unrated"]["average_rating"] is None


def test_watchlists_count_their_entries_by_status(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    empty = client.get(f"{WATCHLISTS}/{watchlist_id}", headers=user_a.headers).json()
    assert empty["title_counts"] == {"total": 0, "want": 0, "now": 0, "pause": 0, "done": 0}

    add_title(client, user_a, watchlist_id, "One")
    add_title(client, user_a, watchlist_id, "Two")
    add_title(client, user_a, watchlist_id, "Three", status="done")
    other = create_watchlist(client, user_a, "Other list")
    add_title(client, user_a, other, "Elsewhere", status="now")

    counts = {"total": 3, "want": 2, "now": 0, "pause": 0, "done": 1}
    one = client.get(f"{WATCHLISTS}/{watchlist_id}", headers=user_a.headers).json()
    assert one["title_counts"] == counts
    page = client.get(WATCHLISTS, headers=user_a.headers).json()["items"]
    assert {item["name"]: item["title_counts"] for item in page} == {
        "Demo list": counts,
        "Other list": {"total": 1, "want": 0, "now": 1, "pause": 0, "done": 0},
    }
