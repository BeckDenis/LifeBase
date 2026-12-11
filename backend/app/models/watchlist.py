"""Watchlists: lists of titles shared by their members. Access goes through membership."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.common import CreatedAt, Timestamps, UTCDateTime, UUIDPrimaryKey, str_enum

WATCHLIST_NAME_MAX_LENGTH = 100


class WatchlistRole(StrEnum):
    # Manages the watchlist and its people: rename, delete, invite, remove, transfer.
    OWNER = "owner"
    # Adds, edits and deletes entries and labels, rates. A "viewer" role may come later.
    MEMBER = "member"


class Watchlist(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "watchlists"

    # The owner, also stored as the member with the owner role; services/watchlists.py
    # keeps both in step. No ON DELETE CASCADE: before an owner's account is purged, the
    # watchlist passes to another member or is deleted (services/watchlists.py).
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(WATCHLIST_NAME_MAX_LENGTH))

    members: Mapped[list["WatchlistMember"]] = relationship(
        back_populates="watchlist", cascade="all, delete-orphan", passive_deletes=True
    )
    invites: Mapped[list["WatchlistInvite"]] = relationship(
        back_populates="watchlist", cascade="all, delete-orphan", passive_deletes=True
    )


class WatchlistMember(CreatedAt, Base):
    """A person in a watchlist. `created_at` is when they joined: the longest-standing
    member becomes the owner when the owner leaves or their account is purged."""

    __tablename__ = "watchlist_members"
    __table_args__ = (
        # "My watchlists": every list request starts from the user's memberships.
        Index("ix_watchlist_members_user_id", "user_id"),
    )

    watchlist_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("watchlists.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[WatchlistRole] = mapped_column(str_enum(WatchlistRole, "watchlist_role"))

    watchlist: Mapped[Watchlist] = relationship(back_populates="members")


class WatchlistInvite(UUIDPrimaryKey, CreatedAt, Base):
    """A one-time link that lets a person join a watchlist until it expires.

    Only a hash of the link's token is stored: the token itself is shown once, to the
    owner who creates the invite. Accepting sets `used_by` and `used_at`; revoking
    deletes the row. Used and expired invites are deleted by the daily cleanup job.
    """

    __tablename__ = "watchlist_invites"

    watchlist_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("watchlists.id", ondelete="CASCADE"), index=True
    )
    # SHA-256 of the token, hex.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # The invites of a purged account go with it.
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    watchlist: Mapped[Watchlist] = relationship(back_populates="invites")
