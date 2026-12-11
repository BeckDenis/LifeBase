"""Watchlist invites as the API shows them."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models import User, WatchlistInvite
from app.schemas.pagination import PageInfo
from app.services.avatars import avatar_url
from app.services.profile import DefaultAvatar


class InviteResponse(BaseModel):
    """An open invite, as the watchlist's owner sees it. The link is not shown again."""

    id: uuid.UUID
    created_at: datetime
    expires_at: datetime

    @classmethod
    def of(cls, invite: WatchlistInvite) -> "InviteResponse":
        return cls(id=invite.id, created_at=invite.created_at, expires_at=invite.expires_at)


class InvitePage(PageInfo):
    items: list[InviteResponse]


class CreatedInviteResponse(InviteResponse):
    """A new invite with its link, shown only this once."""

    token: str = Field(description="The secret part of the link; only its hash is stored.")
    url: str = Field(description="The link to send: the website's invite page with the token.")


class Inviter(BaseModel):
    """The person who created the invite. Never the email."""

    display_name: str
    username: str
    default_avatar: DefaultAvatar | None
    avatar_url: str | None

    @classmethod
    def of(cls, user: User) -> "Inviter":
        return cls(
            display_name=user.display_name,
            username=user.username,
            default_avatar=None
            if user.default_avatar is None
            else DefaultAvatar(user.default_avatar),
            avatar_url=avatar_url(user.avatar_token),
        )


class InvitePreview(BaseModel):
    """What a signed-in person sees before accepting an invite."""

    watchlist_id: uuid.UUID
    watchlist_name: str
    member_count: int
    inviter: Inviter | None = Field(description="Null if that account no longer exists.")
    expires_at: datetime
    already_member: bool = Field(description="The signed-in user is already in the watchlist.")
