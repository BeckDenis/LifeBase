"""Building blocks shared by all models: UUID keys, UTC timestamps, string enums."""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Dialect, Enum, Uuid
from sqlalchemy.engine.default import DefaultExecutionContext
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


def utc_now() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """A point in time, always timezone-aware UTC in Python.

    PostgreSQL stores it with the time zone. SQLite has no time zone type, so the value
    is stored as naive UTC and gets the UTC zone back when read. Naive datetimes are
    rejected: they are ambiguous and the API promises ISO 8601 with a time zone.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetime: pass a timezone-aware value")
        value = value.astimezone(UTC)
        return value.replace(tzinfo=None) if dialect.name == "sqlite" else value

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def str_enum(enum_class: type[StrEnum], name: str) -> Enum:
    """Store a StrEnum as its values in a VARCHAR column with a CHECK constraint.

    The same on SQLite and PostgreSQL (no native PostgreSQL ENUM type, which is hard
    to change in migrations). The constraint is named ck_<table>_<name>.
    """
    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=max(len(member.value) for member in enum_class),
        values_callable=lambda members: [member.value for member in members],
    )


class UUIDPrimaryKey:
    """`id` column: a UUID, so clients can create records offline without the server."""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


def _same_as_created_at(context: DefaultExecutionContext) -> datetime:
    # SQLAlchemy ships this method without type annotations.
    created_at = context.get_current_parameters().get("created_at")  # type: ignore[no-untyped-call]
    return created_at if isinstance(created_at, datetime) else utc_now()


class Timestamps:
    """`created_at` and `updated_at`; `updated_at` changes on every update (used for sync).

    A new row gets the same moment in both columns.
    """

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=_same_as_created_at, onupdate=utc_now
    )
