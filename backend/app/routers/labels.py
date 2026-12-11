"""A watchlist's own labels. Any member manages them; others get "not found"."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.models import WatchlistLabel
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.labels import LabelCreate, LabelPage, LabelResponse, LabelUpdate
from app.schemas.pagination import Pagination
from app.services.labels import (
    LabelDuplicateError,
    LabelLimitError,
    create_label,
    get_label_for_member,
    list_labels,
    update_label,
)
from app.services.watchlists import get_membership

router = APIRouter(tags=["labels"])

WATCHLIST_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such watchlist, or not a member (code: watchlist_not_found)",
    }
}
LABEL_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such label, or not a member of its watchlist (code: label_not_found)",
    }
}
DUPLICATE: dict[int | str, dict[str, Any]] = {
    409: {
        "model": ErrorResponse,
        "description": "The watchlist has a label with this name (code: label_already_exists)",
    }
}


def _require_member(db: Session, watchlist_id: uuid.UUID, user: CurrentUser) -> None:
    if get_membership(db, watchlist_id, user.id) is None:
        raise ApiError(404, ErrorCode.WATCHLIST_NOT_FOUND)


def _member_label(label_id: uuid.UUID, user: CurrentUser, db: Session) -> WatchlistLabel:
    label = get_label_for_member(db, label_id, user.id)
    if label is None:
        raise ApiError(404, ErrorCode.LABEL_NOT_FOUND)
    return label


@router.get(
    "/watchlists/{watchlist_id}/labels",
    response_model=LabelPage,
    operation_id="list_watchlist_labels",
    responses=WATCHLIST_NOT_FOUND,
)
def list_watchlist_labels(
    watchlist_id: uuid.UUID,
    user: CurrentUser,
    page: Pagination,
    db: Annotated[Session, Depends(get_db)],
) -> LabelPage:
    """The watchlist's labels in alphabetical order."""
    _require_member(db, watchlist_id, user)
    labels, total = list_labels(db, watchlist_id, limit=page.limit, offset=page.offset)
    return LabelPage(
        items=[LabelResponse.of(label) for label in labels],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "/watchlists/{watchlist_id}/labels",
    response_model=LabelResponse,
    status_code=201,
    operation_id="create_watchlist_label",
    responses={
        **WATCHLIST_NOT_FOUND,
        409: {
            "model": ErrorResponse,
            "description": "The watchlist has a label with this name "
            "(code: label_already_exists); too many labels (code: label_limit_reached)",
        },
    },
)
def create_watchlist_label(
    watchlist_id: uuid.UUID,
    body: LabelCreate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LabelResponse:
    """Add a label to the watchlist (any member). Names are unique ignoring letter case."""
    _require_member(db, watchlist_id, user)
    try:
        label = create_label(
            db, watchlist_id, body.name, body.color, max_labels=settings.max_labels_per_watchlist
        )
    except LabelDuplicateError:
        raise ApiError(409, ErrorCode.LABEL_ALREADY_EXISTS) from None
    except LabelLimitError:
        raise ApiError(409, ErrorCode.LABEL_LIMIT_REACHED) from None
    db.commit()
    return LabelResponse.of(label)


@router.patch(
    "/labels/{label_id}",
    response_model=LabelResponse,
    operation_id="update_label",
    responses={**LABEL_NOT_FOUND, **DUPLICATE},
)
def update_watchlist_label(
    label_id: uuid.UUID,
    body: LabelUpdate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> LabelResponse:
    """Rename a label or change its colour (any member)."""
    label = _member_label(label_id, user, db)
    try:
        update_label(db, label, body.name, body.color)
    except LabelDuplicateError:
        raise ApiError(409, ErrorCode.LABEL_ALREADY_EXISTS) from None
    db.commit()
    return LabelResponse.of(label)


@router.delete(
    "/labels/{label_id}",
    status_code=204,
    operation_id="delete_label",
    responses=LABEL_NOT_FOUND,
)
def delete_watchlist_label(
    label_id: uuid.UUID, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> Response:
    """Delete a label; it is taken off every entry (any member)."""
    db.delete(_member_label(label_id, user, db))
    db.commit()
    return Response(status_code=204)
