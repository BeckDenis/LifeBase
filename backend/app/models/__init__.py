"""Database models. Import every new model here so Alembic can see it."""

from app.models.auth import AuthSession, ClientType
from app.models.base import Base
from app.models.rate_limit import RateLimitCounter
from app.models.user import (
    AllowedEmail,
    Locale,
    Provider,
    Role,
    Section,
    Theme,
    User,
    UserIdentity,
    UserSection,
)
from app.models.watchlist import Watchlist, WatchlistInvite, WatchlistMember, WatchlistRole

__all__ = [
    "AllowedEmail",
    "AuthSession",
    "Base",
    "ClientType",
    "Locale",
    "Provider",
    "RateLimitCounter",
    "Role",
    "Section",
    "Theme",
    "User",
    "UserIdentity",
    "UserSection",
    "Watchlist",
    "WatchlistInvite",
    "WatchlistMember",
    "WatchlistRole",
]
