"""Database models. Import every new model here so Alembic can see it."""

from app.models.base import Base
from app.models.user import AllowedEmail, Locale, Provider, Role, User, UserIdentity

__all__ = ["AllowedEmail", "Base", "Locale", "Provider", "Role", "User", "UserIdentity"]
