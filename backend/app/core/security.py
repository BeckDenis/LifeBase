"""Access control for endpoints.

Every router is protected by `require_auth` unless it is explicitly listed as public
in app/main.py. Tests check through the OpenAPI schema and real requests that no other
endpoint is reachable without sign-in.
"""

from typing import Annotated

from fastapi import Depends, Request, Response
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.models import User
from app.models.common import utc_now
from app.schemas.errors import ErrorCode
from app.services.auth_sessions import InvalidTokenError, IssuedTokens, authenticate

# How clients send the access token. Declared as security schemes, so OpenAPI marks
# protected endpoints and generated clients know how to authenticate.
# Web: an httpOnly cookie set by the server. Mobile apps: an "Authorization: Bearer" header.
ACCESS_TOKEN_COOKIE = "access_token"
cookie_scheme = APIKeyCookie(name=ACCESS_TOKEN_COOKIE, auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


# What a user whose account is scheduled for deletion may still do: see their profile
# (it shows the deletion date) and cancel the deletion. Sign-in, refresh and sign-out
# are public endpoints and work as usual.
ALLOWED_WHILE_DELETION_PENDING = frozenset(
    {("GET", "/api/v1/auth/me"), ("DELETE", "/api/v1/auth/me/deletion")}
)


def require_auth(
    request: Request,
    cookie_token: Annotated[str | None, Depends(cookie_scheme)],
    bearer: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """FastAPI dependency: the signed-in user, or 401 for everyone else.

    FastAPI runs it once per request, even when both the router and the endpoint
    depend on it.
    """
    token = bearer.credentials if bearer is not None else cookie_token
    if not token or settings.secret_key is None:
        raise ApiError(401, ErrorCode.NOT_AUTHENTICATED)
    try:
        user = authenticate(db, token, settings.secret_key)
    except InvalidTokenError:
        raise ApiError(401, ErrorCode.NOT_AUTHENTICATED) from None
    if (
        user.deletion_scheduled_at is not None
        and (request.method, request.url.path) not in ALLOWED_WHILE_DELETION_PENDING
    ):
        raise ApiError(403, ErrorCode.ACCOUNT_PENDING_DELETION)
    return user


# Endpoint parameter type for the signed-in user: `def handler(user: CurrentUser)`.
CurrentUser = Annotated[User, Depends(require_auth)]

# The refresh token is sent only to the auth endpoints that use it.
REFRESH_TOKEN_COOKIE = "refresh_token"
_ACCESS_COOKIE_PATH = "/api"
_REFRESH_COOKIE_PATH = "/api/v1/auth"


def set_session_cookies(response: Response, tokens: IssuedTokens, settings: Settings) -> None:
    """Give a browser its session: httpOnly (unreadable by scripts), SameSite=Lax,
    and Secure whenever the site is served over HTTPS."""
    secure = settings.public_url.startswith("https://")
    for name, value, expires_at, path in (
        (ACCESS_TOKEN_COOKIE, tokens.access_token, tokens.access_expires_at, _ACCESS_COOKIE_PATH),
        (
            REFRESH_TOKEN_COOKIE,
            tokens.refresh_token,
            tokens.refresh_expires_at,
            _REFRESH_COOKIE_PATH,
        ),
    ):
        response.set_cookie(
            name,
            value,
            max_age=int((expires_at - utc_now()).total_seconds()),
            path=path,
            secure=secure,
            httponly=True,
            samesite="lax",
        )


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_TOKEN_COOKIE, path=_ACCESS_COOKIE_PATH)
    response.delete_cookie(REFRESH_TOKEN_COOKIE, path=_REFRESH_COOKIE_PATH)
