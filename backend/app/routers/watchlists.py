"""Watchlists: create, list, rename, delete. Only members can reach a watchlist."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.models import WatchlistMember, WatchlistRole
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.pagination import Pagination
from app.schemas.watchlists import (
    WatchlistCreate,
    WatchlistPage,
    WatchlistResponse,
    WatchlistUpdate,
)
from app.services.watchlists import (
    WatchlistLimitError,
    create_watchlist,
    get_membership,
    list_watchlists,
    view_of,
)

router = APIRouter(prefix="/watchlists", tags=["watchlists"])

NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such watchlist, or not a member (code: watchlist_not_found)",
    }
}
OWNER_ONLY_RESPONSE: dict[int | str, dict[str, Any]] = {
    403: {"model": ErrorResponse, "description": "Not the owner (code: watchlist_owner_only)"}
}


def _membership(
    watchlist_id: uuid.UUID, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> WatchlistMember:
    """The signed-in user's membership in the watchlist; 404 for everyone else."""
    membership = get_membership(db, watchlist_id, user.id)
    if membership is None:
        raise ApiError(404, ErrorCode.WATCHLIST_NOT_FOUND)
    return membership


Membership = Annotated[WatchlistMember, Depends(_membership)]


def _require_owner(membership: WatchlistMember) -> None:
    if membership.role != WatchlistRole.OWNER:
        raise ApiError(403, ErrorCode.WATCHLIST_OWNER_ONLY)


@router.get("", response_model=WatchlistPage, operation_id="list_watchlists")
def list_my_watchlists(
    user: CurrentUser, page: Pagination, db: Annotated[Session, Depends(get_db)]
) -> WatchlistPage:
    """Watchlists the signed-in user is a member of, oldest first."""
    views, total = list_watchlists(db, user, limit=page.limit, offset=page.offset)
    return WatchlistPage(
        items=[WatchlistResponse.of(view) for view in views],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "",
    response_model=WatchlistResponse,
    status_code=201,
    operation_id="create_watchlist",
    responses={
        409: {
            "model": ErrorResponse,
            "description": "Owns the most watchlists allowed (code: watchlist_limit_reached)",
        }
    },
)
def create_my_watchlist(
    body: WatchlistCreate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WatchlistResponse:
    """Create a watchlist; the signed-in user becomes its owner and only member."""
    try:
        view = create_watchlist(db, user, body.name, max_owned=settings.max_watchlists_per_owner)
    except WatchlistLimitError:
        raise ApiError(409, ErrorCode.WATCHLIST_LIMIT_REACHED) from None
    db.commit()
    return WatchlistResponse.of(view)


@router.get(
    "/{watchlist_id}",
    response_model=WatchlistResponse,
    operation_id="get_watchlist",
    responses=NOT_FOUND_RESPONSE,
)
def get_watchlist(
    membership: Membership, db: Annotated[Session, Depends(get_db)]
) -> WatchlistResponse:
    return WatchlistResponse.of(view_of(db, membership))


@router.patch(
    "/{watchlist_id}",
    response_model=WatchlistResponse,
    operation_id="update_watchlist",
    responses={**NOT_FOUND_RESPONSE, **OWNER_ONLY_RESPONSE},
)
def update_watchlist(
    body: WatchlistUpdate, membership: Membership, db: Annotated[Session, Depends(get_db)]
) -> WatchlistResponse:
    """Rename the watchlist (owner only)."""
    _require_owner(membership)
    membership.watchlist.name = body.name
    db.commit()
    return WatchlistResponse.of(view_of(db, membership))


@router.delete(
    "/{watchlist_id}",
    status_code=204,
    operation_id="delete_watchlist",
    responses={**NOT_FOUND_RESPONSE, **OWNER_ONLY_RESPONSE},
)
def delete_watchlist(membership: Membership, db: Annotated[Session, Depends(get_db)]) -> Response:
    """Delete the watchlist with everything in it, for every member (owner only)."""
    _require_owner(membership)
    db.delete(membership.watchlist)
    db.commit()
    return Response(status_code=204)
