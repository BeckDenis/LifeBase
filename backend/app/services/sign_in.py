"""Who may sign in: maps a confirmed provider identity to a user of the portal.

1. A known provider account signs in its user.
2. Otherwise a user with the same (provider-verified) email gets the account linked,
   e.g. the first admin created by scripts/manage_users.py.
3. Otherwise a new user is created if the registration mode allows it:
   "allowlist" needs the email in allowed_emails, "open" lets anyone in, "invite"
   needs an open watchlist invite: the new person joins that watchlist at once, which
   uses the invite up, so one link signs up one person.
Disabled users are refused in every case. Functions do not commit.
"""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AllowedEmail, Provider, User, UserIdentity
from app.models.user import normalize_email
from app.schemas.errors import ErrorCode
from app.services.google_oidc import SignInError
from app.services.invites import (
    InviteNotFoundError,
    MemberLimitError,
    accept_invite,
    find_open_invite,
)
from app.services.usernames import suggest_username
from app.services.users import DISPLAY_NAME_MAX_LENGTH, get_user_by_email

RegistrationMode = Literal["allowlist", "invite", "open"]


def _has_open_invite(session: Session, invite_token: str | None) -> bool:
    if invite_token is None:
        return False
    try:
        find_open_invite(session, invite_token)
    except InviteNotFoundError:
        return False
    return True


def _may_register(
    session: Session, email: str, mode: RegistrationMode, invite_token: str | None
) -> bool:
    match mode:
        case "open":
            return True
        case "allowlist":
            return session.get(AllowedEmail, email) is not None
        case "invite":
            return _has_open_invite(session, invite_token)


def _display_name(name: str | None, email: str) -> str:
    """The provider's name, or the part of the email before "@". Editable in the profile."""
    candidate = (name or "").strip() or email.split("@", 1)[0]
    return candidate[:DISPLAY_NAME_MAX_LENGTH]


def resolve_user(
    session: Session,
    *,
    provider: Provider,
    subject: str,
    email: str,
    name: str | None,
    mode: RegistrationMode,
    invite_token: str | None = None,
    max_members: int = 50,
) -> User:
    """Return the user for a confirmed identity, creating or linking as allowed.

    `invite_token` is the watchlist invite the person arrived with, if any. In the
    "invite" mode a new person is signed up only with an open invite and joins its
    watchlist at once (`max_members` applies). In other cases the invite is left for the
    person to accept on the website.
    """
    email = normalize_email(email)
    identity = session.scalars(
        select(UserIdentity).where(
            UserIdentity.provider == provider, UserIdentity.subject == subject
        )
    ).one_or_none()

    if identity is not None:
        user = identity.user
        if not user.is_active:
            raise SignInError(ErrorCode.ACCOUNT_DISABLED)
        return user

    created = False
    user_or_none = get_user_by_email(session, email)
    if user_or_none is not None:
        user = user_or_none
        if not user.is_active:
            raise SignInError(ErrorCode.ACCOUNT_DISABLED)
        if any(i.provider == provider for i in user.identities):
            # Same email, but a different account at this provider is already linked.
            raise SignInError(ErrorCode.ACCOUNT_CONFLICT)
    elif _may_register(session, email, mode, invite_token):
        display_name = _display_name(name, email)
        user = User(
            email=email,
            display_name=display_name,
            username=suggest_username(session, display_name),
        )
        session.add(user)
        created = True
    else:
        raise SignInError(ErrorCode.REGISTRATION_CLOSED)

    user.identities.append(UserIdentity(provider=provider, subject=subject))
    session.flush()
    if created and mode == "invite" and invite_token is not None:
        _join_by_invite(session, user, invite_token, max_members)
    return user


def _join_by_invite(session: Session, user: User, invite_token: str, max_members: int) -> None:
    """A person signed up by invite joins its watchlist, or is not signed up at all."""
    try:
        accept_invite(session, invite_token, user, max_members=max_members)
    except InviteNotFoundError:
        raise SignInError(ErrorCode.INVITE_NOT_FOUND) from None
    except MemberLimitError:
        raise SignInError(ErrorCode.WATCHLIST_MEMBER_LIMIT_REACHED) from None
