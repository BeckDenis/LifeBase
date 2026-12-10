"""User data returned by the API."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
)

from app.models import Locale, Role, Section, Theme
from app.services.avatars import avatar_url
from app.services.profile import DefaultAvatar
from app.services.users import DISPLAY_NAME_MAX_LENGTH


class UserResponse(BaseModel):
    """The signed-in user's own profile."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    locale: Locale
    role: Role
    theme: Theme
    default_avatar: DefaultAvatar | None = Field(
        description="Code of the chosen default avatar picture; null if none is chosen."
    )
    avatar_token: str | None = Field(exclude=True)
    enabled_sections: list[Section] = Field(
        description="Sections the user has turned on, in the portal's order; may be empty."
    )
    onboarding_completed_at: datetime | None = Field(
        description="When the first-visit setup was finished; null shows the setup."
    )
    deletion_scheduled_at: datetime | None = Field(
        description="When the account will be deleted; null if no deletion is requested."
    )
    updated_at: datetime

    @computed_field(  # type: ignore[prop-decorator]  # pydantic's documented usage
        description="Address of the uploaded avatar picture, relative to the site; null if "
        "none. An uploaded picture and a default one are never set together."
    )
    @property
    def avatar_url(self) -> str | None:
        return avatar_url(self.avatar_token)


class DeletionRequest(BaseModel):
    """Confirms the deletion: the user types the email of their account."""

    model_config = ConfigDict(extra="forbid")

    confirm_email: str = Field(max_length=320)


class DeletionScheduled(BaseModel):
    deletion_scheduled_at: datetime


DisplayName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=DISPLAY_NAME_MAX_LENGTH)
]


class ProfileUpdate(BaseModel):
    """Fields the user may change in their own profile. Send only what changes.

    Email and role are not here on purpose: email comes from the sign-in provider,
    roles are changed only by administrators. Unknown fields are rejected.
    """

    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName | None = None
    locale: Locale | None = None
    theme: Theme | None = None
    default_avatar: DefaultAvatar | None = Field(
        default=None, description="A default avatar code; null removes the choice."
    )
    enabled_sections: list[Section] | None = Field(
        default=None,
        max_length=len(Section),
        description="The complete list of enabled sections; it replaces the current one.",
    )
    onboarding_completed: bool | None = Field(
        default=None, description="true when the first-visit setup is finished."
    )

    @field_validator(
        "display_name",
        "locale",
        "theme",
        "enabled_sections",
        "onboarding_completed",
        mode="before",
    )
    @classmethod
    def _null_is_not_a_value(cls, value: object) -> object:
        # Leaving a field out keeps it; sending null would erase it, which is not allowed.
        if value is None:
            raise ValueError("must not be null")
        return value
