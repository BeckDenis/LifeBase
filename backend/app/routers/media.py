"""Search for movies and TV shows to add to a watchlist (through TMDB)."""

import uuid
from typing import Annotated

import httpx2
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.http import get_http_client
from app.core.rate_limiting import RATE_LIMIT_RESPONSE, limit_per_user
from app.core.security import CurrentUser
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.media import MediaSearchResponse, MediaSearchResult
from app.services.tmdb import TmdbUnavailableError, search_tmdb, to_results
from app.services.watchlists import get_membership

router = APIRouter(prefix="/media", tags=["media"])

_limit_searches = limit_per_user("media_search", lambda settings: settings.rate_limit_media_search)


@router.get(
    "/search",
    response_model=MediaSearchResponse,
    operation_id="search_media",
    dependencies=[Depends(_limit_searches)],
    responses={
        **RATE_LIMIT_RESPONSE,
        404: {
            "model": ErrorResponse,
            "description": "No such watchlist, or not a member (code: watchlist_not_found)",
        },
        503: {
            "model": ErrorResponse,
            "description": "Search is not configured or TMDB did not answer "
            "(code: media_search_unavailable)",
        },
    },
)
def search_media(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    http: Annotated[httpx2.Client, Depends(get_http_client)],
    q: Annotated[str, Query(min_length=1, max_length=100, description="What to look for.")],
    watchlist_id: Annotated[
        uuid.UUID | None,
        Query(description="Mark results already in this watchlist (members only)."),
    ] = None,
) -> MediaSearchResponse:
    """Movies and TV shows matching the query, in the user's language, best first."""
    if watchlist_id is not None and get_membership(db, watchlist_id, user.id) is None:
        raise ApiError(404, ErrorCode.WATCHLIST_NOT_FOUND)
    query = q.strip()
    if not query:
        return MediaSearchResponse(items=[])
    try:
        items = search_tmdb(http, settings.tmdb_api_token, query, user.locale)
    except TmdbUnavailableError:
        raise ApiError(503, ErrorCode.MEDIA_SEARCH_UNAVAILABLE) from None
    return MediaSearchResponse(
        items=[MediaSearchResult.of(result) for result in to_results(db, items, watchlist_id)]
    )
