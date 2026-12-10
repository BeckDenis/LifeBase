"""Keeping a session alive and ending it.

Public: these work without a valid access token (it may have expired); the refresh
token is the credential. Web clients send it in the httpOnly cookie, mobile apps in
the request body. Cookie requests pass the CSRF check (app/core/csrf.py).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import AUTH_ERROR_RESPONSES, error_response
from app.core.security import (
    REFRESH_TOKEN_COOKIE,
    clear_session_cookies,
    read_cookie,
    set_session_cookies,
)
from app.models import ClientType
from app.schemas.auth import RefreshRequest, SessionResponse
from app.schemas.errors import ErrorCode
from app.services import auth_sessions
from app.services.auth_sessions import InvalidTokenError

router = APIRouter(prefix="/auth", tags=["auth"])


def _refresh_token(body: RefreshRequest | None, request: Request) -> str | None:
    return body.refresh_token if body is not None else read_cookie(request, REFRESH_TOKEN_COOKIE)


def _not_authenticated(settings: Settings) -> JSONResponse:
    response = error_response(401, ErrorCode.NOT_AUTHENTICATED)
    clear_session_cookies(response, settings)
    return response


@router.post(
    "/refresh",
    operation_id="refresh_session",
    response_model=SessionResponse,
    responses=AUTH_ERROR_RESPONSES,
)
def refresh(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    request: Request,
    body: RefreshRequest | None = None,
) -> SessionResponse | JSONResponse:
    """New tokens for a valid refresh token. The old refresh token stops working.

    Web: tokens arrive in cookies. Mobile: tokens are in the response body.
    """
    token = _refresh_token(body, request)
    if not token or settings.secret_key is None:
        return _not_authenticated(settings)
    try:
        refreshed = auth_sessions.refresh(db, token, settings.secret_key)
    except InvalidTokenError:
        # Keeps a revocation caused by a reused (stolen) token.
        db.commit()
        return _not_authenticated(settings)
    db.commit()

    tokens = refreshed.tokens
    result = SessionResponse(
        access_expires_at=tokens.access_expires_at, refresh_expires_at=tokens.refresh_expires_at
    )
    if refreshed.client is ClientType.WEB:
        set_session_cookies(response, tokens, settings)
        return result
    return result.model_copy(
        update={"access_token": tokens.access_token, "refresh_token": tokens.refresh_token}
    )


@router.post("/logout", operation_id="sign_out", status_code=204)
def logout(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    body: RefreshRequest | None = None,
) -> Response:
    """End the session and remove the cookies. Always succeeds, even if already ended."""
    token = _refresh_token(body, request)
    if token:
        auth_sessions.revoke(db, token)
        db.commit()
    response = Response(status_code=204)
    clear_session_cookies(response, settings)
    return response
