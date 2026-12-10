"""Sign-in sessions: issuing, checking and revoking tokens.

A session gives a client two tokens:
- an access token: a short-lived signed JWT sent with every request;
- a refresh token: a long-lived random string used to get new access tokens
  (POST /auth/refresh); it is replaced on every use. Only its SHA-256 hash is stored.

Every request checks the signature and also the session row, so signing out or
disabling a user takes effect immediately, not when the access token expires. The
check reads the database, never process memory, so several backend instances can
run side by side.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt
from pydantic import SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuthSession, ClientType, User
from app.models.common import utc_now

ACCESS_TOKEN_TTL = timedelta(minutes=15)
REFRESH_TOKEN_TTL = timedelta(days=30)
# The only accepted algorithm: tokens claiming another one ("none", RS256) are rejected.
_ALGORITHM = "HS256"
_AUDIENCE = "lifebase-access"


class InvalidTokenError(Exception):
    """The access token is missing, forged, expired or its session has ended."""


@dataclass(frozen=True)
class IssuedTokens:
    session_id: uuid.UUID
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _encode_access_token(
    auth_session: AuthSession, secret_key: SecretStr, now: datetime
) -> tuple[str, datetime]:
    expires_at = now + ACCESS_TOKEN_TTL
    claims = {
        "sub": str(auth_session.user_id),
        "sid": str(auth_session.id),
        "aud": _AUDIENCE,
        "iat": now,
        "exp": expires_at,
    }
    return jwt.encode(claims, secret_key.get_secret_value(), algorithm=_ALGORITHM), expires_at


def create_session(
    session: Session, user: User, client: ClientType, secret_key: SecretStr
) -> IssuedTokens:
    """Start a session for a user who has just signed in. Does not commit."""
    now = utc_now()
    refresh_token = secrets.token_urlsafe(32)
    auth_session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        client=client,
        expires_at=now + REFRESH_TOKEN_TTL,
    )
    session.add(auth_session)
    session.flush()
    access_token, access_expires_at = _encode_access_token(auth_session, secret_key, now)
    return IssuedTokens(
        session_id=auth_session.id,
        access_token=access_token,
        access_expires_at=access_expires_at,
        refresh_token=refresh_token,
        refresh_expires_at=auth_session.expires_at,
    )


def authenticate(session: Session, access_token: str, secret_key: SecretStr) -> User:
    """Return the signed-in user, or raise InvalidTokenError."""
    try:
        claims = jwt.decode(
            access_token,
            secret_key.get_secret_value(),
            algorithms=[_ALGORITHM],
            audience=_AUDIENCE,
            options={"require": ["sub", "sid", "exp"]},
        )
        session_id = uuid.UUID(claims["sid"])
        user_id = uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError) as error:
        raise InvalidTokenError from error

    auth_session = session.get(AuthSession, session_id)
    if (
        auth_session is None
        or auth_session.user_id != user_id
        or auth_session.revoked_at is not None
        or auth_session.expires_at <= utc_now()
        or not auth_session.user.is_active
    ):
        raise InvalidTokenError
    return auth_session.user


def revoke_user_sessions(session: Session, user_id: uuid.UUID) -> int:
    """End all open sessions of a user (e.g. when they are disabled). Does not commit."""
    result = session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utc_now())
        .execution_options(synchronize_session="fetch")
    )
    return result.rowcount  # type: ignore[attr-defined, no-any-return]  # CursorResult


@dataclass(frozen=True)
class RefreshedSession:
    client: ClientType
    tokens: IssuedTokens


def _find_by_refresh_token(session: Session, refresh_token: str) -> AuthSession | None:
    token_hash = hash_token(refresh_token)
    return session.scalars(
        select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
    ).one_or_none()


def refresh(session: Session, refresh_token: str, secret_key: SecretStr) -> RefreshedSession:
    """Exchange a refresh token for new tokens (rotation). Does not commit.

    The presented token stops working. Presenting an already replaced token means a
    copy exists somewhere else, so the session is revoked (the caller commits that
    revocation and answers 401).
    """
    now = utc_now()
    auth_session = _find_by_refresh_token(session, refresh_token)
    if auth_session is None:
        reused = session.scalars(
            select(AuthSession).where(
                AuthSession.previous_refresh_token_hash == hash_token(refresh_token)
            )
        ).one_or_none()
        if reused is not None and reused.revoked_at is None:
            reused.revoked_at = now
            session.flush()
        raise InvalidTokenError
    if (
        auth_session.revoked_at is not None
        or auth_session.expires_at <= now
        or not auth_session.user.is_active
    ):
        raise InvalidTokenError

    new_refresh_token = secrets.token_urlsafe(32)
    auth_session.previous_refresh_token_hash = auth_session.refresh_token_hash
    auth_session.refresh_token_hash = hash_token(new_refresh_token)
    # Sliding expiry: an active user stays signed in.
    auth_session.expires_at = now + REFRESH_TOKEN_TTL
    session.flush()
    access_token, access_expires_at = _encode_access_token(auth_session, secret_key, now)
    return RefreshedSession(
        client=auth_session.client,
        tokens=IssuedTokens(
            session_id=auth_session.id,
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=new_refresh_token,
            refresh_expires_at=auth_session.expires_at,
        ),
    )


def revoke(session: Session, refresh_token: str) -> None:
    """Sign out: end the session this refresh token belongs to. Does not commit.

    Unknown or already ended sessions are ignored, so signing out never fails.
    """
    auth_session = _find_by_refresh_token(session, refresh_token)
    if auth_session is not None and auth_session.revoked_at is None:
        auth_session.revoked_at = utc_now()
        session.flush()
