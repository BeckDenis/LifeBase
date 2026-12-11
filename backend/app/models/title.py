"""Watchlist entries (titles), the fixed genre list, the watchlist's own labels and
per-user ratings. Everything except genres belongs to one watchlist and is reached
through its membership."""

import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.common import Timestamps, UTCDateTime, UUIDPrimaryKey, str_enum

TITLE_MAX_LENGTH = 300
# A TMDB image path such as "/abc123.jpg"; clients build the image address and size.
POSTER_PATH_PATTERN = r"^/[A-Za-z0-9_-]{1,100}\.(jpg|png|svg)$"
NOTE_MAX_LENGTH = 2000
LABEL_NAME_MAX_LENGTH = 50
GENRE_NAME_MAX_LENGTH = 50


class TitleKind(StrEnum):
    MOVIE = "movie"
    SERIES = "series"
    CARTOON = "cartoon"
    ANIMATED_SERIES = "animated_series"
    ANIME = "anime"


class TitleStatus(StrEnum):
    # Shared within the watchlist: "we want to watch", "watching", "paused", "watched".
    WANT = "want"
    NOW = "now"
    PAUSE = "pause"
    DONE = "done"


class LabelColor(StrEnum):
    """Palette codes for labels; clients draw each in their own theme."""

    GRAY = "gray"
    RED = "red"
    ORANGE = "orange"
    YELLOW = "yellow"
    GREEN = "green"
    TEAL = "teal"
    BLUE = "blue"
    PURPLE = "purple"
    PINK = "pink"


class TmdbMediaType(StrEnum):
    # TMDB numbers movies and TV shows separately: an ID means nothing without its type.
    MOVIE = "movie"
    TV = "tv"


class Genre(UUIDPrimaryKey, Base):
    """A TMDB genre with its name in both languages. A fixed list filled by a migration;
    users cannot add genres (watchlists have their own labels for that)."""

    __tablename__ = "genres"

    tmdb_id: Mapped[int] = mapped_column(unique=True)
    name_en: Mapped[str] = mapped_column(String(GENRE_NAME_MAX_LENGTH))
    name_ru: Mapped[str] = mapped_column(String(GENRE_NAME_MAX_LENGTH))


class Title(UUIDPrimaryKey, Timestamps, Base):
    """An entry in a watchlist: a movie, series, cartoon or anime.

    Status, note, watch date and series progress are shared by the watchlist's members;
    ratings are per user (TitleRating).
    """

    __tablename__ = "titles"
    __table_args__ = (
        # One entry per TMDB title in a watchlist. Entries added by hand have no TMDB
        # ID; NULLs never conflict, so any number of them is allowed.
        UniqueConstraint("watchlist_id", "tmdb_type", "tmdb_id"),
        # The entry list is filtered by status within a watchlist.
        Index("ix_titles_watchlist_id_status", "watchlist_id", "status"),
        # The TMDB refresh job looks for linked entries not refreshed for a while.
        Index("ix_titles_tmdb_synced_at", "tmdb_synced_at"),
        CheckConstraint("year BETWEEN 1870 AND 2200", name="year_range"),
        CheckConstraint("season >= 1", name="season_positive"),
        CheckConstraint("episode >= 1", name="episode_positive"),
        CheckConstraint("(tmdb_id IS NULL) = (tmdb_type IS NULL)", name="tmdb_id_with_type"),
    )

    watchlist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"))
    # The entry's own name: typed by hand, edited by hand, or TMDB's name in the language
    # it was added in. Members see title_en / title_ru instead when they are set.
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    # TMDB's names in English and Russian (NULL when TMDB has none in that language, for
    # entries without a TMDB link, and once the name was edited by hand).
    title_en: Mapped[str | None] = mapped_column(String(TITLE_MAX_LENGTH))
    title_ru: Mapped[str | None] = mapped_column(String(TITLE_MAX_LENGTH))
    # Someone renamed the entry: everyone sees `title`, and TMDB refreshes keep it.
    title_edited: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # The name in the original language, from TMDB.
    original_title: Mapped[str | None] = mapped_column(String(TITLE_MAX_LENGTH))
    kind: Mapped[TitleKind] = mapped_column(str_enum(TitleKind, "title_kind"))
    year: Mapped[int | None]
    status: Mapped[TitleStatus] = mapped_column(
        str_enum(TitleStatus, "title_status"), default=TitleStatus.WANT
    )
    tmdb_type: Mapped[TmdbMediaType | None] = mapped_column(
        str_enum(TmdbMediaType, "tmdb_media_type")
    )
    tmdb_id: Mapped[int | None]
    # When the TMDB data (names, original name, year, poster) was last fetched. The TMDB
    # API terms forbid keeping it longer than 6 months, so a job refreshes it before then.
    tmdb_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # TMDB image path such as "/abc.jpg"; the client picks the size and loads it from TMDB.
    poster_path: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(String(NOTE_MAX_LENGTH))
    # The day the entry was watched: set when the status becomes "done", editable.
    watched_on: Mapped[date | None] = mapped_column(Date)
    # Where the watchlist stopped in a series: season and episode, both from 1.
    season: Mapped[int | None]
    episode: Mapped[int | None]

    genres: Mapped[list[Genre]] = relationship(secondary="title_genres", order_by=Genre.tmdb_id)
    labels: Mapped[list["WatchlistLabel"]] = relationship(secondary="title_labels")
    ratings: Mapped[list["TitleRating"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )


class TitleGenre(Base):
    __tablename__ = "title_genres"

    title_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    # Genres are never deleted by users; RESTRICT keeps the list consistent.
    genre_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("genres.id", ondelete="RESTRICT"), primary_key=True, index=True
    )


class WatchlistLabel(UUIDPrimaryKey, Timestamps, Base):
    """A label of one watchlist, visible only to its members and never translated."""

    __tablename__ = "watchlist_labels"
    __table_args__ = (UniqueConstraint("watchlist_id", "name"),)

    watchlist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(LABEL_NAME_MAX_LENGTH))
    # A LabelColor code, e.g. "blue". Plain text (checked by the API), so the palette
    # can grow without a migration.
    color: Mapped[str] = mapped_column(String(20))


class TitleLabel(Base):
    __tablename__ = "title_labels"

    title_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    label_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("watchlist_labels.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class TitleRating(Timestamps, Base):
    """One member's rating of an entry, 1 to 10, visible to the watchlist's members.
    Deleted with the account (the entry stays)."""

    __tablename__ = "title_ratings"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 10", name="rating_range"),)

    title_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE"), primary_key=True
    )
    # Indexed: "entries I have not rated" and the account purge start from the user.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    rating: Mapped[int]
