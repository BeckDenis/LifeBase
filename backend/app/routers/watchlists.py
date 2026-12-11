"""Watchlists and their people. Only members can reach a watchlist."""

import uuid
from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.rate_limiting import RATE_LIMIT_RESPONSE, limit_per_user
from app.core.security import CurrentUser
from app.models import WatchlistMember, WatchlistRole
from app.schemas.errors import ErrorCode, ErrorResponse
from app.schemas.invites import CreatedInviteResponse, InvitePage, InviteResponse
from app.schemas.pagination import Pagination
from app.schemas.watchlists import (
    MemberPage,
    MemberResponse,
    OwnerTransfer,
    WatchlistCreate,
    WatchlistPage,
    WatchlistResponse,
    WatchlistUpdate,
)
from app.services.invites import (
    InviteLimitError,
    InviteNotFoundError,
    MemberLimitError,
    create_invite,
    list_open_invites,
    revoke_invite,
)
from app.services.watchlists import (
    MemberNotFoundError,
    WatchlistLimitError,
    create_watchlist,
    get_membership,
    leave_watchlist,
    list_members,
    list_watchlists,
    transfer_ownership,
    view_of,
)

router = APIRouter(prefix="/watchlists", tags=["watchlists"])

# The website page that opens an invite link (web/src: route /invite/:token).
INVITE_PAGE_PATH = "/invite/"
_limit_invites = limit_per_user("invites", lambda settings: settings.rate_limit_invites)

NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such watchlist, or not a member (code: watchlist_not_found)",
    }
}
OWNER_ONLY_RESPONSE: dict[int | str, dict[str, Any]] = {
    403: {"model": ErrorResponse, "description": "Not the owner (code: watchlist_owner_only)"}
}
MEMBER_NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "No such watchlist, or not a member (code: watchlist_not_found); "
        "the person is not a member (code: watchlist_member_not_found)",
    }
}
LIMIT_RESPONSE: dict[int | str, dict[str, Any]] = {
    409: {
        "model": ErrorResponse,
        "description": "Owns the most watchlists allowed (code: watchlist_limit_reached)",
    }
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
    responses=LIMIT_RESPONSE,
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


@router.get(
    "/{watchlist_id}/members",
    response_model=MemberPage,
    operation_id="list_watchlist_members",
    responses=NOT_FOUND_RESPONSE,
)
def list_watchlist_members(
    membership: Membership, page: Pagination, db: Annotated[Session, Depends(get_db)]
) -> MemberPage:
    """The people in the watchlist in the order they joined: name, nickname, avatar, role."""
    members, total = list_members(db, membership.watchlist_id, limit=page.limit, offset=page.offset)
    return MemberPage(
        items=[MemberResponse.of(member, user) for member, user in members],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.delete(
    "/{watchlist_id}/members/{user_id}",
    status_code=204,
    operation_id="remove_watchlist_member",
    responses={**MEMBER_NOT_FOUND_RESPONSE, **OWNER_ONLY_RESPONSE},
)
def remove_watchlist_member(
    user_id: uuid.UUID, membership: Membership, db: Annotated[Session, Depends(get_db)]
) -> Response:
    """Leave the watchlist (your own user ID) or remove a member (owner only).

    When the owner leaves, the longest-standing member becomes the owner; when the last
    member leaves, the watchlist is deleted with everything in it.
    """
    if user_id != membership.user_id:
        _require_owner(membership)
        if get_membership(db, membership.watchlist_id, user_id) is None:
            raise ApiError(404, ErrorCode.WATCHLIST_MEMBER_NOT_FOUND)
    leave_watchlist(db, membership.watchlist, user_id)
    db.commit()
    return Response(status_code=204)


@router.put(
    "/{watchlist_id}/owner",
    response_model=WatchlistResponse,
    operation_id="transfer_watchlist_ownership",
    responses={**MEMBER_NOT_FOUND_RESPONSE, **OWNER_ONLY_RESPONSE, **LIMIT_RESPONSE},
)
def transfer_watchlist_ownership(
    body: OwnerTransfer,
    membership: Membership,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WatchlistResponse:
    """Hand the watchlist to another member (owner only); you stay in it as a member.

    The new owner must have room under their limit of owned watchlists.
    """
    _require_owner(membership)
    try:
        transfer_ownership(
            db,
            membership.watchlist,
            body.user_id,
            max_owned=settings.max_watchlists_per_owner,
        )
    except MemberNotFoundError:
        raise ApiError(404, ErrorCode.WATCHLIST_MEMBER_NOT_FOUND) from None
    except WatchlistLimitError:
        raise ApiError(409, ErrorCode.WATCHLIST_LIMIT_REACHED) from None
    db.commit()
    return WatchlistResponse.of(view_of(db, membership))


@router.get(
    "/{watchlist_id}/invites",
    response_model=InvitePage,
    operation_id="list_watchlist_invites",
    responses={**NOT_FOUND_RESPONSE, **OWNER_ONLY_RESPONSE},
)
def list_watchlist_invites(
    membership: Membership, page: Pagination, db: Annotated[Session, Depends(get_db)]
) -> InvitePage:
    """Open invites of the watchlist, newest first (owner only). Links are not shown again."""
    _require_owner(membership)
    invites, total = list_open_invites(
        db, membership.watchlist_id, limit=page.limit, offset=page.offset
    )
    return InvitePage(
        items=[InviteResponse.of(invite) for invite in invites],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "/{watchlist_id}/invites",
    response_model=CreatedInviteResponse,
    status_code=201,
    operation_id="create_watchlist_invite",
    dependencies=[Depends(_limit_invites)],
    responses={
        **NOT_FOUND_RESPONSE,
        **OWNER_ONLY_RESPONSE,
        409: {
            "model": ErrorResponse,
            "description": "Too many open invites (code: invite_limit_reached); "
            "the watchlist is full (code: watchlist_member_limit_reached)",
        },
        **RATE_LIMIT_RESPONSE,
    },
)
def create_watchlist_invite(
    membership: Membership,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CreatedInviteResponse:
    """Create a one-time invite link (owner only); it works for INVITE_LIFETIME_DAYS days.

    The link is in this response only: the server keeps just a hash of it.
    """
    _require_owner(membership)
    try:
        created = create_invite(
            db,
            membership.watchlist,
            user,
            lifetime=timedelta(days=settings.invite_lifetime_days),
            max_open=settings.max_open_invites_per_watchlist,
            max_members=settings.max_watchlist_members,
        )
    except InviteLimitError:
        raise ApiError(409, ErrorCode.INVITE_LIMIT_REACHED) from None
    except MemberLimitError:
        raise ApiError(409, ErrorCode.WATCHLIST_MEMBER_LIMIT_REACHED) from None
    db.commit()
    invite = created.invite
    return CreatedInviteResponse(
        id=invite.id,
        created_at=invite.created_at,
        expires_at=invite.expires_at,
        token=created.token,
        url=f"{settings.public_url}{INVITE_PAGE_PATH}{created.token}",
    )


@router.delete(
    "/{watchlist_id}/invites/{invite_id}",
    status_code=204,
    operation_id="revoke_watchlist_invite",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "No such watchlist, or not a member (code: watchlist_not_found); "
            "no open invite with this ID (code: invite_not_found)",
        },
        **OWNER_ONLY_RESPONSE,
    },
)
def revoke_watchlist_invite(
    invite_id: uuid.UUID, membership: Membership, db: Annotated[Session, Depends(get_db)]
) -> Response:
    """Revoke an open invite (owner only): its link stops working."""
    _require_owner(membership)
    try:
        revoke_invite(db, membership.watchlist_id, invite_id)
    except InviteNotFoundError:
        raise ApiError(404, ErrorCode.INVITE_NOT_FOUND) from None
    db.commit()
    return Response(status_code=204)
