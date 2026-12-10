"""User data returned by the API."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.models import Locale, Role


class UserResponse(BaseModel):
    """The signed-in user's own profile."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    locale: Locale
    role: Role
