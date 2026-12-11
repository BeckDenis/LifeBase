"""Title search results from TMDB, ready to become a watchlist entry."""

import uuid

from pydantic import BaseModel, Field

from app.models import TitleKind, TmdbMediaType
from app.services.tmdb import MediaResult


class MediaSearchResult(BaseModel):
    """One movie or TV show. `suggested_kind` and `genre_ids` prefill a new entry; the
    user may change them."""

    tmdb_type: TmdbMediaType
    tmdb_id: int
    title: str = Field(description="In the signed-in user's language when TMDB has it.")
    original_title: str | None
    year: int | None
    poster_path: str | None = Field(description="TMDB image path; the client picks a size.")
    overview: str | None
    suggested_kind: TitleKind
    genre_ids: list[uuid.UUID]
    title_id: uuid.UUID | None = Field(
        description="The entry with this title in the watchlist given as `watchlist_id`."
    )

    @classmethod
    def of(cls, result: MediaResult) -> "MediaSearchResult":
        return cls(
            tmdb_type=result.tmdb_type,
            tmdb_id=result.tmdb_id,
            title=result.title,
            original_title=result.original_title,
            year=result.year,
            poster_path=result.poster_path,
            overview=result.overview,
            suggested_kind=result.suggested_kind,
            genre_ids=result.genre_ids,
            title_id=result.title_id,
        )


class MediaSearchResponse(BaseModel):
    """The best matches (up to 20, not paginated: a longer query narrows the search)."""

    items: list[MediaSearchResult]
