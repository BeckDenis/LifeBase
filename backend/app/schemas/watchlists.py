"""Watchlists as the API shows them."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import WatchlistRole
from app.models.watchlist import WATCHLIST_NAME_MAX_LENGTH
from app.schemas.pagination import PageInfo
from app.services.watchlists import WatchlistView

WatchlistName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=WATCHLIST_NAME_MAX_LENGTH),
]


class WatchlistResponse(BaseModel):
    """A watchlist as the signed-in member sees it."""

    id: uuid.UUID
    name: str
    my_role: WatchlistRole = Field(description="The signed-in user's role in this watchlist.")
    member_count: int = Field(description="How many people are in the watchlist, owner included.")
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
