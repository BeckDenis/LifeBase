"""Database models. Import every new model here so Alembic can see it."""

from app.models.auth import AuthSession, ClientType
from app.models.base import Base
from app.models.user import AllowedEmail, Locale, Provider, Role, User, UserIdentity

__all__ = [
    "AllowedEmail",
    "AuthSession",
    "Base",
    "ClientType",
    "Locale",
    "Provider",
    "Role",
    "User",
    "UserIdentity",
]
