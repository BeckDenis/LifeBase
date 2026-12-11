"""Watchlist entries: listing with filters, adding, editing, deleting.

Every entry is reached through its watchlist's membership: a person outside the
watchlist gets "not found". Functions do not commit: the caller does.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql.elements import UnaryExpression

from app.models import Genre, Title, TitleGenre, TitleKind, TitleStatus, WatchlistMember
from app.models.common import utc_now


class TitleDuplicateError(Exception):
    """This TMDB title is already in the watchlist."""


class TitleLimitError(Exception):
    """The watchlist already has as many entries as the settings allow."""


class GenreNotFoundError(Exception):
    """A genre ID that is not in the fixed genre list."""


class TitleSort(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    TITLE = "title"
    YEAR_NEWEST = "year_newest"
    YEAR_OLDEST = "year_oldest"
    WATCHED_RECENTLY = "watched_recently"


@dataclass(frozen=True)
class TitleFilters:
    statuses: Sequence[TitleStatus] = field(default_factory=tuple)
    kinds: Sequence[TitleKind] = field(default_factory=tuple)
    genre_id: uuid.UUID | None = None
    # Part of the title or the original title, in any letter case.
    query: str | None = None
    sort: TitleSort = TitleSort.NEWEST


def _today() -> date:
    return datetime.now(UTC).date()


def _order(sort: TitleSort) -> list[UnaryExpression[Any] | ColumnElement[Any]]:
    match sort:
        case TitleSort.NEWEST:
            order: list[Any] = [Title.created_at.desc()]
        case TitleSort.OLDEST:
            order = [Title.created_at.asc()]
        case TitleSort.TITLE:
            order = [func.lower(Title.title).asc()]
        case TitleSort.YEAR_NEWEST:
            order = [Title.year.desc().nulls_last(), func.lower(Title.title)]
        case TitleSort.YEAR_OLDEST:
            order = [Title.year.asc().nulls_last(), func.lower(Title.title)]
        case TitleSort.WATCHED_RECENTLY:
            order = [Title.watched_on.desc().nulls_last(), Title.created_at.desc()]
    # A stable order, so pages do not overlap.
    return [*order, Title.id]


def list_titles(
    session: Session,
    watchlist_id: uuid.UUID,
    filters: TitleFilters,
    *,
    limit: int,
    offset: int,
) -> tuple[list[Title], int]:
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
    if filters.query:
        needle = filters.query.lower()
        conditions.append(
            func.lower(Title.title).contains(needle, autoescape=True)
            | func.lower(func.coalesce(Title.original_title, "")).contains(needle, autoescape=True)
        )
    titles = session.scalars(
        select(Title)
        .where(*conditions)
        .options(selectinload(Title.genres))
        .order_by(*_order(filters.sort))
        .limit(limit)
        .offset(offset)
    ).all()
    total = session.scalar(select(func.count()).select_from(Title).where(*conditions)) or 0
    return list(titles), total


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
    _fill_watch_date(title, today or _today())
    session.add(title)
    session.flush()
    return title


def update_title(
    session: Session,
    title: Title,
    changes: dict[str, Any],
    genre_ids: Sequence[uuid.UUID] | None,
    *,
    today: date | None = None,
) -> Title:
    """Apply the given changes; fields not given stay as they are."""
    for name, value in changes.items():
        setattr(title, name, value)
    if genre_ids is not None:
        title.genres = _genres(session, genre_ids)
    _fill_watch_date(title, today or _today())
    # Changing only the genres does not touch the row itself; clients sync by updated_at.
    title.updated_at = utc_now()
    session.flush()
    return title
