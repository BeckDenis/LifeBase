"""Watchlist invites: one-time links that let a person join a watchlist.

The token is a random secret shown once, to the owner who creates the invite; only its
SHA-256 hash is stored, so a copy of the database cannot be turned into working links.
An invite is open while it is unused and not expired; revoking deletes it. Functions do
not commit: the caller does.
"""

import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.models import (
    Section,
    User,
    Watchlist,
    WatchlistInvite,
    WatchlistMember,
    WatchlistRole,
)
from app.models.common import utc_now
from app.services.profile import set_enabled_sections
from app.services.watchlists import get_membership, member_count

# The website page that opens an invite link (web/src: route /invite/:token).
INVITE_PAGE_PATH = "/invite/"
# Shape of a token as create_invite makes it; anything else is not looked up.
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{20,100}$")


class InviteNotFoundError(Exception):
    """No open invite with this token: unknown, used, revoked or expired."""


class InviteLimitError(Exception):
    """The watchlist already has as many open invites as the settings allow."""


class MemberLimitError(Exception):
    """The watchlist already has as many members as the settings allow."""


@dataclass(frozen=True)
class CreatedInvite:
    invite: WatchlistInvite
    # The secret part of the link; it exists only here, never in the database.
    token: str


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _is_open(moment: datetime) -> list[ColumnElement[bool]]:
    return [WatchlistInvite.used_at.is_(None), WatchlistInvite.expires_at > moment]


def _open_count(session: Session, watchlist_id: uuid.UUID, moment: datetime) -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(WatchlistInvite)
            .where(WatchlistInvite.watchlist_id == watchlist_id, *_is_open(moment))
        )
        or 0
    )


def create_invite(
    session: Session,
    watchlist: Watchlist,
    creator: User,
    *,
    lifetime: timedelta,
    max_open: int,
    max_members: int,
    now: datetime | None = None,
) -> CreatedInvite:
    """A new invite to the watchlist, open for `lifetime`."""
    moment = now or utc_now()
    if member_count(session, watchlist.id) >= max_members:
        raise MemberLimitError
    if _open_count(session, watchlist.id, moment) >= max_open:
        raise InviteLimitError
    token = secrets.token_urlsafe(32)
    invite = WatchlistInvite(
        watchlist_id=watchlist.id,
        token_hash=hash_token(token),
        created_by=creator.id,
        expires_at=moment + lifetime,
    )
    session.add(invite)
    session.flush()
    return CreatedInvite(invite, token)


def list_open_invites(
    session: Session,
    watchlist_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
    now: datetime | None = None,
) -> tuple[list[WatchlistInvite], int]:
    """The watchlist's open invites, newest first, and how many there are."""
    moment = now or utc_now()
    invites = session.scalars(
        select(WatchlistInvite)
        .where(WatchlistInvite.watchlist_id == watchlist_id, *_is_open(moment))
        .order_by(WatchlistInvite.created_at.desc(), WatchlistInvite.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(invites), _open_count(session, watchlist_id, moment)


def revoke_invite(
    session: Session, watchlist_id: uuid.UUID, invite_id: uuid.UUID, now: datetime | None = None
) -> None:
    """Delete an open invite of this watchlist."""
    invite = session.get(WatchlistInvite, invite_id)
    moment = now or utc_now()
    if (
        invite is None
        or invite.watchlist_id != watchlist_id
        or invite.used_at is not None
        or invite.expires_at <= moment
    ):
        raise InviteNotFoundError
    session.delete(invite)
    session.flush()


def find_open_invite(session: Session, token: str, now: datetime | None = None) -> WatchlistInvite:
    moment = now or utc_now()
    invite = session.scalars(
        select(WatchlistInvite).where(
            WatchlistInvite.token_hash == hash_token(token), *_is_open(moment)
        )
    ).first()
    if invite is None:
        raise InviteNotFoundError
    return invite


def accept_invite(
    session: Session,
    token: str,
    user: User,
    *,
    max_members: int,
    now: datetime | None = None,
) -> WatchlistMember:
    """Join the watchlist by an open invite and enable the watchlist section.

    A person who is already a member stays one and the invite stays open for someone
    else. The invite is marked used with one conditional UPDATE, so two people accepting
    the same link at once cannot both get in.
    """
    moment = now or utc_now()
    invite = find_open_invite(session, token, moment)
    existing = get_membership(session, invite.watchlist_id, user.id)
    if existing is not None:
        return existing
    if member_count(session, invite.watchlist_id) >= max_members:
        raise MemberLimitError
    result = session.execute(
        update(WatchlistInvite)
        .where(WatchlistInvite.id == invite.id, *_is_open(moment))
        .values(used_by=user.id, used_at=moment)
        .execution_options(synchronize_session=False)
    )
    if getattr(result, "rowcount", 0) != 1:
        raise InviteNotFoundError
    membership = WatchlistMember(
        watchlist_id=invite.watchlist_id, user_id=user.id, role=WatchlistRole.MEMBER
    )
    session.add(membership)
    enabled = [row.section for row in user.sections]
    if Section.WATCHLIST not in enabled:
        set_enabled_sections(session, user, [*enabled, Section.WATCHLIST])
    session.flush()
    session.refresh(invite)
    return membership


def purge_closed(session: Session, now: datetime | None = None) -> int:
    """Delete used and expired invites; they can no longer let anyone in."""
    moment = now or utc_now()
    result = session.execute(
        delete(WatchlistInvite).where(
            or_(WatchlistInvite.used_at.is_not(None), WatchlistInvite.expires_at <= moment)
        )
    )
    return int(getattr(result, "rowcount", 0) or 0)


def used_by(session: Session, token: str, user_id: uuid.UUID) -> bool:
    """Whether this person has already joined by this invite."""
    return (
        session.scalar(
            select(WatchlistInvite.id).where(
                WatchlistInvite.token_hash == hash_token(token), WatchlistInvite.used_by == user_id
            )
        )
        is not None
    )
