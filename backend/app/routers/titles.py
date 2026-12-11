"""Watchlist entries, their ratings and the genre list. Only members of a watchlist
reach its entries."""

import uuid
from typing import Annotated, Any

import httpx2
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.http import get_http_client
from app.core.security import CurrentUser
from app.models import Genre, Title, TitleKind, TitleStatus
from app.models.common import utc_now
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.pagination import Pagination
from app.schemas.titles import (
    GenreResponse,
    RatingPage,
    RatingResponse,
    RatingSet,
    TitleCreate,
    TitlePage,
    TitleResponse,
    TitleUpdate,
)
from app.services.labels import LabelNotFoundError
from app.services.titles import (
    GenreNotFoundError,
    TitleDuplicateError,
    TitleFilters,
    TitleLimitError,
    TitleSort,
    TmdbFieldError,
    create_title,
    get_title_for_member,
    list_ratings,
    list_titles,
    remove_rating,
    set_rating,
    update_title,
    view_of,
)
from app.services.tmdb import TmdbUnavailableError, fetch_details
from app.services.tmdb_refresh import apply_details
from app.services.watchlists import get_membership

router = APIRouter(tags=["titles"])

WATCHLIST_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such watchlist, or not a member (code: watchlist_not_found)",
    }
}
TITLE_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such entry, or not a member of its watchlist (code: title_not_found)",
    }
}
GENRE_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    422: {
        "model": ErrorResponse,
        "description": "Invalid values (code: validation_error); "
        "an unknown genre ID (code: genre_not_found); "
        "a label of another watchlist (code: label_not_found); "
        "the original name, year or poster of a TMDB entry (code: tmdb_field_not_editable)",
    }
}


def _require_member(db: Session, watchlist_id: uuid.UUID, user: CurrentUser) -> None:
    if get_membership(db, watchlist_id, user.id) is None:
        raise ApiError(404, ErrorCode.WATCHLIST_NOT_FOUND)


def _member_title(title_id: uuid.UUID, user: CurrentUser, db: Session) -> Title:
    title = get_title_for_member(db, title_id, user.id)
    if title is None:
        raise ApiError(404, ErrorCode.TITLE_NOT_FOUND)
    return title


@router.get("/genres", response_model=list[GenreResponse], operation_id="list_genres")
def list_genres(db: Annotated[Session, Depends(get_db)]) -> list[GenreResponse]:
    """The fixed genre list (TMDB's movie and TV genres) with names in both languages.

    Not paginated: a small reference list that clients keep.
    """
    genres = db.scalars(select(Genre).order_by(Genre.tmdb_id)).all()
    return [GenreResponse.of(genre) for genre in genres]


@router.get(
    "/titles",
    response_model=TitlePage,
    operation_id="list_titles",
    responses=WATCHLIST_NOT_FOUND,
)
def list_watchlist_titles(
    user: CurrentUser,
    page: Pagination,
    db: Annotated[Session, Depends(get_db)],
    watchlist_id: uuid.UUID,
    status: Annotated[list[TitleStatus] | None, Query(description="Any of these statuses.")] = None,
    kind: Annotated[list[TitleKind] | None, Query(description="Any of these kinds.")] = None,
    genre_id: uuid.UUID | None = None,
    label_id: uuid.UUID | None = None,
    not_rated_by_me: Annotated[
        bool, Query(description="Only entries the signed-in member has not rated.")
    ] = False,
    q: Annotated[
        str | None,
        Query(max_length=100, description="Part of the title or original title, any case."),
    ] = None,
    sort: TitleSort = TitleSort.NEWEST,
) -> TitlePage:
    """Entries of a watchlist with filters; newest first by default."""
    _require_member(db, watchlist_id, user)
    filters = TitleFilters(
        statuses=status or (),
        kinds=kind or (),
        genre_id=genre_id,
        label_id=label_id,
        query=q.strip() if q else None,
        not_rated_by=user.id if not_rated_by_me else None,
        sort=sort,
    )
    views, total = list_titles(
        db, watchlist_id, filters, viewer=user, limit=page.limit, offset=page.offset
    )
    return TitlePage(
        items=[TitleResponse.of(view) for view in views],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "/titles",
    response_model=TitleResponse,
    status_code=201,
    operation_id="create_title",
    responses={
        **WATCHLIST_NOT_FOUND,
        **GENRE_NOT_FOUND,
        409: {
            "model": ErrorResponse,
            "description": "This TMDB title is already in the watchlist "
            "(code: title_already_in_watchlist); the watchlist is full "
            "(code: title_limit_reached)",
        },
    },
)
def create_watchlist_title(
    body: TitleCreate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    http: Annotated[httpx2.Client, Depends(get_http_client)],
) -> TitleResponse:
    """Add an entry to a watchlist (any member). Watched entries get today's date unless
    `watched_on` is given. For a TMDB title the server fetches its names in English and
    Russian, original name, year and poster from TMDB; if TMDB cannot be reached, the
    values sent are kept until the next TMDB refresh."""
    _require_member(db, body.watchlist_id, user)
    values = body.model_dump(exclude={"watchlist_id", "genre_ids", "label_ids"})
    try:
        title = create_title(
            db,
            body.watchlist_id,
            values,
            body.genre_ids,
            body.label_ids,
            max_titles=settings.max_titles_per_watchlist,
        )
    except TitleDuplicateError:
        raise ApiError(409, ErrorCode.TITLE_ALREADY_IN_WATCHLIST) from None
    except TitleLimitError:
        raise ApiError(409, ErrorCode.TITLE_LIMIT_REACHED) from None
    except GenreNotFoundError:
        raise ApiError(422, ErrorCode.GENRE_NOT_FOUND) from None
    except LabelNotFoundError:
        raise ApiError(422, ErrorCode.LABEL_NOT_FOUND) from None
    if title.tmdb_type is not None and title.tmdb_id is not None:
        try:
            details = fetch_details(http, settings.tmdb_api_token, title.tmdb_type, title.tmdb_id)
        except TmdbUnavailableError:
            details = None
        if details is not None:
            apply_details(title, details, utc_now())
    db.commit()
    return TitleResponse.of(view_of(db, title, user))


@router.get(
    "/titles/{title_id}",
    response_model=TitleResponse,
    operation_id="get_title",
    responses=TITLE_NOT_FOUND,
)
def get_title(
    title_id: uuid.UUID, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> TitleResponse:
    return TitleResponse.of(view_of(db, _member_title(title_id, user, db), user))


@router.patch(
    "/titles/{title_id}",
    response_model=TitleResponse,
    operation_id="update_title",
    responses={**TITLE_NOT_FOUND, **GENRE_NOT_FOUND},
)
def update_watchlist_title(
    title_id: uuid.UUID,
    body: TitleUpdate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> TitleResponse:
    """Change an entry (any member). Marking it watched records today's date unless
    `watched_on` is given or already set."""
    title = _member_title(title_id, user, db)
    changes = body.model_dump(exclude_unset=True, exclude={"genre_ids", "label_ids"})
    try:
        update_title(db, title, changes, body.genre_ids, body.label_ids)
    except TmdbFieldError:
        raise ApiError(422, ErrorCode.TMDB_FIELD_NOT_EDITABLE) from None
    except GenreNotFoundError:
        raise ApiError(422, ErrorCode.GENRE_NOT_FOUND) from None
    except LabelNotFoundError:
        raise ApiError(422, ErrorCode.LABEL_NOT_FOUND) from None
    db.commit()
    return TitleResponse.of(view_of(db, title, user))


@router.delete(
    "/titles/{title_id}",
    status_code=204,
    operation_id="delete_title",
    responses=TITLE_NOT_FOUND,
)
def delete_watchlist_title(
    title_id: uuid.UUID, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> Response:
    """Delete an entry with its genres, labels and ratings (any member)."""
    db.delete(_member_title(title_id, user, db))
    db.commit()
    return Response(status_code=204)


@router.put(
    "/titles/{title_id}/rating",
    response_model=TitleResponse,
    operation_id="rate_title",
    responses=TITLE_NOT_FOUND,
)
def rate_title(
    title_id: uuid.UUID,
    body: RatingSet,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> TitleResponse:
    """Set your own rating of an entry, 1 to 10; returns the entry with the new average."""
    title = _member_title(title_id, user, db)
    set_rating(db, title, user.id, body.rating)
    db.commit()
    return TitleResponse.of(view_of(db, title, user))


@router.delete(
    "/titles/{title_id}/rating",
    status_code=204,
    operation_id="remove_title_rating",
    responses=TITLE_NOT_FOUND,
)
def remove_title_rating(
    title_id: uuid.UUID, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> Response:
    """Remove your own rating; nothing happens if there is none."""
    remove_rating(db, _member_title(title_id, user, db), user.id)
    db.commit()
    return Response(status_code=204)


@router.get(
    "/titles/{title_id}/ratings",
    response_model=RatingPage,
    operation_id="list_title_ratings",
    responses=TITLE_NOT_FOUND,
)
def list_title_ratings(
    title_id: uuid.UUID,
    user: CurrentUser,
    page: Pagination,
    db: Annotated[Session, Depends(get_db)],
) -> RatingPage:
    """Every member's rating of the entry, latest first: name, nickname, avatar, rating."""
    title = _member_title(title_id, user, db)
    ratings, total = list_ratings(db, title.id, limit=page.limit, offset=page.offset)
    return RatingPage(
        items=[RatingResponse.of(rating, rater) for rating, rater in ratings],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )
