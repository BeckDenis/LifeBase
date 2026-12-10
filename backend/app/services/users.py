"""User administration: the first admin, the email allow-list, disabling users.

Used by scripts/manage_users.py now and by admin endpoints later. Functions do not
commit: the caller decides when the transaction ends.
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import AllowedEmail, Role, User
from app.models.user import normalize_email
from app.services.auth_sessions import revoke_user_sessions
from app.services.usernames import suggest_username

# A practical check, not full RFC 5322: one "@", no spaces, a dot in the domain.
# The sign-in provider confirms the real address later.
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DISPLAY_NAME_MAX_LENGTH = 100


class UserAdminError(Exception):
    """An expected problem with a machine-readable code, e.g. "user_not_found"."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _valid_email(email: str) -> str:
    normalized = normalize_email(email)
    if len(normalized) > 320 or not _EMAIL_PATTERN.match(normalized):
        raise UserAdminError("invalid_email")
    return normalized


def get_user_by_email(session: Session, email: str) -> User | None:
    return session.scalars(select(User).where(User.email == normalize_email(email))).one_or_none()


def _require_user(session: Session, email: str) -> User:
    user = get_user_by_email(session, email)
    if user is None:
        raise UserAdminError("user_not_found")
    return user


def create_admin(session: Session, email: str, display_name: str) -> User:
    """Create an admin account. They link Google on their first sign-in with this email."""
    email = _valid_email(email)
    display_name = display_name.strip()
    if not display_name or len(display_name) > DISPLAY_NAME_MAX_LENGTH:
        raise UserAdminError("invalid_display_name")
    if get_user_by_email(session, email) is not None:
        raise UserAdminError("user_exists")
    user = User(
        email=email,
        display_name=display_name,
        username=suggest_username(session, display_name),
        role=Role.ADMIN,
    )
    session.add(user)
    session.flush()
    return user


def allow_email(session: Session, email: str) -> AllowedEmail:
    email = _valid_email(email)
    if session.get(AllowedEmail, email) is not None:
        raise UserAdminError("email_already_allowed")
    allowed = AllowedEmail(email=email)
    session.add(allowed)
    session.flush()
    return allowed


def disallow_email(session: Session, email: str) -> None:
    """Remove an email from the allow-list. An existing account is not affected."""
    allowed = session.get(AllowedEmail, normalize_email(email))
    if allowed is None:
        raise UserAdminError("email_not_allowed")
    session.delete(allowed)
    session.flush()


def list_allowed_emails(session: Session) -> list[AllowedEmail]:
    return list(session.scalars(select(AllowedEmail).order_by(AllowedEmail.email)))


def set_active(session: Session, email: str, *, active: bool) -> User:
    """Disable or re-enable a user. A disabled user cannot sign in; their data is kept.

    Disabling also ends all the user's open sessions, so they are signed out at once.
    """
    user = _require_user(session, email)
    user.is_active = active
    if not active:
        revoke_user_sessions(session, user.id)
    session.flush()
    return user


def list_users(session: Session) -> list[User]:
    query = select(User).options(selectinload(User.identities)).order_by(User.email)
    return list(session.scalars(query))
