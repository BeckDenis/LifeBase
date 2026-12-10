"""Protection against cross-site request forgery (CSRF).

Browsers attach cookies to requests that another site triggers. So every request that
changes data (POST, PUT, PATCH, DELETE) and carries our session cookies must come from
our own site: its Origin header (or, if a browser omits it, the Referer) must match
PUBLIC_URL. Browsers set these headers themselves; pages cannot forge them.

Requests with an Authorization header (mobile apps, the assistant) carry no cookies to
abuse and are not checked. SameSite=Lax cookies are a second layer of the same defense.
"""

from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response

from app.core.config import Settings, get_settings
from app.core.errors import error_response
from app.core.security import ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE, cookie_name
from app.schemas.errors import ErrorCode

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _origin(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme}://{parts.netloc}".lower()


def is_cross_site(request: Request, settings: Settings) -> bool:
    """True if a cookie-authenticated request that changes data did not come from our site."""
    if request.method not in UNSAFE_METHODS or "authorization" in request.headers:
        return False
    names = (cookie_name(name, settings) for name in (ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE))
    if not any(name in request.cookies for name in names):
        return False
    origin = _origin(request.headers.get("origin")) or _origin(request.headers.get("referer"))
    return origin != _origin(settings.public_url)


def register_csrf_protection(app: FastAPI) -> None:
    @app.middleware("http")
    async def reject_cross_site_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if is_cross_site(request, get_settings()):
            return error_response(403, ErrorCode.CSRF_FAILED)
        return await call_next(request)
