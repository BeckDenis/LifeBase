"""Google sign-in for the website. Public: these endpoints are how a visitor signs in.

Both are browser navigations, not API calls: they answer with redirects. Native apps
will get a separate endpoint that exchanges a token from Google's mobile SDK.
"""

import logging
from typing import Annotated
from urllib.parse import urlencode

import httpx2
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.http import get_http_client
from app.core.rate_limiting import within_limit_per_client
from app.core.security import delete_cookie, read_cookie, set_cookie, set_session_cookies
from app.models import ClientType, Provider
from app.schemas.errors import ErrorCode, ErrorResponse
from app.services import google_oidc
from app.services.auth_sessions import create_session
from app.services.google_oidc import SignInError
from app.services.invites import INVITE_PAGE_PATH, TOKEN_PATTERN, used_by
from app.services.sign_in import resolve_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth/google", tags=["auth"])

# Holds state, nonce and the PKCE verifier between start and callback.
FLOW_COOKIE = "google_sign_in"
# The watchlist invite a visitor arrived with, kept through the sign-in (its token).
INVITE_COOKIE = "pending_invite"
# Where the browser lands after signing in: the web app.
AFTER_SIGN_IN_PATH = "/"
# Rate-limit bucket shared by start and callback, counted per client address.
SIGN_IN_BUCKET = "sign_in"


def _configured(settings: Settings) -> tuple[str, SecretStr, SecretStr] | None:
    if settings.google_client_id and settings.google_client_secret and settings.secret_key:
        return settings.google_client_id, settings.google_client_secret, settings.secret_key
    return None


def _back_to_site(
    settings: Settings, error: ErrorCode | None = None, path: str = AFTER_SIGN_IN_PATH
) -> RedirectResponse:
    query = f"?{urlencode({'sign_in_error': error.value})}" if error else ""
    response = RedirectResponse(settings.public_url + path + query, status_code=302)
    delete_cookie(response, FLOW_COOKIE, settings)
    delete_cookie(response, INVITE_COOKIE, settings)
    return response


@router.get(
    "/start",
    operation_id="start_google_sign_in",
    response_class=RedirectResponse,
    status_code=302,
    responses={503: {"model": ErrorResponse, "description": "Google sign-in not configured"}},
)
def start(
    http_request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    invite: str | None = None,
) -> RedirectResponse:
    """Send the browser to Google's sign-in page.

    `invite`: the token of a watchlist invite the visitor arrived with. It is kept
    through the sign-in: in the "invite" registration mode it lets a new person sign up
    (they join the watchlist at once); otherwise the browser comes back to the invite
    page to accept it. Too many attempts from one address return to the site with
    `?sign_in_error=rate_limited`.
    """
    config = _configured(settings)
    if config is None:
        raise ApiError(503, ErrorCode.SIGN_IN_UNAVAILABLE)
    if not within_limit_per_client(
        http_request, db, settings, SIGN_IN_BUCKET, settings.rate_limit_sign_in
    ):
        return _back_to_site(settings, ErrorCode.RATE_LIMITED)
    client_id, _client_secret, secret_key = config
    request = google_oidc.start(client_id, settings.public_url, secret_key)
    response = RedirectResponse(request.url, status_code=302)
    max_age = int(google_oidc.FLOW_TTL.total_seconds())
    # Lax: the cookie comes back on Google's top-level redirect to the callback.
    set_cookie(response, FLOW_COOKIE, request.flow_cookie, max_age, settings)
    if invite is not None and TOKEN_PATTERN.match(invite):
        set_cookie(response, INVITE_COOKIE, invite, max_age, settings)
    else:
        delete_cookie(response, INVITE_COOKIE, settings)
    return response


@router.get(
    "/callback",
    operation_id="finish_google_sign_in",
    response_class=RedirectResponse,
    status_code=302,
)
def callback(
    http_request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    http: Annotated[httpx2.Client, Depends(get_http_client)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Google sends the browser back here. Signs the user in and returns them to the site.

    Every failure redirects to the site with `?sign_in_error=<code>`. With an invite
    that the person has not joined by yet, the browser goes to the invite page.
    """
    config = _configured(settings)
    if config is None:
        return _back_to_site(settings, ErrorCode.SIGN_IN_UNAVAILABLE)
    if not within_limit_per_client(
        http_request, db, settings, SIGN_IN_BUCKET, settings.rate_limit_sign_in
    ):
        return _back_to_site(settings, ErrorCode.RATE_LIMITED)
    if error is not None:
        cancelled = error == "access_denied"
        return _back_to_site(
            settings, ErrorCode.SIGN_IN_CANCELLED if cancelled else ErrorCode.SIGN_IN_FAILED
        )
    if not code or not state:
        return _back_to_site(settings, ErrorCode.SIGN_IN_FAILED)

    client_id, client_secret, secret_key = config
    invite = read_cookie(http_request, INVITE_COOKIE)
    try:
        identity = google_oidc.finish(
            http,
            code=code,
            state=state,
            flow_cookie=read_cookie(http_request, FLOW_COOKIE),
            client_id=client_id,
            client_secret=client_secret,
            public_url=settings.public_url,
            secret_key=secret_key,
        )
        user = resolve_user(
            db,
            provider=Provider.GOOGLE,
            subject=identity.subject,
            email=identity.email,
            name=identity.name,
            mode=settings.registration_mode,
            invite_token=invite,
            max_members=settings.max_watchlist_members,
        )
    except SignInError as sign_in_error:
        db.rollback()
        logger.info("Google sign-in refused: %s", sign_in_error.code.value)
        return _back_to_site(settings, sign_in_error.code)

    tokens = create_session(db, user, ClientType.WEB, secret_key)
    db.commit()
    path = AFTER_SIGN_IN_PATH
    if invite is not None and not used_by(db, invite, user.id):
        path = INVITE_PAGE_PATH + invite
    response = _back_to_site(settings, path=path)
    set_session_cookies(response, tokens, settings)
    return response
