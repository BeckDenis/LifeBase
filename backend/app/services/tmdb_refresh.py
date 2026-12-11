"""Keeping entries' TMDB data fresh.

The TMDB API terms forbid keeping TMDB data for longer than 6 months. Every entry with a
TMDB link records when its data was fetched (`tmdb_synced_at`); a daily job fetches it
again for entries not refreshed for `TMDB_REFRESH_AFTER_DAYS` days, one request per TMDB
title however many watchlists hold it. A title TMDB no longer has loses its link and its
poster but keeps its name. Functions do not commit unless they say so.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx2
from pydantic import SecretStr
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Title, TmdbMediaType
from app.models.common import utc_now
from app.services.tmdb import TmdbDetails, TmdbUnavailableError, fetch_details

_NEVER = datetime(1970, 1, 1, tzinfo=UTC)


def apply_details(title: Title, details: TmdbDetails, now: datetime) -> bool:
    """Put fresh TMDB data on an entry; returns whether anything visible changed. A name
    edited by hand stays."""
    before = (title.title, title.title_en, title.title_ru, title.original_title, title.year,
              title.poster_path)  # fmt: skip
    if not title.title_edited:
        title.title_en = details.title_en
        title.title_ru = details.title_ru
        title.title = details.title_en or details.original_title or title.title
    title.original_title = details.original_title
    title.year = details.year
    title.poster_path = details.poster_path
    title.tmdb_synced_at = now
    after = (title.title, title.title_en, title.title_ru, title.original_title, title.year,
             title.poster_path)  # fmt: skip
    if before != after:
        title.updated_at = now
        return True
    if title.id is not None and title.updated_at is not None:
        # Clients sync by updated_at, and a refresh that changed nothing must not touch
        # it; keeping the column's own value stops the automatic update on flush.
        title.updated_at = Title.updated_at
    return False


def unlink(title: Title, now: datetime) -> None:
    """TMDB no longer has this title: the entry keeps its name and becomes a hand entry."""
    title.title = title.title_en or title.title
    title.tmdb_type = None
    title.tmdb_id = None
    title.title_en = None
    title.title_ru = None
    title.poster_path = None
    title.tmdb_synced_at = None
    title.updated_at = now


@dataclass
class RefreshReport:
    titles: int = 0
    entries_changed: int = 0
    unlinked: int = 0


def refresh_due(
    session: Session,
    http: httpx2.Client,
    token: SecretStr | None,
    *,
    older_than: timedelta,
    batch: int,
    now: Callable[[], datetime] = utc_now,
) -> RefreshReport:
    """Refresh up to `batch` TMDB titles whose data is the oldest (never fetched first)
    and older than `older_than`; commits after each title. Stops with
    TmdbUnavailableError when TMDB cannot be reached (the next run continues)."""
    if token is None:
        raise TmdbUnavailableError
    cutoff = now() - older_than
    due = session.execute(
        select(Title.tmdb_type, Title.tmdb_id)
        .where(
            Title.tmdb_id.is_not(None),
            or_(Title.tmdb_synced_at.is_(None), Title.tmdb_synced_at < cutoff),
        )
        .group_by(Title.tmdb_type, Title.tmdb_id)
        # Never fetched first (as if fetched in 1970), then the stalest.
        .order_by(func.min(func.coalesce(Title.tmdb_synced_at, _NEVER)), Title.tmdb_id)
        .limit(batch)
    ).all()
    report = RefreshReport()
    for tmdb_type, tmdb_id in due:
        if tmdb_type is None or tmdb_id is None:  # pragma: no cover  (excluded by the query)
            continue
        details = fetch_details(http, token, TmdbMediaType(tmdb_type), tmdb_id)
        moment = now()
        entries = session.scalars(
            select(Title).where(Title.tmdb_type == tmdb_type, Title.tmdb_id == tmdb_id)
        ).all()
        for entry in entries:
            if details is None:
                unlink(entry, moment)
                report.unlinked += 1
            elif apply_details(entry, details, moment):
                report.entries_changed += 1
        session.commit()
        report.titles += 1
    return report
