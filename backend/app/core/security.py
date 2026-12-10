"""Access control for endpoints.

Every router is protected by `require_auth` unless it is explicitly listed as public
in app/main.py. Tests check through the OpenAPI schema and real requests that no other
endpoint is reachable without sign-in.
"""

from typing import Annotated

from fastapi import Depends, Request, Response
from fastapi.requests import HTTPConnection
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
REFRESH_TOKEN_COOKIE = "refresh_token"
_HOST_ONLY_PREFIX = "__Host-"


def is_https(settings: Settings) -> bool:
    return settings.public_url.startswith("https://")


def cookie_name(name: str, settings: Settings) -> str:
    """The name a cookie of ours really has.

    Over HTTPS every cookie gets the __Host- prefix. Browsers then accept it only from
    this exact host, with Secure and Path=/, so a sibling subdomain (another project on
    the same domain) can neither plant nor overwrite it. Local development over plain
    HTTP cannot use the prefix and keeps the bare name.
    """
    return _HOST_ONLY_PREFIX + name if is_https(settings) else name


def read_cookie(request: HTTPConnection, name: str) -> str | None:
    return request.cookies.get(cookie_name(name, get_settings()))


def set_cookie(response: Response, name: str, value: str, max_age: int, settings: Settings) -> None:
    """Set one of our cookies: httpOnly (unreadable by scripts), SameSite=Lax (it still
    comes back on top-level navigation, such as Google's redirect), Secure over HTTPS."""
    response.set_cookie(
        cookie_name(name, settings),
        value,
        max_age=max_age,
        path="/",
        secure=is_https(settings),
        httponly=True,
        samesite="lax",
    )


def delete_cookie(response: Response, name: str, settings: Settings) -> None:
    # A __Host- cookie is removed only by a Set-Cookie with the same attributes.
    response.delete_cookie(
        cookie_name(name, settings),
        path="/",
        secure=is_https(settings),
        httponly=True,
        samesite="lax",
    )


class _AccessTokenCookie(APIKeyCookie):
    """The access token cookie under its real name (see cookie_name)."""

    async def __call__(self, request: HTTPConnection) -> str | None:
        return read_cookie(request, ACCESS_TOKEN_COOKIE)


cookie_scheme = _AccessTokenCookie(
    name=ACCESS_TOKEN_COOKIE,
    scheme_name="APIKeyCookie",
    description="Set by the server after sign-in; named __Host-access_token over HTTPS.",
    auto_error=False,
)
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


def set_session_cookies(response: Response, tokens: IssuedTokens, settings: Settings) -> None:
    """Give a browser its session cookies."""
    for name, value, expires_at in (
        (ACCESS_TOKEN_COOKIE, tokens.access_token, tokens.access_expires_at),
        (REFRESH_TOKEN_COOKIE, tokens.refresh_token, tokens.refresh_expires_at),
    ):
        max_age = int((expires_at - utc_now()).total_seconds())
        set_cookie(response, name, value, max_age, settings)


def clear_session_cookies(response: Response, settings: Settings) -> None:
    for name in (ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE):
        delete_cookie(response, name, settings)
