"""Google sign-in for the website. Public: these endpoints are how a visitor signs in.

Both are browser navigations, not API calls: they answer with redirects. Native apps
will get a separate endpoint that exchanges a token from Google's mobile SDK.
"""

import logging
from typing import Annotated
from urllib.parse import urlencode

import httpx2
from fastapi import APIRouter, Cookie, Depends
from fastapi.responses import RedirectResponse
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ApiError
from app.core.http import get_http_client
from app.core.security import set_session_cookies
from app.models import ClientType, Provider
from app.schemas.errors import ErrorCode, ErrorResponse
from app.services import google_oidc
from app.services.auth_sessions import create_session
from app.services.google_oidc import SignInError
from app.services.sign_in import resolve_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth/google", tags=["auth"])

# Holds state, nonce and the PKCE verifier between start and callback.
FLOW_COOKIE = "google_sign_in"
_FLOW_COOKIE_PATH = "/api/v1/auth/google"
# Where the browser lands after signing in: the web app.
AFTER_SIGN_IN_PATH = "/"


def _configured(settings: Settings) -> tuple[str, SecretStr, SecretStr] | None:
    if settings.google_client_id and settings.google_client_secret and settings.secret_key:
        return settings.google_client_id, settings.google_client_secret, settings.secret_key
    return None


def _back_to_site(settings: Settings, error: ErrorCode | None = None) -> RedirectResponse:
    query = f"?{urlencode({'sign_in_error': error.value})}" if error else ""
    response = RedirectResponse(settings.public_url + AFTER_SIGN_IN_PATH + query, status_code=302)
    response.delete_cookie(FLOW_COOKIE, path=_FLOW_COOKIE_PATH)
    return response


@router.get(
    "/start",
    operation_id="start_google_sign_in",
    response_class=RedirectResponse,
    status_code=302,
    responses={503: {"model": ErrorResponse, "description": "Google sign-in not configured"}},
)
def start(settings: Annotated[Settings, Depends(get_settings)]) -> RedirectResponse:
    """Send the browser to Google's sign-in page."""
    config = _configured(settings)
    if config is None:
        raise ApiError(503, ErrorCode.SIGN_IN_UNAVAILABLE)
    client_id, _client_secret, secret_key = config
    request = google_oidc.start(client_id, settings.public_url, secret_key)
    response = RedirectResponse(request.url, status_code=302)
    response.set_cookie(
        FLOW_COOKIE,
        request.flow_cookie,
        max_age=int(google_oidc.FLOW_TTL.total_seconds()),
        path=_FLOW_COOKIE_PATH,
        secure=settings.public_url.startswith("https://"),
        httponly=True,
        # Lax: the cookie comes back on Google's top-level redirect to the callback.
        samesite="lax",
    )
    return response


@router.get(
    "/callback",
    operation_id="finish_google_sign_in",
    response_class=RedirectResponse,
    status_code=302,
)
def callback(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    http: Annotated[httpx2.Client, Depends(get_http_client)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    flow_cookie: Annotated[str | None, Cookie(alias=FLOW_COOKIE)] = None,
) -> RedirectResponse:
    """Google sends the browser back here. Signs the user in and returns them to the site.

    Every failure redirects to the site with `?sign_in_error=<code>`.
    """
    config = _configured(settings)
    if config is None:
        return _back_to_site(settings, ErrorCode.SIGN_IN_UNAVAILABLE)
    if error is not None:
        cancelled = error == "access_denied"
        return _back_to_site(
            settings, ErrorCode.SIGN_IN_CANCELLED if cancelled else ErrorCode.SIGN_IN_FAILED
        )
    if not code or not state:
        return _back_to_site(settings, ErrorCode.SIGN_IN_FAILED)

    client_id, client_secret, secret_key = config
    try:
        identity = google_oidc.finish(
            http,
            code=code,
            state=state,
            flow_cookie=flow_cookie,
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
        )
    except SignInError as sign_in_error:
        db.rollback()
        logger.info("Google sign-in refused: %s", sign_in_error.code.value)
        return _back_to_site(settings, sign_in_error.code)

    tokens = create_session(db, user, ClientType.WEB, secret_key)
    db.commit()
    response = _back_to_site(settings)
    set_session_cookies(response, tokens, settings)
    return response
