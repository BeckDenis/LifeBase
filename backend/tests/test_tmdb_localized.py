"""TMDB data on entries: names in both languages, hand edits, and the refresh job.
TMDB is replaced by a fake; no real requests are made. Made-up data only."""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.cli.refresh_tmdb import main as refresh_main
from app.core.config import get_settings
from app.core.http import get_http_client
from app.main import create_app
from app.models import Locale, Title
from app.services.tmdb import TmdbUnavailableError
from app.services.tmdb_refresh import refresh_due
from tests.conftest import SignedInUser

TITLES = "/api/v1/titles"
TOKEN = "made-up-tmdb-token"
# Russian names, escaped: the repository keeps Cyrillic out of code.
MATRIX_RU = "\u041c\u0430\u0442\u0440\u0438\u0446\u0430"
ARCANE_RU = "\u0410\u0440\u043a\u0435\u0439\u043d"


def movie_details(**values: Any) -> dict[str, Any]:
    return {
        "id": 603,
        "title": "The Matrix",
        "original_title": "The Matrix",
        "release_date": "1999-03-31",
        "poster_path": "/fresh603.jpg",
        "translations": {
            "translations": [
                {"iso_3166_1": "US", "iso_639_1": "en", "data": {"title": ""}},
                {"iso_3166_1": "UA", "iso_639_1": "ru", "data": {"title": "Not this one"}},
                {"iso_3166_1": "RU", "iso_639_1": "ru", "data": {"title": MATRIX_RU}},
            ]
        },
        **values,
    }


def show_details(**values: Any) -> dict[str, Any]:
    return {
        "id": 94605,
        "name": "Arcane",
        "original_name": "Arcane",
        "first_air_date": "2021-11-06",
        "poster_path": "/fresh94605.jpg",
        "translations": {
            "translations": [{"iso_3166_1": "RU", "iso_639_1": "ru", "data": {"name": ARCANE_RU}}]
        },
        **values,
    }


@dataclass
class FakeTmdb:
    titles: dict[str, Any] = field(
        default_factory=lambda: {"/3/movie/603": movie_details(), "/3/tv/94605": show_details()}
    )
    # Paths that answer 500.
    broken: set[str] = field(default_factory=set)
    requests: list[httpx2.Request] = field(default_factory=list)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        path = request.url.path
        if path in self.broken:
            return httpx2.Response(500)
        if path not in self.titles:
            return httpx2.Response(404, json={"success": False})
        return httpx2.Response(200, json=self.titles[path])

    def client(self) -> httpx2.Client:
        return httpx2.Client(transport=httpx2.MockTransport(self.handle))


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
        with tmdb.client() as http:
            yield http

    app.dependency_overrides[get_http_client] = fake_http_client
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def russian(sign_in: Callable[..., SignedInUser]) -> SignedInUser:
    return sign_in("ru-user@example.test", "Russian User", locale=Locale.RU)


@pytest.fixture
def watchlist_id(client: TestClient, user_a: SignedInUser, russian: SignedInUser) -> str:
    """User A's watchlist, shared with a member whose language is Russian."""
    watchlist: str = client.post(
        "/api/v1/watchlists", json={"name": "Demo"}, headers=user_a.headers
    ).json()["id"]
    link = client.post(f"/api/v1/watchlists/{watchlist}/invites", headers=user_a.headers).json()
    client.post(f"/api/v1/invites/{link['token']}/accept", headers=russian.headers)
    return watchlist


def add(
    client: TestClient,
    user: SignedInUser,
    watchlist_id: str,
    tmdb: tuple[str, int] | None = ("movie", 603),
    **values: Any,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "watchlist_id": watchlist_id,
        "title": "Sent by the client",
        "kind": "movie",
        **values,
    }
    if tmdb is not None:
        body |= {"tmdb_type": tmdb[0], "tmdb_id": tmdb[1]}
    response = client.post(TITLES, json=body, headers=user.headers)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def get(client: TestClient, user: SignedInUser, title_id: str) -> dict[str, Any]:
    result: dict[str, Any] = client.get(f"{TITLES}/{title_id}", headers=user.headers).json()
    return result


def names(client: TestClient, user: SignedInUser, watchlist_id: str, **params: Any) -> list[str]:
    response = client.get(
        TITLES, params={"watchlist_id": watchlist_id, **params}, headers=user.headers
    )
    return [item["title"] for item in response.json()["items"]]


def entry(db_session: Session, title_id: str) -> Title:
    db_session.expire_all()
    found = db_session.scalars(select(Title).where(Title.id == uuid.UUID(title_id))).one()
    return found


# --- Adding and showing ----------------------------------------------------------------


def test_each_member_sees_a_tmdb_entry_in_their_language(
    client: TestClient,
    user_a: SignedInUser,
    russian: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
) -> None:
    created = add(client, user_a, watchlist_id, year=1990, poster_path="/sent.jpg")

    # TMDB's data replaces what the client sent.
    assert (
        created["title"],
        created["original_title"],
        created["year"],
        created["poster_path"],
    ) == (
        "The Matrix",
        "The Matrix",
        1999,
        "/fresh603.jpg",
    )
    assert created["title_edited"] is False
    assert get(client, russian, created["id"])["title"] == MATRIX_RU
    # One request for both languages, the token in a header.
    sent = tmdb.requests[0]
    assert sent.url.path == "/3/movie/603"
    assert sent.url.params["append_to_response"] == "translations"
    assert sent.headers["Authorization"] == f"Bearer {TOKEN}"


def test_without_a_russian_name_russian_members_see_the_english_one(
    client: TestClient,
    user_a: SignedInUser,
    russian: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
) -> None:
    tmdb.titles["/3/tv/94605"] = show_details(translations={"translations": "broken"})

    created = add(client, user_a, watchlist_id, tmdb=("tv", 94605), kind="series")

    assert get(client, russian, created["id"])["title"] == "Arcane"


def test_when_tmdb_is_unreachable_the_sent_values_stay(
    client: TestClient,
    user_a: SignedInUser,
    russian: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
    db_session: Session,
) -> None:
    tmdb.broken.add("/3/movie/603")

    created = add(client, user_a, watchlist_id, year=1999)

    assert (created["title"], created["year"]) == ("Sent by the client", 1999)
    assert get(client, russian, created["id"])["title"] == "Sent by the client"
    # The refresh job picks it up first.
    assert entry(db_session, created["id"]).tmdb_synced_at is None


def test_hand_entries_do_not_ask_tmdb(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, tmdb: FakeTmdb
) -> None:
    add(client, user_a, watchlist_id, tmdb=None, title="Home video")

    assert tmdb.requests == []


def test_a_name_edited_by_hand_is_the_same_for_everyone(
    client: TestClient, user_a: SignedInUser, russian: SignedInUser, watchlist_id: str
) -> None:
    created = add(client, user_a, watchlist_id)

    renamed = client.patch(
        f"{TITLES}/{created['id']}", json={"title": "Our name"}, headers=russian.headers
    )

    assert renamed.json()["title"] == "Our name"
    assert renamed.json()["title_edited"] is True
    assert get(client, user_a, created["id"])["title"] == "Our name"


def test_tmdb_fields_of_a_linked_entry_cannot_be_changed(
    client: TestClient, user_a: SignedInUser, watchlist_id: str
) -> None:
    linked = add(client, user_a, watchlist_id)
    by_hand = add(client, user_a, watchlist_id, tmdb=None)

    for body in ({"year": 2000}, {"original_title": "X"}, {"poster_path": "/x.jpg"}):
        response = client.patch(f"{TITLES}/{linked['id']}", json=body, headers=user_a.headers)
        assert response.status_code == 422
        assert response.json() == {"error": {"code": "tmdb_field_not_editable"}}
        assert (
            client.patch(f"{TITLES}/{by_hand['id']}", json=body, headers=user_a.headers).status_code
            == 200
        )


def test_sorting_and_search_follow_the_members_language(
    client: TestClient, user_a: SignedInUser, russian: SignedInUser, watchlist_id: str
) -> None:
    add(client, user_a, watchlist_id)
    add(client, user_a, watchlist_id, tmdb=("tv", 94605), kind="series")
    add(client, user_a, watchlist_id, tmdb=None, title="Zorro")

    assert names(client, user_a, watchlist_id, sort="title") == ["Arcane", "The Matrix", "Zorro"]
    # Latin letters sort before Cyrillic ones.
    assert names(client, russian, watchlist_id, sort="title") == ["Zorro", ARCANE_RU, MATRIX_RU]
    # Either language finds the entry for anyone.
    assert names(client, user_a, watchlist_id, q=MATRIX_RU.lower()) == ["The Matrix"]
    assert names(client, russian, watchlist_id, q="matrix") == [MATRIX_RU]


# --- The refresh job -------------------------------------------------------------------


def refresh(db_session: Session, tmdb: FakeTmdb, **values: Any) -> Any:
    options: dict[str, Any] = {"older_than": timedelta(days=120), "batch": 100, **values}
    with tmdb.client() as http:
        return refresh_due(db_session, http, SecretStr(TOKEN), **options)


def test_refresh_updates_stale_entries_with_one_request_per_title(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, tmdb: FakeTmdb, db_session: Session
) -> None:
    first = add(client, user_a, watchlist_id)
    other_list = client.post(
        "/api/v1/watchlists", json={"name": "Other"}, headers=user_a.headers
    ).json()["id"]
    second = add(client, user_a, other_list)
    fresh = add(client, user_a, watchlist_id, tmdb=("tv", 94605), kind="series")
    long_ago = datetime.now(UTC) - timedelta(days=200)
    for title_id in (first["id"], second["id"]):
        entry(db_session, title_id).tmdb_synced_at = long_ago
    db_session.commit()
    tmdb.titles["/3/movie/603"] = movie_details(poster_path="/newer603.jpg")
    tmdb.requests.clear()

    report = refresh(db_session, tmdb)

    assert (report.titles, report.entries_changed, report.unlinked) == (1, 2, 0)
    assert [request.url.path for request in tmdb.requests] == ["/3/movie/603"]
    assert get(client, user_a, first["id"])["poster_path"] == "/newer603.jpg"
    synced = {key: entry(db_session, value["id"]).tmdb_synced_at for key, value in
              {"first": first, "second": second, "fresh": fresh}.items()}  # fmt: skip
    assert synced["first"] is not None and synced["second"] is not None
    assert synced["fresh"] is not None
    assert synced["second"] > long_ago
    # The recently fetched show was left alone.
    assert synced["fresh"] < synced["first"]


def test_a_refresh_that_changes_nothing_keeps_updated_at(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, tmdb: FakeTmdb, db_session: Session
) -> None:
    created = add(client, user_a, watchlist_id)

    report = refresh(db_session, tmdb, older_than=timedelta(0))

    assert (report.titles, report.entries_changed) == (1, 0)
    assert get(client, user_a, created["id"])["updated_at"] == created["updated_at"]


def test_refresh_keeps_a_name_edited_by_hand(
    client: TestClient,
    user_a: SignedInUser,
    russian: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
    db_session: Session,
) -> None:
    created = add(client, user_a, watchlist_id)
    client.patch(f"{TITLES}/{created['id']}", json={"title": "Our name"}, headers=user_a.headers)
    tmdb.titles["/3/movie/603"] = movie_details(release_date="1998-01-01")

    refresh(db_session, tmdb, older_than=timedelta(0))

    seen = get(client, russian, created["id"])
    assert (seen["title"], seen["year"]) == ("Our name", 1998)


def test_entries_never_fetched_come_first_and_the_batch_is_respected(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, tmdb: FakeTmdb, db_session: Session
) -> None:
    add(client, user_a, watchlist_id)
    tmdb.broken.add("/3/tv/94605")
    never = add(client, user_a, watchlist_id, tmdb=("tv", 94605), kind="series")
    tmdb.broken.clear()
    tmdb.requests.clear()

    report = refresh(db_session, tmdb, older_than=timedelta(0), batch=1)

    assert report.titles == 1
    assert [request.url.path for request in tmdb.requests] == ["/3/tv/94605"]
    assert entry(db_session, never["id"]).title_ru == ARCANE_RU


def test_a_title_gone_from_tmdb_becomes_a_hand_entry(
    client: TestClient,
    user_a: SignedInUser,
    russian: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
    db_session: Session,
) -> None:
    created = add(client, user_a, watchlist_id)
    del tmdb.titles["/3/movie/603"]

    report = refresh(db_session, tmdb, older_than=timedelta(0))

    assert report.unlinked == 1
    seen = get(client, russian, created["id"])
    assert (seen["title"], seen["tmdb_type"], seen["tmdb_id"], seen["poster_path"]) == (
        "The Matrix",
        None,
        None,
        None,
    )
    # It can be added from TMDB again (if TMDB brings it back) and edited freely.
    assert (
        client.patch(
            f"{TITLES}/{created['id']}", json={"year": 2000}, headers=user_a.headers
        ).status_code
        == 200
    )


def test_refresh_stops_when_tmdb_fails_and_keeps_what_it_did(
    client: TestClient, user_a: SignedInUser, watchlist_id: str, tmdb: FakeTmdb, db_session: Session
) -> None:
    movie = add(client, user_a, watchlist_id)
    add(client, user_a, watchlist_id, tmdb=("tv", 94605), kind="series")
    entry(db_session, movie["id"]).tmdb_synced_at = datetime.now(UTC) - timedelta(days=300)
    db_session.commit()
    tmdb.titles["/3/movie/603"] = movie_details(poster_path="/newer603.jpg")
    tmdb.broken.add("/3/tv/94605")

    with pytest.raises(TmdbUnavailableError):
        refresh(db_session, tmdb, older_than=timedelta(0))

    assert entry(db_session, movie["id"]).poster_path == "/newer603.jpg"


def test_refresh_needs_a_token(db_session: Session, tmdb: FakeTmdb) -> None:
    with tmdb.client() as http, pytest.raises(TmdbUnavailableError):
        refresh_due(db_session, http, None, older_than=timedelta(0), batch=1)


# --- The command -----------------------------------------------------------------------


def run_command(db_session: Session, tmdb: FakeTmdb) -> int:
    factory = sessionmaker(bind=db_session.get_bind())
    return refresh_main([], session_factory=factory, http_client=tmdb.client)


def test_the_command_reports_what_it_did(
    client: TestClient,
    user_a: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
    db_session: Session,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tmdb.broken.add("/3/movie/603")
    add(client, user_a, watchlist_id)
    tmdb.broken.clear()

    assert run_command(db_session, tmdb) == 0
    assert "Refreshed 1 TMDB titles: 1 entries changed, 0 unlinked" in capsys.readouterr().out


def test_the_command_fails_without_a_token_or_tmdb(
    client: TestClient,
    user_a: SignedInUser,
    watchlist_id: str,
    tmdb: FakeTmdb,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tmdb.broken.add("/3/movie/603")
    add(client, user_a, watchlist_id)

    assert run_command(db_session, tmdb) == 1
    assert "could not be reached" in capsys.readouterr().err
    monkeypatch.setenv("TMDB_API_TOKEN", "")
    get_settings.cache_clear()
    assert run_command(db_session, tmdb) == 1
    assert "TMDB_API_TOKEN is not set" in capsys.readouterr().err
