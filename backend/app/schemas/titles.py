"""Watchlist entries and genres as the API shows them."""

import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import Genre, Title, TitleKind, TitleStatus, TmdbMediaType
from app.models.title import NOTE_MAX_LENGTH, TITLE_MAX_LENGTH
from app.schemas.pagination import PageInfo

TitleText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX_LENGTH)
]
NoteText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_MAX_LENGTH)
]
# A TMDB image path such as "/abc123.jpg"; clients add TMDB's address and the size.
PosterPath = Annotated[str, StringConstraints(pattern=r"^/[A-Za-z0-9_-]{1,100}\.(jpg|png|svg)$")]
Year = Annotated[int, Field(ge=1870, le=2200)]
Positive = Annotated[int, Field(ge=1, le=10000)]
TmdbId = Annotated[int, Field(ge=1)]


class GenreResponse(BaseModel):
    """A genre from the fixed TMDB list; clients show the name in the user's language."""

    id: uuid.UUID
    tmdb_id: int
    name_en: str
    name_ru: str

    @classmethod
    def of(cls, genre: Genre) -> "GenreResponse":
        return cls(id=genre.id, tmdb_id=genre.tmdb_id, name_en=genre.name_en, name_ru=genre.name_ru)


class TitleResponse(BaseModel):
    """An entry as the watchlist's members see it. Status, note, watch date and series
    progress are shared by all members."""

    id: uuid.UUID
    watchlist_id: uuid.UUID
    title: str
    original_title: str | None
    kind: TitleKind
    year: int | None
    status: TitleStatus
    tmdb_type: TmdbMediaType | None
    tmdb_id: int | None
    poster_path: str | None = Field(
        description="TMDB image path; load it from TMDB's image server in a chosen size."
    )
    note: str | None
    watched_on: date | None
    season: int | None
    episode: int | None
    genres: list[GenreResponse]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, title: Title) -> "TitleResponse":
        return cls(
            id=title.id,
            watchlist_id=title.watchlist_id,
            title=title.title,
            original_title=title.original_title,
            kind=title.kind,
            year=title.year,
            status=title.status,
            tmdb_type=title.tmdb_type,
            tmdb_id=title.tmdb_id,
            poster_path=title.poster_path,
            note=title.note,
            watched_on=title.watched_on,
            season=title.season,
            episode=title.episode,
            genres=[GenreResponse.of(genre) for genre in title.genres],
            created_at=title.created_at,
            updated_at=title.updated_at,
        )


class TitlePage(PageInfo):
    items: list[TitleResponse]


class _TitleFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_title: TitleText | None = None
    year: Year | None = None
    note: NoteText | None = None
    watched_on: date | None = Field(
        default=None,
        description="Set to today (UTC) when the status becomes done and no date is given; "
        "clients send the user's local date.",
    )
    season: Positive | None = None
    episode: Positive | None = None


class TitleCreate(_TitleFields):
    watchlist_id: uuid.UUID
    title: TitleText
    kind: TitleKind
    status: TitleStatus = TitleStatus.WANT
    tmdb_type: TmdbMediaType | None = None
    tmdb_id: TmdbId | None = None
    poster_path: PosterPath | None = None
    genre_ids: list[uuid.UUID] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def _tmdb_id_with_type(self) -> Self:
        if (self.tmdb_id is None) != (self.tmdb_type is None):
            raise ValueError("tmdb_type and tmdb_id are given together or not at all")
        return self


class TitleUpdate(_TitleFields):
    """Only the fields given change; send null to clear an optional field. The TMDB link
    and the watchlist do not change."""

    title: TitleText | None = None
    kind: TitleKind | None = None
    status: TitleStatus | None = None
    poster_path: PosterPath | None = None
    genre_ids: list[uuid.UUID] | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def _required_fields_not_cleared(self) -> Self:
        for name in ("title", "kind", "status"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self
