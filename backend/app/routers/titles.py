"""Watchlist entries and the genre list. Only members of a watchlist reach its entries."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.models import Genre, Title, TitleKind, TitleStatus
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.pagination import Pagination
from app.schemas.titles import (
    GenreResponse,
    TitleCreate,
    TitlePage,
    TitleResponse,
    TitleUpdate,
)
from app.services.titles import (
    GenreNotFoundError,
    TitleDuplicateError,
    TitleFilters,
    TitleLimitError,
    TitleSort,
    create_title,
    get_title_for_member,
    list_titles,
    update_title,
)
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
        "an unknown genre ID (code: genre_not_found)",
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
        query=q.strip() if q else None,
        sort=sort,
    )
    titles, total = list_titles(db, watchlist_id, filters, limit=page.limit, offset=page.offset)
    return TitlePage(
        items=[TitleResponse.of(title) for title in titles],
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
) -> TitleResponse:
    """Add an entry to a watchlist (any member). Watched entries get today's date unless
    `watched_on` is given."""
    _require_member(db, body.watchlist_id, user)
    values = body.model_dump(exclude={"watchlist_id", "genre_ids"})
    try:
        title = create_title(
            db,
            body.watchlist_id,
            values,
            body.genre_ids,
            max_titles=settings.max_titles_per_watchlist,
        )
    except TitleDuplicateError:
        raise ApiError(409, ErrorCode.TITLE_ALREADY_IN_WATCHLIST) from None
    except TitleLimitError:
        raise ApiError(409, ErrorCode.TITLE_LIMIT_REACHED) from None
    except GenreNotFoundError:
        raise ApiError(422, ErrorCode.GENRE_NOT_FOUND) from None
    db.commit()
    return TitleResponse.of(title)


@router.get(
    "/titles/{title_id}",
    response_model=TitleResponse,
    operation_id="get_title",
    responses=TITLE_NOT_FOUND,
)
def get_title(
    title_id: uuid.UUID, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> TitleResponse:
    return TitleResponse.of(_member_title(title_id, user, db))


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
    changes = body.model_dump(exclude_unset=True, exclude={"genre_ids"})
    try:
        update_title(db, title, changes, body.genre_ids)
    except GenreNotFoundError:
        raise ApiError(422, ErrorCode.GENRE_NOT_FOUND) from None
    db.commit()
    return TitleResponse.of(title)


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
