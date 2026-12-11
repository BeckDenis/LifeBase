"""Watchlist entries, genres, labels and ratings: the tables and the demo data.
Made-up data only."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.cli.load_demo import SEED_FILE, main
from app.core.config import Settings
from app.models import (
    Genre,
    Title,
    TitleKind,
    TitleRating,
    TmdbMediaType,
    User,
    Watchlist,
    WatchlistLabel,
    WatchlistMember,
)
from app.services.watchlists import create_watchlist
from tests.conftest import SignedInUser


def count(db_session: Session, model: type[object]) -> int:
    db_session.expire_all()
    return db_session.scalar(select(func.count()).select_from(model)) or 0


def factory(db_session: Session) -> sessionmaker[Session]:
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)
    return sessionmaker(bind=engine)


@pytest.fixture
def watchlist(db_session: Session, user_a: SignedInUser) -> Watchlist:
    user = db_session.get(User, user_a.user.id)
    assert user is not None
    view = create_watchlist(db_session, user, "Demo list", max_owned=50)
    db_session.commit()
    return view.watchlist


def entry(watchlist: Watchlist, **values: object) -> Title:
    return Title(watchlist_id=watchlist.id, title="Demo film", kind=TitleKind.MOVIE, **values)


# --- Genres ----------------------------------------------------------------------------


def test_the_fixed_genre_list_has_both_languages(db_session: Session) -> None:
    genres = db_session.scalars(select(Genre)).all()

    # TMDB's movie and TV genres together.
    assert len(genres) == 27
    assert len({genre.tmdb_id for genre in genres}) == 27
    for genre in genres:
        assert genre.name_en.strip()
        # Russian names are in Cyrillic.
        assert any(ord(char) > 127 for char in genre.name_ru)
    by_tmdb = {genre.tmdb_id: genre.name_en for genre in genres}
    assert by_tmdb[28] == "Action" and by_tmdb[10765] == "Sci-Fi & Fantasy"


# --- Entries ---------------------------------------------------------------------------


def test_a_tmdb_title_is_added_to_a_watchlist_once(
    db_session: Session, watchlist: Watchlist, user_b: SignedInUser
) -> None:
    db_session.add(entry(watchlist, tmdb_type=TmdbMediaType.MOVIE, tmdb_id=603))
    # The same number is a different title on TMDB's TV side.
    db_session.add(entry(watchlist, tmdb_type=TmdbMediaType.TV, tmdb_id=603))
    # Entries added by hand have no TMDB ID; any number of them is fine.
    db_session.add_all([entry(watchlist), entry(watchlist)])
    db_session.commit()

    db_session.add(entry(watchlist, tmdb_type=TmdbMediaType.MOVIE, tmdb_id=603))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Another watchlist may have the same title.
    other_owner = db_session.get(User, user_b.user.id)
    assert other_owner is not None
    other = create_watchlist(db_session, other_owner, "Other", max_owned=50).watchlist
    db_session.add(entry(other, tmdb_type=TmdbMediaType.MOVIE, tmdb_id=603))
    db_session.commit()


@pytest.mark.parametrize(
    "values",
    [
        {"tmdb_id": 603},  # an ID without its type
        {"tmdb_type": TmdbMediaType.MOVIE},
        {"year": 1500},
        {"season": 0},
        {"episode": 0},
    ],
)
def test_entry_values_are_checked_by_the_database(
    db_session: Session, watchlist: Watchlist, values: dict[str, object]
) -> None:
    db_session.add(entry(watchlist, **values))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_ratings_are_1_to_10(
    db_session: Session, watchlist: Watchlist, user_a: SignedInUser
) -> None:
    title = entry(watchlist)
    db_session.add(title)
    db_session.flush()
    db_session.add(TitleRating(title_id=title.id, user_id=user_a.user.id, rating=11))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_deleting_a_watchlist_deletes_its_entries_labels_and_ratings(
    db_session: Session, watchlist: Watchlist, user_a: SignedInUser
) -> None:
    label = WatchlistLabel(watchlist_id=watchlist.id, name="Weekend", color="blue")
    title = entry(watchlist)
    title.genres = [db_session.scalars(select(Genre)).first()]  # type: ignore[list-item]  # one genre exists
    title.labels = [label]
    title.ratings = [TitleRating(user_id=user_a.user.id, rating=8)]
    db_session.add_all([label, title])
    db_session.commit()

    db_session.delete(watchlist)
    db_session.commit()

    assert count(db_session, Title) == 0
    assert count(db_session, WatchlistLabel) == 0
    assert count(db_session, TitleRating) == 0
    # The fixed genre list is untouched.
    assert count(db_session, Genre) == 27


# --- Demo data -------------------------------------------------------------------------


def test_demo_data_loads_with_your_own_account_as_a_member(
    db_session: Session,
    sign_in: Callable[..., SignedInUser],
    capsys: pytest.CaptureFixture[str],
) -> None:
    me = sign_in("me@example.test", "Me")
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    entries = sum(len(spec["titles"]) for spec in data["watchlists"])

    assert main(["--member", "me@example.test"], session_factory=factory(db_session)) == 0

    assert "Loaded 3 demo people, 2 watchlists" in capsys.readouterr().out
    assert count(db_session, Title) == entries
    assert count(db_session, TitleRating) > 0
    memberships = db_session.scalars(
        select(WatchlistMember).where(WatchlistMember.user_id == me.user.id)
    ).all()
    assert len(memberships) == len(data["watchlists"])
    spirited = db_session.scalars(select(Title).where(Title.tmdb_id == 129)).one()
    assert [genre.tmdb_id for genre in spirited.genres] == [14, 16, 10751]
    assert [label.name for label in spirited.labels] == ["With family"]
    # Loading twice is refused rather than duplicating everything.
    assert main([], session_factory=factory(db_session)) == 1
    assert "already loaded" in capsys.readouterr().err


def test_demo_data_needs_an_existing_member_account(
    db_session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--member", "nobody@example.test"], session_factory=factory(db_session)) == 1
    assert "sign in first" in capsys.readouterr().err
    assert count(db_session, User) == 0


def test_demo_data_is_never_loaded_in_production(
    db_session: Session, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    production = Settings.model_construct(app_env="production")

    assert main([], session_factory=factory(db_session), settings=production) == 1
    assert count(db_session, User) == 0
