"""A watchlist's own labels as the API shows them."""

import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

from app.models import LabelColor, WatchlistLabel
from app.models.title import LABEL_NAME_MAX_LENGTH
from app.schemas.pagination import PageInfo

LabelName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=LABEL_NAME_MAX_LENGTH),
]


class LabelResponse(BaseModel):
    id: uuid.UUID
    watchlist_id: uuid.UUID
    name: str
    color: LabelColor
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, label: WatchlistLabel) -> "LabelResponse":
        return cls(
            id=label.id,
            watchlist_id=label.watchlist_id,
            name=label.name,
            color=LabelColor(label.color),
            created_at=label.created_at,
            updated_at=label.updated_at,
        )


class LabelBrief(BaseModel):
    """A label as shown on an entry."""

    id: uuid.UUID
    name: str
    color: LabelColor

    @classmethod
    def of(cls, label: WatchlistLabel) -> "LabelBrief":
        return cls(id=label.id, name=label.name, color=LabelColor(label.color))


class LabelPage(PageInfo):
    items: list[LabelResponse]


class LabelCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: LabelName
    color: LabelColor = LabelColor.GRAY


class LabelUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: LabelName | None = None
    color: LabelColor | None = None

    @model_validator(mode="after")
    def _not_cleared(self) -> Self:
        for name in ("name", "color"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self
