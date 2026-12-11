"""Watchlists: lists of titles shared by their members. Access goes through membership."""

import uuid
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.common import CreatedAt, Timestamps, UUIDPrimaryKey, str_enum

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
