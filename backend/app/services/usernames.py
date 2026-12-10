"""Nicknames: generating a suggestion, checking availability, changing one.

A nickname is unique, stored in lower case and shown to other people next to the
display name, so they can tell who is who. Functions do not commit: the caller does.
"""

import re
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User
from app.models.common import utc_now
from app.models.user import USERNAME_MAX_LENGTH, USERNAME_MIN_LENGTH, placeholder_username

# Names that would let someone pass for the portal itself or its staff. They look taken.
RESERVED_USERNAMES = frozenset(
    {
        "admin",
        "administrator",
        "assistant",
        "bot",
        "help",
        "lifebase",
        "moderator",
        "official",
        "root",
        "support",
        "system",
    }
)

# Russian letters to Latin, so a Russian display name suggests a readable nickname.
# Written as code points: the repository keeps Cyrillic out of code (english-only hook).
_RUSSIAN_LATIN = [
    "a", "b", "v", "g", "d", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p",
    "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya",
]  # fmt: skip
# U+0430..U+044F is the Russian alphabet without one letter, U+0451, which reads as "e".
_CYRILLIC = {chr(0x430 + index): latin for index, latin in enumerate(_RUSSIAN_LATIN)}
_CYRILLIC[chr(0x451)] = "e"
_NOT_ALLOWED = re.compile(r"[^a-z0-9_]+")
# Room for "_" and four digits when the plain suggestion is taken.
_BASE_MAX_LENGTH = USERNAME_MAX_LENGTH - 5
_ATTEMPTS = 20


class UsernameTakenError(Exception):
    """Another account has this nickname, or it is reserved."""


class UsernameChangeTooSoonError(Exception):
    """The nickname was changed less than USERNAME_CHANGE_INTERVAL ago."""


def _base_from_name(display_name: str) -> str:
    latin = "".join(_CYRILLIC.get(char, char) for char in display_name.lower())
    base = _NOT_ALLOWED.sub("_", latin).strip("_")[:_BASE_MAX_LENGTH].rstrip("_")
    return base if len(base) >= USERNAME_MIN_LENGTH else "user"


def _taken(session: Session, username: str, *, except_user: User | None = None) -> bool:
    if username in RESERVED_USERNAMES:
        return True
    query = select(func.count()).select_from(User).where(User.username == username)
    if except_user is not None:
        query = query.where(User.id != except_user.id)
    return session.scalar(query) != 0


def suggest_username(session: Session, display_name: str) -> str:
    """A free nickname made from the display name, e.g. "Anna Smith" -> "anna_smith".

    Never made from the email: the nickname is visible to other people.
    """
    base = _base_from_name(display_name)
    candidates = [base] + [f"{base}_{secrets.randbelow(10_000):04d}" for _ in range(_ATTEMPTS)]
    for candidate in candidates:
        if not _taken(session, candidate):
            return candidate
    return placeholder_username()


def is_available(session: Session, username: str, user: User) -> bool:
    """Whether `user` could take this nickname now; their own current one counts as free."""
    return not _taken(session, username, except_user=user)


def change_username(session: Session, user: User, username: str) -> None:
    """Set a new nickname, enforcing uniqueness and, after onboarding, the change interval.

    A unique constraint still guards against two requests taking the same name at once:
    the caller turns that IntegrityError into "taken" as well.
    """
    if username == user.username:
        return
    if user.username_change_available_at is not None:
        raise UsernameChangeTooSoonError
    if _taken(session, username, except_user=user):
        raise UsernameTakenError
    user.username = username
    if user.onboarding_completed_at is not None:
        # Choosing a nickname during onboarding is free; later changes start the interval.
        user.username_changed_at = utc_now()
