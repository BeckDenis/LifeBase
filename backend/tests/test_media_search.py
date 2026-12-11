"""Title search through TMDB. TMDB is replaced by a fake; no real requests are made."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.http import get_http_client
from app.main import create_app
from app.models import Locale, TitleKind, TmdbMediaType
from app.services.tmdb import suggest_kind
from tests.conftest import SignedInUser

SEARCH = "/api/v1/media/search"
TOKEN = "made-up-tmdb-token"
# A Russian result title, escaped: the repository keeps Cyrillic out of code.
RUSSIAN_TITLE = "\u041c\u0430\u0442\u0440\u0438\u0446\u0430"


def movie(tmdb_id: int = 603, **values: Any) -> dict[str, Any]:
    return {
        "media_type": "movie",
        "id": tmdb_id,
        "title": "The Matrix",
        "original_title": "The Matrix",
        "original_language": "en",
        "release_date": "1999-03-31",
        "poster_path": "/demo603.jpg",
        "overview": "A made-up overview.",
        "genre_ids": [28, 878],
        **values,
    }


def show(tmdb_id: int = 1396, **values: Any) -> dict[str, Any]:
    return {
        "media_type": "tv",
        "id": tmdb_id,
        "name": "Breaking Bad",
        "original_name": "Breaking Bad",
        "original_language": "en",
        "first_air_date": "2008-01-20",
        "poster_path": "/demo1396.jpg",
        "genre_ids": [18, 80],
        **values,
    }


@dataclass
class FakeTmdb:
    results: list[Any] = field(default_factory=lambda: [movie(), show()])
    status: int = 200
    body: Any = None
    requests: list[httpx2.Request] = field(default_factory=list)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.body is not None:
            return httpx2.Response(self.status, content=self.body)
        return httpx2.Response(self.status, json={"page": 1, "results": self.results})


@pytest.fixture
def tmdb() -> FakeTmdb:
    return FakeTmdb()


@pytest.fixture
def client(
    db_session: Session, auth_settings: None, tmdb: FakeTmdb, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("TMDB_API_TOKEN", TOKEN)
    get_settings.cache_clear()
    app = create_app()

    def fake_http_client() -> Iterator[httpx2.Client]:
        with httpx2.Client(transport=httpx2.MockTransport(tmdb.handle)) as http:
            yield http

    app.dependency_overrides[get_http_client] = fake_http_client
    with TestClient(app) as test_client:
        yield test_client


def search(client: TestClient, user: SignedInUser, **params: Any) -> Any:
    return client.get(SEARCH, params={"q": "matrix", **params}, headers=user.headers)


def test_search_returns_movies_and_shows_ready_for_an_entry(
    client: TestClient, user_a: SignedInUser, tmdb: FakeTmdb
) -> None:
    response = search(client, user_a)

    assert response.status_code == 200, response.text
    first, second = response.json()["items"]
    assert first["tmdb_type"] == "movie" and first["tmdb_id"] == 603
    assert (first["title"], first["original_title"], first["year"]) == (
        "The Matrix",
        "The Matrix",
        1999,
    )
    assert (first["poster_path"], first["suggested_kind"], first["title_id"]) == (
        "/demo603.jpg",
        "movie",
        None,
    )
    # TMDB genre IDs become our genre IDs.
    genres = {
        g["tmdb_id"]: g["id"] for g in client.get("/api/v1/genres", headers=user_a.headers).json()
    }
    assert first["genre_ids"] == [genres[28], genres[878]]
    assert (second["tmdb_type"], second["title"], second["year"], second["suggested_kind"]) == (
        "tv",
        "Breaking Bad",
        2008,
        "series",
    )
    # The request to TMDB: the token in a header (never in the address), no adult titles.
    sent = tmdb.requests[0]
    assert sent.url.path == "/3/search/multi"
    assert sent.headers["Authorization"] == f"Bearer {TOKEN}"
    assert TOKEN not in str(sent.url)
    assert sent.url.params["query"] == "matrix"
    assert sent.url.params["include_adult"] == "false"
    assert sent.url.params["language"] == "en-US"


def test_search_uses_the_users_language(
    client: TestClient, sign_in: Callable[..., SignedInUser], tmdb: FakeTmdb
) -> None:
    russian = sign_in("ru-user@example.test", locale=Locale.RU)
    tmdb.results = [movie(title=RUSSIAN_TITLE)]

    response = search(client, russian)

    assert tmdb.requests[0].url.params["language"] == "ru-RU"
    assert response.json()["items"][0]["title"] == RUSSIAN_TITLE


def test_people_and_broken_items_are_left_out(
    client: TestClient, user_a: SignedInUser, tmdb: FakeTmdb
) -> None:
    tmdb.results = [
        {"media_type": "person", "id": 1, "name": "Someone"},
        movie(id="603"),
        movie(id=-1),
        movie(title="   "),
        "not an object",
        movie(
            tmdb_id=604,
            release_date="",
            poster_path="https://example.test/x.jpg",
            original_title=None,
            overview="",
            genre_ids=[28, 999999, "x"],
        ),
    ]

    items = search(client, user_a).json()["items"]

    assert [item["tmdb_id"] for item in items] == [604]
    only = items[0]
    assert (only["year"], only["poster_path"], only["original_title"], only["overview"]) == (
        None,
        None,
        None,
        None,
    )
    assert len(only["genre_ids"]) == 1


@pytest.mark.parametrize(
    ("tmdb_type", "genres", "language", "kind"),
    [
        (TmdbMediaType.MOVIE, [28], "en", TitleKind.MOVIE),
        (TmdbMediaType.MOVIE, [16], "en", TitleKind.CARTOON),
        (TmdbMediaType.MOVIE, [16], "ja", TitleKind.ANIME),
        (TmdbMediaType.TV, [18], "ja", TitleKind.SERIES),
        (TmdbMediaType.TV, [16, 35], "en", TitleKind.ANIMATED_SERIES),
        (TmdbMediaType.TV, [16], "ja", TitleKind.ANIME),
    ],
)
def test_the_suggested_kind(
    tmdb_type: TmdbMediaType, genres: list[int], language: str, kind: TitleKind
) -> None:
    assert suggest_kind(tmdb_type, genres, language) == kind


def test_results_already_in_the_watchlist_are_marked(
    client: TestClient, user_a: SignedInUser
) -> None:
    watchlist_id = client.post(
        "/api/v1/watchlists", json={"name": "Demo"}, headers=user_a.headers
    ).json()["id"]
    entry = client.post(
        "/api/v1/titles",
        json={
            "watchlist_id": watchlist_id,
            "title": "The Matrix",
            "kind": "movie",
            "tmdb_type": "movie",
            "tmdb_id": 603,
        },
        headers=user_a.headers,
    ).json()
    # Same number, other TMDB type: not the same title.
    client.post(
        "/api/v1/titles",
        json={
            "watchlist_id": watchlist_id,
            "title": "A show",
            "kind": "series",
            "tmdb_type": "tv",
            "tmdb_id": 603,
        },
        headers=user_a.headers,
    )

    items = search(client, user_a, watchlist_id=watchlist_id).json()["items"]

    assert [item["title_id"] for item in items] == [entry["id"], None]


def test_marking_needs_membership(
    client: TestClient, user_a: SignedInUser, user_b: SignedInUser, tmdb: FakeTmdb
) -> None:
    watchlist_id = client.post(
        "/api/v1/watchlists", json={"name": "Demo"}, headers=user_a.headers
    ).json()["id"]

    response = search(client, user_b, watchlist_id=watchlist_id)

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "watchlist_not_found"}}
    assert tmdb.requests == []


@pytest.mark.parametrize("q", ["", "x" * 101])
def test_the_query_is_checked(client: TestClient, user_a: SignedInUser, q: str) -> None:
    assert search(client, user_a, q=q).status_code == 422


def test_a_blank_query_finds_nothing_without_asking_tmdb(
    client: TestClient, user_a: SignedInUser, tmdb: FakeTmdb
) -> None:
    response = search(client, user_a, q="   ")

    assert response.json() == {"items": []}
    assert tmdb.requests == []


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (500, None),
        (429, None),
        (401, None),
        (200, b"not json"),
        (200, b'{"page": 1}'),
        (200, b'{"results": "nope"}'),
    ],
)
def test_tmdb_failures_answer_unavailable(
    client: TestClient, user_a: SignedInUser, tmdb: FakeTmdb, status: int, body: bytes | None
) -> None:
    tmdb.status = status
    tmdb.body = body

    response = search(client, user_a)

    assert response.status_code == 503
    assert response.json() == {"error": {"code": "media_search_unavailable"}}
    # The token never shows up in an answer.
    assert TOKEN not in response.text


def test_without_a_token_search_is_unavailable(
    client: TestClient, user_a: SignedInUser, tmdb: FakeTmdb, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TMDB_API_TOKEN", "")
    get_settings.cache_clear()

    response = search(client, user_a)

    assert response.status_code == 503
    assert response.json() == {"error": {"code": "media_search_unavailable"}}
    assert tmdb.requests == []


def test_searches_are_rate_limited(
    client: TestClient, user_a: SignedInUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RATE_LIMIT_MEDIA_SEARCH", "2/1m")
    get_settings.cache_clear()

    statuses = [search(client, user_a).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


def test_search_needs_sign_in(client: TestClient) -> None:
    assert client.get(SEARCH, params={"q": "matrix"}).status_code == 401
