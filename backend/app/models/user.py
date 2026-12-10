"""Users and how they sign in. There are no passwords: identity comes from providers."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.models.base import Base
from app.models.common import CreatedAt, Timestamps, UTCDateTime, UUIDPrimaryKey, str_enum, utc_now


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"
    # A service account that acts on behalf of users (roadmap stage 9).
    ASSISTANT = "assistant"


class Locale(StrEnum):
    EN = "en"
    RU = "ru"


class Provider(StrEnum):
    GOOGLE = "google"
    TELEGRAM = "telegram"


def normalize_email(email: str) -> str:
    """Emails are compared case-insensitively, so they are stored in lower case."""
    return email.strip().lower()


class User(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "users"

    # Unique; stored in lower case. Matches the email confirmed by the sign-in provider.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    # Shown in the interface. People's names are never in the code, only here.
    display_name: Mapped[str] = mapped_column(String(100))
    locale: Mapped[Locale] = mapped_column(str_enum(Locale, "user_locale"), default=Locale.EN)
    # Set when the user links Telegram (roadmap stage 9).
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    role: Mapped[Role] = mapped_column(str_enum(Role, "user_role"), default=Role.USER)
    # A disabled user cannot sign in; their data is kept.
    is_active: Mapped[bool] = mapped_column(default=True)

    identities: Mapped[list["UserIdentity"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    @validates("email")
    def _normalize_email(self, _key: str, value: str) -> str:
        return normalize_email(value)


class UserIdentity(UUIDPrimaryKey, CreatedAt, Base):
    """A sign-in account at a provider (Google, Telegram) linked to a user."""

    __tablename__ = "user_identities"
    __table_args__ = (
        # One provider account belongs to exactly one user.
        UniqueConstraint("provider", "subject"),
        # A user links at most one account per provider.
        UniqueConstraint("user_id", "provider"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider: Mapped[Provider] = mapped_column(str_enum(Provider, "identity_provider"))
    # The provider's stable user ID ("sub" in OpenID Connect). Never the email: it can change.
    subject: Mapped[str] = mapped_column(String(255))

    user: Mapped[User] = relationship(back_populates="identities")


class AllowedEmail(Base):
    """Emails allowed to sign up when the registration mode is "allowlist"."""

    __tablename__ = "allowed_emails"

    email: Mapped[str] = mapped_column(String(320), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    @validates("email")
    def _normalize_email(self, _key: str, value: str) -> str:
        return normalize_email(value)
