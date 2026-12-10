"""Sign-in sessions: one row per signed-in device (browser or app)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.common import CreatedAt, UTCDateTime, UUIDPrimaryKey, str_enum
from app.models.user import User


class ClientType(StrEnum):
    # Tokens in httpOnly cookies.
    WEB = "web"
    # Tokens in the response body (native apps, later).
    MOBILE = "mobile"


class AuthSession(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "auth_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # SHA-256 of the refresh token. The token itself is never stored, so a database
    # leak does not give access to accounts.
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    client: Mapped[ClientType] = mapped_column(str_enum(ClientType, "auth_client"))
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    # Set on sign-out, when the user is disabled, or when the refresh token is rotated.
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship()
