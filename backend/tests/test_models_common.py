"""UTCDateTime on both supported databases (SQLite stores naive UTC, PostgreSQL keeps the zone)."""

from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy.dialects import sqlite
from sqlalchemy.dialects.postgresql.base import PGDialect

from app.models.common import UTCDateTime

PLUS_THREE = timezone(timedelta(hours=3))
column_type = UTCDateTime()
# SQLAlchemy ships the dialect constructor without type annotations.
POSTGRESQL = PGDialect()  # type: ignore[no-untyped-call]


def test_none_is_kept() -> None:
    assert column_type.process_bind_param(None, sqlite.dialect()) is None
    assert column_type.process_result_value(None, sqlite.dialect()) is None


def test_sqlite_stores_naive_utc() -> None:
    stored = column_type.process_bind_param(
        datetime(2026, 1, 1, 15, tzinfo=PLUS_THREE), sqlite.dialect()
    )

    assert stored == datetime(2026, 1, 1, 12)


def test_postgresql_stores_aware_utc() -> None:
    stored = column_type.process_bind_param(datetime(2026, 1, 1, 15, tzinfo=PLUS_THREE), POSTGRESQL)

    assert stored == datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert stored is not None and stored.tzinfo is UTC


def test_aware_values_from_the_database_are_converted_to_utc() -> None:
    loaded = column_type.process_result_value(
        datetime(2026, 1, 1, 15, tzinfo=PLUS_THREE), POSTGRESQL
    )

    assert loaded is not None and loaded.tzinfo is UTC
    assert loaded.hour == 12
