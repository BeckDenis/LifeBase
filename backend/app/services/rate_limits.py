"""Counting requests per client and window (fixed windows, counters in the database).

One row per key holds the current window and its count. A request in the same window
adds one; a request in a later window starts again at one. The increment is a single
INSERT ... ON CONFLICT DO UPDATE ... RETURNING statement, atomic on SQLite and
PostgreSQL, so concurrent requests and several backend instances count correctly.
"""

import hashlib
import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, delete
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.core.limits import MAX_PERIOD, Limit
from app.models.common import utc_now
from app.models.rate_limit import RateLimitCounter


class RateLimitedError(Exception):
    """Too many requests; `retry_after` seconds until the window ends."""

    def __init__(self, retry_after: int) -> None:
        super().__init__(f"retry after {retry_after}s")
        self.retry_after = retry_after


def client_subject(address: str | None, secret: str) -> str:
    """A key part for a client address. Only a keyed hash is stored, never the address."""
    digest = hashlib.sha256(f"{secret}:{address or 'unknown'}".encode()).hexdigest()
    return f"ip:{digest[:32]}"


def _window_start(moment: datetime, period: timedelta) -> datetime:
    seconds = int(period.total_seconds())
    start = int(moment.timestamp()) // seconds * seconds
    return datetime.fromtimestamp(start, UTC)


def hit(session: Session, key: str, limit: Limit, now: datetime | None = None) -> None:
    """Count one request; raise RateLimitedError if it goes over the limit.

    Requests over the limit are counted too. The caller commits, also on refusal.
    """
    moment = now or utc_now()
    window = _window_start(moment, limit.period)
    counter = RateLimitCounter
    dialect = session.get_bind().dialect.name
    insert = postgresql.insert if dialect == "postgresql" else sqlite.insert
    statement = (
        insert(counter)
        .values(key=key, window_start=window, count=1)
        .on_conflict_do_update(
            index_elements=[counter.key],
            # Both expressions read the row as it was before this update.
            set_={
                "count": case((counter.window_start == window, counter.count + 1), else_=1),
                "window_start": window,
            },
        )
        .returning(counter.count)
    )
    count = session.execute(statement).scalar_one()
    if count > limit.count:
        remaining = (window + limit.period - moment).total_seconds()
        raise RateLimitedError(max(1, math.ceil(remaining)))


def purge_expired(session: Session, now: datetime | None = None) -> int:
    """Delete counters whose window ended; no limit is longer than a day."""
    moment = now or utc_now()
    result = session.execute(
        delete(RateLimitCounter).where(RateLimitCounter.window_start < moment - MAX_PERIOD)
    )
    return int(getattr(result, "rowcount", 0) or 0)
