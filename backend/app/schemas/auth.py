"""Request and response bodies for keeping a session alive."""

from datetime import datetime

from pydantic import BaseModel, Field


class RefreshRequest(BaseModel):
    """Mobile apps send the refresh token in the body; the website uses its cookie."""

    refresh_token: str = Field(min_length=1, max_length=200)


class SessionResponse(BaseModel):
    """When the new tokens expire. Tokens themselves are included only for mobile apps;
    the website gets them in httpOnly cookies that scripts cannot read."""

    access_expires_at: datetime
    refresh_expires_at: datetime
    access_token: str | None = None
    refresh_token: str | None = None
