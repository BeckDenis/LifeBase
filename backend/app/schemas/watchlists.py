"""Watchlists as the API shows them."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import TitleStatus, User, WatchlistMember, WatchlistRole
from app.models.watchlist import WATCHLIST_NAME_MAX_LENGTH
from app.schemas.pagination import PageInfo
from app.services.avatars import avatar_url
from app.services.profile import DefaultAvatar
from app.services.watchlists import WatchlistView

WatchlistName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=WATCHLIST_NAME_MAX_LENGTH),
]


class TitleCounts(BaseModel):
    """How many entries the watchlist has, in total and by status."""

    total: int
    want: int
    now: int
    pause: int
    done: int

    @classmethod
    def of(cls, by_status: dict[TitleStatus, int]) -> "TitleCounts":
        return cls(
            total=sum(by_status.values()),
            want=by_status.get(TitleStatus.WANT, 0),
            now=by_status.get(TitleStatus.NOW, 0),
            pause=by_status.get(TitleStatus.PAUSE, 0),
            done=by_status.get(TitleStatus.DONE, 0),
        )


class WatchlistResponse(BaseModel):
    """A watchlist as the signed-in member sees it."""

    id: uuid.UUID
    name: str
    my_role: WatchlistRole = Field(description="The signed-in user's role in this watchlist.")
    member_count: int = Field(description="How many people are in the watchlist, owner included.")
    title_counts: TitleCounts
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, view: WatchlistView) -> "WatchlistResponse":
        watchlist = view.watchlist
        return cls(
            id=watchlist.id,
            name=watchlist.name,
            my_role=view.my_role,
            member_count=view.member_count,
            title_counts=TitleCounts.of(view.status_counts),
            created_at=watchlist.created_at,
            updated_at=watchlist.updated_at,
        )


class WatchlistPage(PageInfo):
    items: list[WatchlistResponse]


class WatchlistCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: WatchlistName


class WatchlistUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: WatchlistName


class MemberResponse(BaseModel):
    """A person in a watchlist, as the other members see them. Never the email."""

    user_id: uuid.UUID
    display_name: str
    username: str
    default_avatar: DefaultAvatar | None = Field(
        description="Code of the chosen default avatar picture; null if none."
    )
    avatar_url: str | None = Field(
        description="Address of the uploaded avatar picture, relative to the site; null if none."
    )
    role: WatchlistRole
    joined_at: datetime

    @classmethod
    def of(cls, membership: WatchlistMember, user: User) -> "MemberResponse":
        return cls(
            user_id=user.id,
            display_name=user.display_name,
            username=user.username,
            default_avatar=None
            if user.default_avatar is None
            else DefaultAvatar(user.default_avatar),
            avatar_url=avatar_url(user.avatar_token),
            role=membership.role,
            joined_at=membership.created_at,
        )


class MemberPage(PageInfo):
    items: list[MemberResponse]


class OwnerTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID = Field(description="The member who becomes the owner.")
