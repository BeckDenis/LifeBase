"""Watchlist entries and genres as the API shows them."""

import uuid
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import Genre, TitleKind, TitleRating, TitleStatus, TmdbMediaType, User
from app.models.title import NOTE_MAX_LENGTH, POSTER_PATH_PATTERN, TITLE_MAX_LENGTH
from app.schemas.labels import LabelBrief
from app.schemas.pagination import PageInfo
from app.services.avatars import avatar_url
from app.services.profile import DefaultAvatar
from app.services.titles import TitleView

TitleText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX_LENGTH)
]
NoteText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_MAX_LENGTH)
]
# A TMDB image path such as "/abc123.jpg"; clients add TMDB's address and the size.
PosterPath = Annotated[str, StringConstraints(pattern=POSTER_PATH_PATTERN)]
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


class MemberRating(BaseModel):
    """One member's rating of an entry; the name and avatar come from the watchlist's
    members (`GET /watchlists/{id}/members`)."""

    user_id: uuid.UUID
    rating: int


class TitleResponse(BaseModel):
    """An entry as the watchlist's members see it. Status, note, watch date and series
    progress are shared by all members; ratings are per member."""

    id: uuid.UUID
    watchlist_id: uuid.UUID
    title: str = Field(
        description="In the signed-in member's language for TMDB entries; a name edited by "
        "hand is the same for everyone."
    )
    title_edited: bool = Field(description="Someone renamed the entry by hand.")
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
    labels: list[LabelBrief]
    my_rating: int | None = Field(description="The signed-in member's rating, 1-10.")
    average_rating: float | None = Field(description="Average of the members' ratings.")
    rating_count: int = Field(description="How many members rated the entry.")
    ratings: list[MemberRating] = Field(
        description="Every member's rating, earliest first, for showing each person's on a card."
    )
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, view: TitleView) -> "TitleResponse":
        title = view.title
        return cls(
            id=title.id,
            watchlist_id=title.watchlist_id,
            title=view.name,
            title_edited=title.title_edited,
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
            labels=[LabelBrief.of(label) for label in title.labels],
            my_rating=view.my_rating,
            average_rating=None if view.average_rating is None else round(view.average_rating, 2),
            rating_count=view.rating_count,
            ratings=[
                MemberRating(user_id=user_id, rating=rating) for user_id, rating in view.ratings
            ],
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
    label_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def _tmdb_id_with_type(self) -> Self:
        if (self.tmdb_id is None) != (self.tmdb_type is None):
            raise ValueError("tmdb_type and tmdb_id are given together or not at all")
        return self


class TitleUpdate(_TitleFields):
    """Only the fields given change; send null to clear an optional field. The TMDB link
    and the watchlist do not change. A TMDB entry takes its original name, year and
    poster from TMDB (changing them answers tmdb_field_not_editable); renaming it shows
    the new name to everyone instead of TMDB's names."""

    title: TitleText | None = None
    kind: TitleKind | None = None
    status: TitleStatus | None = None
    poster_path: PosterPath | None = None
    genre_ids: list[uuid.UUID] | None = Field(default=None, max_length=30)
    label_ids: list[uuid.UUID] | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def _required_fields_not_cleared(self) -> Self:
        for name in ("title", "kind", "status"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class RatingSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=10)


class RatingResponse(BaseModel):
    """One member's rating, with who gave it. Never the email."""

    user_id: uuid.UUID
    display_name: str
    username: str
    default_avatar: DefaultAvatar | None
    avatar_url: str | None
    rating: int
    updated_at: datetime

    @classmethod
    def of(cls, rating: TitleRating, user: User) -> "RatingResponse":
        return cls(
            user_id=user.id,
            display_name=user.display_name,
            username=user.username,
            default_avatar=None
            if user.default_avatar is None
            else DefaultAvatar(user.default_avatar),
            avatar_url=avatar_url(user.avatar_token),
            rating=rating.rating,
            updated_at=rating.updated_at,
        )


class RatingPage(PageInfo):
    items: list[RatingResponse]
