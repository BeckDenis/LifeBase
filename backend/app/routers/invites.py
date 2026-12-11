"""Opening and accepting an invite link. Signed-in users only: a signed-out visitor signs
in first and the website keeps the link through the sign-in."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.models import User
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.invites import InvitePreview, Inviter
from app.schemas.watchlists import WatchlistResponse
from app.services.invites import (
    InviteNotFoundError,
    MemberLimitError,
    accept_invite,
    find_open_invite,
)
from app.services.watchlists import get_membership, member_count, view_of

router = APIRouter(prefix="/invites", tags=["invites"])

INVITE_NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No open invite with this link: unknown, used, revoked or expired "
        "(code: invite_not_found)",
    }
}


@router.get(
    "/{token}",
    response_model=InvitePreview,
    operation_id="preview_invite",
    responses=INVITE_NOT_FOUND_RESPONSE,
)
def preview_invite(
    token: str, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> InvitePreview:
    """Where the invite leads and who sent it, before accepting."""
    try:
        invite = find_open_invite(db, token)
    except InviteNotFoundError:
        raise ApiError(404, ErrorCode.INVITE_NOT_FOUND) from None
    inviter = db.get(User, invite.created_by)
    return InvitePreview(
        watchlist_id=invite.watchlist_id,
        watchlist_name=invite.watchlist.name,
        member_count=member_count(db, invite.watchlist_id),
        inviter=None if inviter is None else Inviter.of(inviter),
        expires_at=invite.expires_at,
        already_member=get_membership(db, invite.watchlist_id, user.id) is not None,
    )


@router.post(
    "/{token}/accept",
    response_model=WatchlistResponse,
    operation_id="accept_invite",
    responses={
        **INVITE_NOT_FOUND_RESPONSE,
        409: {
            "model": ErrorResponse,
            "description": "The watchlist is full (code: watchlist_member_limit_reached)",
        },
    },
)
def accept(
    token: str,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WatchlistResponse:
    """Join the watchlist; the watchlist section is enabled for you.

    The link then stops working. If you are already a member, nothing changes and the
    link stays open for someone else.
    """
    try:
        membership = accept_invite(db, token, user, max_members=settings.max_watchlist_members)
    except InviteNotFoundError:
        raise ApiError(404, ErrorCode.INVITE_NOT_FOUND) from None
    except MemberLimitError:
        raise ApiError(409, ErrorCode.WATCHLIST_MEMBER_LIMIT_REACHED) from None
    db.commit()
    return WatchlistResponse.of(view_of(db, membership))
