"""User data returned by the API."""

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.models import Locale, Role
from app.services.users import DISPLAY_NAME_MAX_LENGTH


class UserResponse(BaseModel):
    """The signed-in user's own profile."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    locale: Locale
    role: Role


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

    @field_validator("display_name", "locale", mode="before")
    @classmethod
    def _null_is_not_a_value(cls, value: object) -> object:
        # Leaving a field out keeps it; sending null would erase it, which is not allowed.
        if value is None:
            raise ValueError("must not be null")
        return value
