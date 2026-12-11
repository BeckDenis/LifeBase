"""Watchlist entries: listing with filters, adding, editing, deleting, rating.

Every entry is reached through its watchlist's membership: a person outside the
watchlist gets "not found". Functions do not commit: the caller does.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import UnaryExpression

from app.models import (
    Genre,
    Locale,
    Title,
    TitleGenre,
    TitleKind,
    TitleLabel,
    TitleRating,
    TitleStatus,
    User,
    WatchlistMember,
)
from app.models.common import utc_now
from app.services.labels import labels_of_watchlist


class TitleDuplicateError(Exception):
    """This TMDB title is already in the watchlist."""


class TitleLimitError(Exception):
    """The watchlist already has as many entries as the settings allow."""


class GenreNotFoundError(Exception):
    """A genre ID that is not in the fixed genre list."""


class TmdbFieldError(Exception):
    """A field that a TMDB-linked entry takes from TMDB (original name, year, poster)."""


# Fields a TMDB-linked entry takes from TMDB and refreshes; users cannot change them.
TMDB_FIELDS = frozenset({"original_title", "year", "poster_path"})


class TitleSort(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    TITLE = "title"
    YEAR_NEWEST = "year_newest"
    YEAR_OLDEST = "year_oldest"
    WATCHED_RECENTLY = "watched_recently"
    # Highest average rating first; unrated entries last.
    TOP_RATED = "top_rated"


@dataclass(frozen=True)
class TitleFilters:
    statuses: Sequence[TitleStatus] = field(default_factory=tuple)
    kinds: Sequence[TitleKind] = field(default_factory=tuple)
    genre_id: uuid.UUID | None = None
    label_id: uuid.UUID | None = None
    # Part of the name in any language or the original name, in any letter case.
    query: str | None = None
    # Only entries this user has not rated (the quick rating screen).
    not_rated_by: uuid.UUID | None = None
    sort: TitleSort = TitleSort.NEWEST


@dataclass(frozen=True)
class TitleView:
    """An entry with its name and ratings as one member sees them."""

    title: Title
    # The name in the member's language (see shown_title).
    name: str
    my_rating: int | None
    average_rating: float | None
    rating_count: int
    # Every member's rating as (user id, rating), so a card can show each person's.
    ratings: list[tuple[uuid.UUID, int]]


def _average_rating() -> Any:
    return (
        select(func.avg(TitleRating.rating))
        .where(TitleRating.title_id == Title.id)
        .correlate(Title)
        .scalar_subquery()
    )


def shown_title(title: Title, locale: Locale) -> str:
    """The name a member sees: TMDB's in their language, else English, else the entry's
    own. A name edited by hand has no TMDB names, so everyone sees the edit."""
    if locale == Locale.RU:
        return title.title_ru or title.title_en or title.title
    return title.title_en or title.title


def _shown_title_sql(locale: Locale) -> ColumnElement[str]:
    """shown_title as SQL, lowercased for sorting."""
    if locale == Locale.RU:
        return func.lower(func.coalesce(Title.title_ru, Title.title_en, Title.title))
    return func.lower(func.coalesce(Title.title_en, Title.title))


def _today() -> date:
    return datetime.now(UTC).date()


def _order(sort: TitleSort, locale: Locale) -> list[UnaryExpression[Any] | ColumnElement[Any]]:
    name = _shown_title_sql(locale)
    match sort:
        case TitleSort.NEWEST:
            order: list[Any] = [Title.created_at.desc()]
        case TitleSort.OLDEST:
            order = [Title.created_at.asc()]
        case TitleSort.TITLE:
            order = [name.asc()]
        case TitleSort.YEAR_NEWEST:
            order = [Title.year.desc().nulls_last(), name]
        case TitleSort.YEAR_OLDEST:
            order = [Title.year.asc().nulls_last(), name]
        case TitleSort.WATCHED_RECENTLY:
            order = [Title.watched_on.desc().nulls_last(), Title.created_at.desc()]
        case TitleSort.TOP_RATED:
            order = [_average_rating().desc().nulls_last(), name]
    # A stable order, so pages do not overlap.
    return [*order, Title.id]


def list_titles(
    session: Session,
    watchlist_id: uuid.UUID,
    filters: TitleFilters,
    *,
    viewer: User,
    limit: int,
    offset: int,
) -> tuple[list[TitleView], int]:
    """The watchlist's entries matching the filters, one page, and how many match."""
    conditions: list[ColumnElement[bool]] = [Title.watchlist_id == watchlist_id]
    if filters.statuses:
        conditions.append(Title.status.in_(filters.statuses))
    if filters.kinds:
        conditions.append(Title.kind.in_(filters.kinds))
    if filters.genre_id is not None:
        conditions.append(
            Title.id.in_(select(TitleGenre.title_id).where(TitleGenre.genre_id == filters.genre_id))
        )
    if filters.label_id is not None:
        conditions.append(
            Title.id.in_(select(TitleLabel.title_id).where(TitleLabel.label_id == filters.label_id))
        )
    if filters.not_rated_by is not None:
        conditions.append(
            Title.id.not_in(
                select(TitleRating.title_id).where(TitleRating.user_id == filters.not_rated_by)
            )
        )
    if filters.query:
        needle = filters.query.lower()
        conditions.append(
            or_(
                *(
                    func.lower(func.coalesce(column, "")).contains(needle, autoescape=True)
                    for column in (
                        Title.title,
                        Title.title_en,
                        Title.title_ru,
                        Title.original_title,
                    )
                )
            )
        )
    titles = session.scalars(
        select(Title)
        .where(*conditions)
        .options(selectinload(Title.genres), selectinload(Title.labels))
        .order_by(*_order(filters.sort, viewer.locale))
        .limit(limit)
        .offset(offset)
    ).all()
    total = session.scalar(select(func.count()).select_from(Title).where(*conditions)) or 0
    return views_of(session, titles, viewer), total


def views_of(session: Session, titles: Sequence[Title], viewer: User) -> list[TitleView]:
    """Ratings for a page of entries in one query: everyone's, the viewer's own among them.

    A watchlist has at most `MAX_WATCHLIST_MEMBERS` members, so a page carries at most that
    many ratings per entry.
    """
    ids = [title.id for title in titles]
    if not ids:
        return []
    ratings: dict[uuid.UUID, list[tuple[uuid.UUID, int]]] = {title_id: [] for title_id in ids}
    for title_id, user_id, rating in session.execute(
        select(TitleRating.title_id, TitleRating.user_id, TitleRating.rating)
        .where(TitleRating.title_id.in_(ids))
        .order_by(TitleRating.created_at, TitleRating.user_id)
    ):
        ratings[title_id].append((user_id, rating))
    views = []
    for title in titles:
        given = ratings[title.id]
        values = [rating for _, rating in given]
        views.append(
            TitleView(
                title,
                shown_title(title, viewer.locale),
                next((rating for user_id, rating in given if user_id == viewer.id), None),
                sum(values) / len(values) if values else None,
                len(values),
                given,
            )
        )
    return views


def view_of(session: Session, title: Title, viewer: User) -> TitleView:
    return views_of(session, [title], viewer)[0]


def set_rating(session: Session, title: Title, user_id: uuid.UUID, rating: int) -> None:
    existing = session.get(TitleRating, (title.id, user_id))
    if existing is None:
        session.add(TitleRating(title_id=title.id, user_id=user_id, rating=rating))
    else:
        existing.rating = rating
    session.flush()


def remove_rating(session: Session, title: Title, user_id: uuid.UUID) -> None:
    existing = session.get(TitleRating, (title.id, user_id))
    if existing is not None:
        session.delete(existing)
        session.flush()


def list_ratings(
    session: Session, title_id: uuid.UUID, *, limit: int, offset: int
) -> tuple[list[tuple[TitleRating, User]], int]:
    """Everyone's ratings of an entry, latest first, with the people who gave them."""
    rows = session.execute(
        select(TitleRating, User)
        .join(User, User.id == TitleRating.user_id)
        .where(TitleRating.title_id == title_id)
        .order_by(TitleRating.updated_at.desc(), TitleRating.user_id)
        .limit(limit)
        .offset(offset)
    ).all()
    total = session.scalar(
        select(func.count()).select_from(TitleRating).where(TitleRating.title_id == title_id)
    )
    return [(rating, user) for rating, user in rows], total or 0


def get_title_for_member(session: Session, title_id: uuid.UUID, user_id: uuid.UUID) -> Title | None:
    """The entry, if the user is a member of its watchlist."""
    return session.scalars(
        select(Title)
        .join(
            WatchlistMember,
            (WatchlistMember.watchlist_id == Title.watchlist_id)
            & (WatchlistMember.user_id == user_id),
        )
        .where(Title.id == title_id)
    ).first()


def _genres(session: Session, genre_ids: Sequence[uuid.UUID]) -> list[Genre]:
    wanted = set(genre_ids)
    if not wanted:
        return []
    genres = session.scalars(select(Genre).where(Genre.id.in_(wanted))).all()
    if len(genres) != len(wanted):
        raise GenreNotFoundError
    return sorted(genres, key=lambda genre: genre.tmdb_id)


def _fill_watch_date(title: Title, today: date) -> None:
    """Marking an entry as watched records the day, unless one is already set."""
    if title.status == TitleStatus.DONE and title.watched_on is None:
        title.watched_on = today


def create_title(
    session: Session,
    watchlist_id: uuid.UUID,
    values: dict[str, Any],
    genre_ids: Sequence[uuid.UUID],
    label_ids: Sequence[uuid.UUID],
    *,
    max_titles: int,
    today: date | None = None,
) -> Title:
    count = (
        session.scalar(
            select(func.count()).select_from(Title).where(Title.watchlist_id == watchlist_id)
        )
        or 0
    )
    if count >= max_titles:
        raise TitleLimitError
    if values.get("tmdb_id") is not None:
        duplicate = session.scalar(
            select(Title.id).where(
                Title.watchlist_id == watchlist_id,
                Title.tmdb_type == values["tmdb_type"],
                Title.tmdb_id == values["tmdb_id"],
            )
        )
        if duplicate is not None:
            raise TitleDuplicateError
    title = Title(watchlist_id=watchlist_id, **values)
    title.genres = _genres(session, genre_ids)
    title.labels = labels_of_watchlist(session, watchlist_id, label_ids)
    _fill_watch_date(title, today or _today())
    session.add(title)
    session.flush()
    return title


def update_title(
    session: Session,
    title: Title,
    changes: dict[str, Any],
    genre_ids: Sequence[uuid.UUID] | None,
    label_ids: Sequence[uuid.UUID] | None = None,
    *,
    today: date | None = None,
) -> Title:
    """Apply the given changes; fields not given stay as they are. Renaming an entry
    replaces its TMDB names for everyone."""
    if title.tmdb_id is not None and TMDB_FIELDS & changes.keys():
        raise TmdbFieldError
    for name, value in changes.items():
        setattr(title, name, value)
    if "title" in changes:
        title.title_edited = True
        title.title_en = None
        title.title_ru = None
    if genre_ids is not None:
        title.genres = _genres(session, genre_ids)
    if label_ids is not None:
        title.labels = labels_of_watchlist(session, title.watchlist_id, label_ids)
    _fill_watch_date(title, today or _today())
    # Changing only genres or labels does not touch the row itself; clients sync by updated_at.
    title.updated_at = utc_now()
    session.flush()
    return title
